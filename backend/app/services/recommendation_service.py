"""Personalized branch-aware career role, skill-gap, and readiness recommendation service."""
from __future__ import annotations

import json
import re
from typing import Any

from sqlalchemy.orm import Session

from app.agents.specialized.progress_tracking_agent import run_progress_tracking_agent
from app.agents.specialized.skill_analysis_agent import run_skill_analysis_agent
from app.agents.student_context import ensure_catalog_seeded, load_student_context, safe_json_loads, upsert_career_goal
from app.models.career_recommendation import (
    AcademicBranch,
    BranchCareerMapping,
    JobRoleSkill,
    RecommendationSnapshot,
    StudentCareerPreference,
)
from app.models.module2 import JobRole, SkillDevelopmentModule
from app.models.skill import Skill, StudentSkill
from app.models.user import StudentProfile, User
from app.services.career_recommendation_seed import normalize_branch_code

# Only map exact synonymous labels; never infer an advanced skill from an unrelated basic skill.
_SKILL_SYNONYMS: dict[str, set[str]] = {
    "core java": {"java", "core java"},
    "java": {"java", "core java"},
    "oop concepts": {"oop", "oop concepts", "object oriented programming"},
    "oop": {"oop", "oop concepts", "object oriented programming"},
    "rest apis": {"rest api", "rest apis", "restful apis"},
    "postgresql / mysql": {"postgresql", "mysql", "postgresql / mysql"},
    "git & github": {"git", "github", "git & github", "git and github"},
    "git and github": {"git", "github", "git & github", "git and github"},
    "intellij idea / vs code": {"intellij", "intellij idea", "vs code", "vscode", "intellij idea / vs code"},
    "react.js": {"react", "react.js", "reactjs"},
    "node.js": {"node", "node.js", "nodejs"},
    "staad.pro": {"staad", "staad.pro", "staad pro"},
    "autocad": {"autocad", "2d/3d cad", "cad drafting"},
    "autocad electrical": {"autocad electrical", "autocad"},
    "communication protocols (uart, spi, i2c)": {"communication protocols", "uart", "spi", "i2c", "communication protocols (uart, spi, i2c)"},
    "microcontrollers (arm / avr / pic)": {"microcontrollers", "arm", "avr", "pic", "microcontrollers (arm / avr / pic)"},
    "plc / scada": {"plc", "scada", "plc / scada"},
    "matlab / simulink": {"matlab", "simulink", "matlab / simulink"},
    "verilog / vhdl": {"verilog", "vhdl", "verilog / vhdl"},
    "jenkins / github actions": {"jenkins", "github actions", "ci/cd", "jenkins / github actions"},
    "aws / azure / gcp": {"aws", "azure", "gcp", "cloud", "aws / azure / gcp"},
    "data structures & algorithms": {"dsa", "data structures", "data structures and algorithms", "data structures & algorithms"},
    "data structures and algorithms": {"dsa", "data structures", "data structures and algorithms", "data structures & algorithms"},
}

RECOMMENDATION_DISCLAIMER = (
    "Recommendations reflect general industry role requirements mapped to your CareerPilot profile, "
    "recorded skills, and assessment progress. They do not represent live employer vacancies or guaranteed offers."
)


def _norm(text: Any) -> str:
    if isinstance(text, dict):
        text = text.get("name") or text.get("skill") or ""
    return re.sub(r"\s+", " ", (str(text) if text is not None else "").strip().lower())


def _extract_profile_skill_names(student_ctx: dict[str, Any]) -> list[str]:
    names: list[str] = []
    for item in student_ctx.get("skills", []):
        if isinstance(item, dict):
            name = (item.get("name") or "").strip()
        else:
            name = str(item or "").strip()
        if name:
            names.append(name)
    return names


def _load_student_skill_inputs(
    db: Session,
    user: User,
    student_ctx: dict[str, Any],
) -> tuple[list[StudentSkill], dict[int, str], set[str], dict[str, str]]:
    """Load DB student skills, profile skill tokens, and SkillDevelopmentModule statuses once."""
    student_skill_rows = db.query(StudentSkill).filter(StudentSkill.user_id == user.id).all()
    skill_id_to_name = {s.id: s.name for s in db.query(Skill).all()}

    profile_skill_tokens: set[str] = set()
    profile_learning_map: dict[str, str] = {}
    for item in student_ctx.get("skills", []):
        if isinstance(item, dict):
            tok = _norm(item.get("name"))
            lvl = int(item.get("proficiency") or 3)
            st = _norm(item.get("status"))
            if not tok:
                continue
            if st == "not_started":
                continue
            if lvl <= 2 and st != "completed":
                for term in _expand_skill_terms(tok):
                    profile_learning_map.setdefault(term, "learning")
                continue
        else:
            tok = _norm(item)
            if not tok:
                continue
        profile_skill_tokens.add(tok)
        if tok in _SKILL_SYNONYMS:
            profile_skill_tokens.update(_SKILL_SYNONYMS[tok])

    dev_module_status: dict[str, str] = dict(profile_learning_map)
    for mod in db.query(SkillDevelopmentModule).filter(SkillDevelopmentModule.user_id == user.id).all():
        st = "completed" if mod.completed else "learning"
        for term in _expand_skill_terms(mod.skill_name):
            if dev_module_status.get(term) != "completed":
                dev_module_status[term] = st

    return student_skill_rows, skill_id_to_name, profile_skill_tokens, dev_module_status


def _expand_skill_terms(skill_name: str) -> set[str]:
    key = _norm(skill_name)
    terms = {key}
    if key in _SKILL_SYNONYMS:
        terms.update(_SKILL_SYNONYMS[key])
    # Strip trailing parenthetical qualifiers like "(UART, SPI, I2C)" for base comparison only when exact base exists
    base = re.sub(r"\s*\([^)]*\)\s*", "", key).strip()
    if base and len(base) >= 3:
        terms.add(base)
    return terms


def _resolve_skill_status(
    skill_name: str,
    required_level: int,
    student_skill_rows: list[StudentSkill],
    skill_id_to_name: dict[int, str],
    profile_skill_tokens: set[str],
    dev_module_status: dict[str, str],
) -> tuple[str, int]:
    """Determine ('completed' | 'learning' | 'not_started', student_level) without fabricating evidence."""
    candidate_terms = _expand_skill_terms(skill_name)

    # 1. Explicit StudentSkill records take highest precedence
    best_status: str | None = None
    best_level = 0
    for row in student_skill_rows:
        db_name = _norm(skill_id_to_name.get(row.skill_id, ""))
        if not db_name:
            continue
        db_terms = _expand_skill_terms(db_name)
        if candidate_terms & db_terms or _norm(skill_name) == db_name:
            row_status = _norm(getattr(row, "status", ""))
            lvl = int(row.proficiency or 0)
            if row_status == "completed" or (not row_status and lvl >= required_level):
                return "completed", max(lvl, required_level)
            if row_status == "learning" or (row_status != "not_started" and lvl > 0):
                best_status = "learning"
                best_level = max(best_level, lvl)
            elif row_status == "not_started":
                best_status = best_status or "not_started"

    if best_status == "learning":
        return "learning", best_level

    # 2. SkillDevelopmentModule completions / in-progress modules
    for term in candidate_terms:
        mod_st = dev_module_status.get(term)
        if mod_st == "completed":
            return "completed", max(required_level, 3)
        if mod_st == "learning":
            return "learning", 2

    # 3. Profile technical skills explicitly listed by the student
    if candidate_terms & profile_skill_tokens:
        return "completed", max(required_level, 3)

    if best_status == "not_started":
        return "not_started", 0
    return "not_started", 0


def _compute_profile_completeness(
    profile: StudentProfile | None,
    pref: StudentCareerPreference | None,
    student_ctx: dict[str, Any],
) -> dict[str, Any]:
    checks = [
        ("Degree", bool(profile and profile.degree)),
        ("Academic Branch / Department", bool(profile and profile.department)),
        ("Specialization", bool((profile and profile.specialization) or (pref and pref.specialization))),
        ("Graduation Year", bool(profile and profile.graduation_year)),
        ("Technical Skills", bool(student_ctx.get("skills"))),
        ("Target Job Role", bool(student_ctx.get("explicit_target_role"))),
        ("Career Goal", bool(profile and profile.career_goal)),
        ("Preferred Domain", bool((profile and profile.preferred_domain) or (pref and pref.preferred_domain))),
    ]
    missing = [label for label, present in checks if not present]
    pct = int(round(((len(checks) - len(missing)) / len(checks)) * 100))
    if not missing:
        msg = "Your academic and career profile is complete and powering tailored recommendations."
    elif "Academic Branch / Department" in missing or "Technical Skills" in missing:
        msg = (
            f"Complete your profile ({', '.join(missing[:3])}) to unlock sharper branch-specific roles "
            "and accurate skill-gap tracking."
        )
    else:
        msg = f"Add {', '.join(missing[:3])} in My Profile to refine your career recommendations."
    return {
        "is_complete": len(missing) == 0,
        "completion_percent": pct,
        "missing_fields": missing,
        "prompt_message": msg,
    }


def _build_role_evaluation(
    role: JobRole,
    role_skills: list[JobRoleSkill],
    branch_weights: dict[int, int],
    student_branch_code: str | None,
    explicit_target_role: str | None,
    career_goal: str | None,
    preferred_domain: str | None,
    student_skill_rows: list[StudentSkill],
    skill_id_to_name: dict[int, str],
    profile_skill_tokens: set[str],
    dev_module_status: dict[str, str],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    req_names: list[str] = []
    opt_names: list[str] = []
    skill_items: list[dict[str, Any]] = []

    if role_skills:
        ordered = sorted(role_skills, key=lambda x: (x.is_optional, x.learning_order, x.id))
        for item in ordered:
            status, st_lvl = _resolve_skill_status(
                item.skill_name,
                item.required_level,
                student_skill_rows,
                skill_id_to_name,
                profile_skill_tokens,
                dev_module_status,
            )
            priority = (
                "low"
                if status == "completed"
                else ("high" if not item.is_optional and item.importance >= 4 else ("medium" if not item.is_optional else "low"))
            )
            entry = {
                "skill_name": item.skill_name,
                "skill_group": item.skill_group,
                "required_level": item.required_level,
                "student_level": st_lvl,
                "status": status,
                "is_optional": item.is_optional,
                "importance": item.importance,
                "learning_order": item.learning_order,
                "priority": priority,
            }
            skill_items.append(entry)
            if item.is_optional:
                opt_names.append(item.skill_name)
            else:
                req_names.append(item.skill_name)
    else:
        raw_req = safe_json_loads(role.required_skills_json, [])
        raw_opt = safe_json_loads(getattr(role, "optional_skills_json", "[]"), [])
        for idx, s_name in enumerate(raw_req, start=1):
            status, st_lvl = _resolve_skill_status(
                s_name, 3, student_skill_rows, skill_id_to_name, profile_skill_tokens, dev_module_status
            )
            skill_items.append(
                {
                    "skill_name": s_name,
                    "skill_group": "Core",
                    "required_level": 3,
                    "student_level": st_lvl,
                    "status": status,
                    "is_optional": False,
                    "importance": 4 if idx <= 4 else 3,
                    "learning_order": idx,
                    "priority": "low" if status == "completed" else ("high" if idx <= 4 else "medium"),
                }
            )
            req_names.append(s_name)
        for idx, s_name in enumerate(raw_opt, start=len(req_names) + 1):
            status, st_lvl = _resolve_skill_status(
                s_name, 2, student_skill_rows, skill_id_to_name, profile_skill_tokens, dev_module_status
            )
            skill_items.append(
                {
                    "skill_name": s_name,
                    "skill_group": "Optional",
                    "required_level": 2,
                    "student_level": st_lvl,
                    "status": status,
                    "is_optional": True,
                    "importance": 2,
                    "learning_order": idx,
                    "priority": "low",
                }
            )
            opt_names.append(s_name)

    required_items = [s for s in skill_items if not s["is_optional"]]
    completed_skills = [s["skill_name"] for s in required_items if s["status"] == "completed"]
    learning_skills = [s["skill_name"] for s in required_items if s["status"] == "learning"]
    missing_skills = [s["skill_name"] for s in required_items if s["status"] == "not_started"]

    if required_items:
        points = sum(
            1.0 if s["status"] == "completed" else (0.45 if s["status"] == "learning" else 0.0)
            for s in required_items
        )
        skill_match_percent = round((points / len(required_items)) * 100.0, 1)
    else:
        skill_match_percent = 0.0

    relevant_branches = safe_json_loads(getattr(role, "relevant_branches_json", "[]"), [])
    branch_rel = branch_weights.get(role.id, 0)
    is_cross_branch = bool(
        student_branch_code
        and relevant_branches
        and student_branch_code not in relevant_branches
        and branch_rel == 0
    )

    target_norm = _norm(explicit_target_role)
    role_norm = _norm(role.title)
    is_target_role = bool(target_norm and (target_norm == role_norm or target_norm in role_norm or role_norm in target_norm))

    goal_text = f"{_norm(career_goal)} {_norm(preferred_domain)}".strip()
    domain_match = 0.0
    if goal_text:
        role_haystack = f"{role_norm} {_norm(role.category)} {_norm(getattr(role, 'preferred_domain', ''))}"
        for token in re.findall(r"[a-z]{3,}", goal_text):
            if token in role_haystack:
                domain_match += 6.0
        domain_match = min(domain_match, 18.0)

    rec_score = round(
        (45.0 if is_target_role else 0.0)
        + (branch_rel * 11.0)
        + (skill_match_percent * 0.42)
        + domain_match,
        2,
    )

    reasons: list[str] = []
    if is_target_role:
        reasons.append("Selected as your Target Career Goal")
    if branch_rel >= 4 and student_branch_code:
        reasons.append(f"High relevance to your {student_branch_code} branch")
    elif branch_rel >= 2 and student_branch_code:
        reasons.append(f"Compatible with {student_branch_code} background")
    elif is_cross_branch:
        reasons.append("Cross-branch exploration path outside your core department")

    if completed_skills:
        reasons.append(f"You already have {len(completed_skills)}/{len(required_items)} core skills ({', '.join(completed_skills[:2])})")
    elif domain_match >= 6.0:
        reasons.append("Aligns with your stated domain interest")
    else:
        reasons.append(f"High-growth career track in {role.category}")

    role_summary = {
        "id": role.id,
        "title": role.title,
        "category": role.category,
        "preferred_domain": getattr(role, "preferred_domain", None) or role.category,
        "overview": role.overview,
        "relevant_branches": relevant_branches,
        "eligibility": role.eligibility_requirements,
        "career_growth": getattr(role, "career_growth", None),
        "required_skills": req_names,
        "optional_skills": opt_names,
        "skill_match_percent": skill_match_percent,
        "branch_relevance": branch_rel,
        "missing_skills": missing_skills,
        "learning_skills": learning_skills,
        "completed_skills": completed_skills,
        "is_target_role": is_target_role,
        "is_cross_branch": is_cross_branch,
        "recommendation_reason": " • ".join(reasons),
        "recommendation_score": rec_score,
    }
    return role_summary, skill_items


def _group_skills(skill_items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups_order: list[str] = []
    by_group: dict[str, list[dict[str, Any]]] = {}
    for item in skill_items:
        grp = item["skill_group"]
        if grp not in by_group:
            by_group[grp] = []
            groups_order.append(grp)
        by_group[grp].append(item)
    return [{"group_name": grp, "skills": by_group[grp]} for grp in groups_order]


def build_personalized_recommendations(
    db: Session,
    user: User,
    *,
    branch_filter: str | None = None,
    search: str | None = None,
    include_cross_branch: bool = True,
    sync_snapshot: bool = True,
) -> dict[str, Any]:
    """Compute complete personalized recommendations, skill gaps, next-skill order, and readiness."""
    ensure_catalog_seeded(db)
    student_ctx = load_student_context(db, user)
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    pref = db.query(StudentCareerPreference).filter(StudentCareerPreference.user_id == user.id).first()

    raw_department = profile.department if profile else None
    effective_branch = normalize_branch_code(branch_filter or (pref.preferred_branch if pref else None) or raw_department)
    student_home_branch = normalize_branch_code(raw_department)
    explicit_target = student_ctx.get("explicit_target_role")
    career_goal = profile.career_goal if profile else None
    preferred_domain = (
        (profile.preferred_domain if profile and profile.preferred_domain else None)
        or (pref.preferred_domain if pref else None)
    )
    skill_level = (
        (profile.skill_level if profile and profile.skill_level else None)
        or (pref.current_skill_level if pref else None)
        or "Beginner"
    )
    specialization = (
        (profile.specialization if profile and profile.specialization else None)
        or (pref.specialization if pref else None)
    )

    branches = db.query(AcademicBranch).filter(AcademicBranch.is_active.is_(True)).order_by(AcademicBranch.id.asc()).all()
    branch_code_map = {b.code: b for b in branches}
    active_branch_obj = branch_code_map.get(effective_branch) if effective_branch else None

    branch_weights: dict[int, int] = {}
    if active_branch_obj:
        mappings = (
            db.query(BranchCareerMapping)
            .filter(BranchCareerMapping.branch_id == active_branch_obj.id)
            .all()
        )
        branch_weights = {m.job_role_id: m.relevance_weight for m in mappings}

    # Count mapped roles per branch
    all_mappings = db.query(BranchCareerMapping).all()
    counts_by_branch_id: dict[int, int] = {}
    for m in all_mappings:
        counts_by_branch_id[m.branch_id] = counts_by_branch_id.get(m.branch_id, 0) + 1

    student_skill_rows, skill_id_to_name, profile_skill_tokens, dev_module_status = (
        _load_student_skill_inputs(db, user, student_ctx)
    )

    all_roles = db.query(JobRole).order_by(JobRole.id.asc()).all()
    all_role_skills = db.query(JobRoleSkill).order_by(JobRoleSkill.learning_order.asc()).all()
    skills_by_role_id: dict[int, list[JobRoleSkill]] = {}
    for rs in all_role_skills:
        skills_by_role_id.setdefault(rs.job_role_id, []).append(rs)

    evaluated: list[tuple[dict[str, Any], list[dict[str, Any]]]] = []
    search_norm = _norm(search)
    for role in all_roles:
        summary, skill_items = _build_role_evaluation(
            role=role,
            role_skills=skills_by_role_id.get(role.id, []),
            branch_weights=branch_weights,
            student_branch_code=student_home_branch,
            explicit_target_role=explicit_target,
            career_goal=career_goal,
            preferred_domain=preferred_domain,
            student_skill_rows=student_skill_rows,
            skill_id_to_name=skill_id_to_name,
            profile_skill_tokens=profile_skill_tokens,
            dev_module_status=dev_module_status,
        )
        if not include_cross_branch and summary["is_cross_branch"] and not summary["is_target_role"]:
            continue
        if search_norm:
            haystack = f"{_norm(summary['title'])} {_norm(summary['category'])} {_norm(summary['overview'])} {' '.join(_norm(x) for x in summary['required_skills'])}"
            if search_norm not in haystack:
                continue
        evaluated.append((summary, skill_items))

    evaluated.sort(
        key=lambda pair: (
            pair[0]["is_target_role"],
            pair[0]["recommendation_score"],
            pair[0]["branch_relevance"],
            pair[0]["skill_match_percent"],
        ),
        reverse=True,
    )

    # Split primary recommendations vs cross-branch exploration options
    target_pair = next((p for p in evaluated if p[0]["is_target_role"]), None)
    if effective_branch:
        in_branch = [p for p in evaluated if p[0]["branch_relevance"] >= 2 or p[0]["is_target_role"]]
        cross_branch = [p for p in evaluated if p[0]["branch_relevance"] < 2 and not p[0]["is_target_role"]]
    else:
        in_branch = evaluated
        cross_branch = []

    recommended_roles = [p[0] for p in (in_branch[:8] if in_branch else evaluated[:8])]
    exploration_roles = [p[0] for p in cross_branch[:6]]
    if not exploration_roles and len(evaluated) > 6:
        # Offer diverse adjacent roles from outside top 6 for exploration
        seen_ids = {r["id"] for r in recommended_roles}
        exploration_roles = [p[0] for p in evaluated if p[0]["id"] not in seen_ids][:6]

    focus_pair = target_pair or (in_branch[0] if in_branch else (evaluated[0] if evaluated else None))
    if focus_pair:
        focus_summary, focus_skill_items = focus_pair
        req_items = [s for s in focus_skill_items if not s["is_optional"]]
        not_started_list = [s["skill_name"] for s in req_items if s["status"] == "not_started"]
        learning_list = [s["skill_name"] for s in req_items if s["status"] == "learning"]
        completed_list = [s["skill_name"] for s in req_items if s["status"] == "completed"]
        ordered_missing = [
            s["skill_name"]
            for s in sorted(req_items, key=lambda x: (0 if x["status"] == "learning" else 1, -x["importance"], x["learning_order"]))
            if s["status"] != "completed"
        ]
        skill_gap_summary = {
            "target_role": focus_summary["title"],
            "role_id": focus_summary["id"],
            "completion_percent": focus_summary["skill_match_percent"],
            "completed_skills": completed_list,
            "learning_skills": learning_list,
            "not_started_skills": not_started_list,
            "missing_skills": ordered_missing,
            "recommended_learning_order": ordered_missing,
            "categorized_skills": _group_skills(focus_skill_items),
            "skill_rows": focus_skill_items,
        }
        next_skills = []
        for s in sorted(
            [x for x in focus_skill_items if x["status"] != "completed"],
            key=lambda x: (x["is_optional"], 0 if x["status"] == "learning" else 1, -x["importance"], x["learning_order"]),
        )[:6]:
            if s["status"] == "learning":
                reason = f"Currently in progress for {focus_summary['title']} ({s['skill_group']})."
                action = "Practice topics in Skill Development and mark Completed once confident."
            elif s["is_optional"]:
                reason = f"Valuable differentiator skill ({s['skill_group']}) once core gaps are covered."
                action = "Explore after completing primary core requirements."
            else:
                reason = f"Missing required {s['skill_group']} skill for {focus_summary['title']}."
                action = f"Start a focused {s['skill_name']} learning module or roadmap phase."
            next_skills.append(
                {
                    "skill_name": s["skill_name"],
                    "skill_group": s["skill_group"],
                    "current_status": s["status"],
                    "priority": s["priority"],
                    "reason": reason,
                    "suggested_action": action,
                    "learning_order": s["learning_order"],
                }
            )
    else:
        skill_gap_summary = {
            "target_role": explicit_target,
            "role_id": None,
            "completion_percent": 0.0,
            "completed_skills": [],
            "learning_skills": [],
            "not_started_skills": [],
            "missing_skills": [],
            "recommended_learning_order": [],
            "categorized_skills": [],
            "skill_rows": [],
        }
        next_skills = []

    # Integrate with Progress Tracking Agent for real assessment + roadmap metrics without blocking on LLM HTTP I/O
    progress_report = run_progress_tracking_agent(db, user, student_ctx, use_llm=False)
    assessment_avg = float(progress_report.get("average_assessment_score", 0.0))
    roadmap_pct = float(progress_report.get("roadmap_completion_percent", 0.0))
    skill_pct = float(skill_gap_summary["completion_percent"])
    overall_readiness = round((skill_pct * 0.55) + (roadmap_pct * 0.25) + (assessment_avg * 0.20), 1)

    focus_label = explicit_target or (focus_pair[0]["title"] if focus_pair else "your selected career path")
    if skill_gap_summary["missing_skills"]:
        readiness_summary = (
            f"You have {skill_pct:.0f}% required skill coverage for {focus_label}. "
            f"Focus next on {', '.join(skill_gap_summary['missing_skills'][:3])} to boost job readiness."
        )
    elif focus_pair:
        readiness_summary = f"Strong skill foundation for {focus_label}! Reinforce with assessments and mock interviews."
    else:
        readiness_summary = "Select a target job role and add your current skills to compute your readiness score."

    if sync_snapshot and user.role == "student":
        snap = (
            db.query(RecommendationSnapshot)
            .filter(RecommendationSnapshot.user_id == user.id)
            .order_by(RecommendationSnapshot.id.desc())
            .first()
        )
        top_titles = [r["title"] for r in recommended_roles[:5]]
        missing_json = json.dumps(skill_gap_summary["missing_skills"][:10])
        top_json = json.dumps(top_titles)
        new_target_role = focus_pair[0]["title"] if focus_pair else explicit_target
        if snap:
            snap_changed = (
                snap.academic_branch != effective_branch
                or snap.target_role != new_target_role
                or snap.readiness_percent != overall_readiness
                or snap.top_roles_json != top_json
                or snap.missing_skills_json != missing_json
                or snap.ai_summary != readiness_summary
            )
            if snap_changed:
                snap.academic_branch = effective_branch
                snap.target_role = new_target_role
                snap.readiness_percent = overall_readiness
                snap.top_roles_json = top_json
                snap.missing_skills_json = missing_json
                snap.ai_summary = readiness_summary
                db.commit()
        else:
            db.add(
                RecommendationSnapshot(
                    user_id=user.id,
                    academic_branch=effective_branch,
                    target_role=new_target_role,
                    readiness_percent=overall_readiness,
                    top_roles_json=top_json,
                    missing_skills_json=missing_json,
                    ai_summary=readiness_summary,
                )
            )
            db.commit()

    completeness = _compute_profile_completeness(profile, pref, student_ctx)
    return {
        "student_summary": {
            "full_name": user.full_name,
            "degree": profile.degree if profile else None,
            "department": raw_department,
            "normalized_branch": student_home_branch,
            "specialization": specialization,
            "graduation_year": profile.graduation_year if profile else None,
            "preferred_domain": preferred_domain,
            "skill_level": skill_level,
            "target_job_role": explicit_target,
            "career_goal": career_goal,
            "technical_skills": _extract_profile_skill_names(student_ctx),
        },
        "profile_completeness": completeness,
        "recommended_job_roles": recommended_roles,
        "career_exploration_roles": exploration_roles,
        "target_role_details": target_pair[0] if target_pair else None,
        "skill_gap_analysis": skill_gap_summary,
        "next_skills_to_learn": next_skills,
        "career_readiness": {
            "readiness_percent": overall_readiness,
            "target_role": focus_pair[0]["title"] if focus_pair else explicit_target,
            "academic_branch": effective_branch,
            "skill_completion_percent": skill_pct,
            "assessment_average_percent": assessment_avg,
            "roadmap_completion_percent": roadmap_pct,
            "completed_skills_count": len(skill_gap_summary["completed_skills"]),
            "learning_skills_count": len(skill_gap_summary["learning_skills"]),
            "missing_skills_count": len(skill_gap_summary["missing_skills"]),
            "strengths": skill_gap_summary["completed_skills"][:5] or progress_report.get("strong_topics", [])[:4],
            "focus_areas": skill_gap_summary["missing_skills"][:5] or progress_report.get("weak_topics", [])[:4],
            "recommendation_summary": readiness_summary,
        },
        "available_branches": [
            {
                "code": b.code,
                "name": b.name,
                "description": b.description,
                "role_count": counts_by_branch_id.get(b.id, 0),
            }
            for b in branches
        ],
        "disclaimer": RECOMMENDATION_DISCLAIMER,
    }


def list_catalog_roles_personalized(
    db: Session,
    user: User,
    *,
    branch: str | None = None,
    category: str | None = None,
    search: str | None = None,
) -> list[dict[str, Any]]:
    """List all job roles ranked with match % for the authenticated student, optionally filtered."""
    ensure_catalog_seeded(db)
    student_ctx = load_student_context(db, user)
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    pref = db.query(StudentCareerPreference).filter(StudentCareerPreference.user_id == user.id).first()
    raw_department = profile.department if profile else None
    student_home_branch = normalize_branch_code(raw_department)
    active_branch = normalize_branch_code(branch) or student_home_branch

    branch_weights: dict[int, int] = {}
    if active_branch:
        br = db.query(AcademicBranch).filter(AcademicBranch.code == active_branch).first()
        if br:
            mappings = db.query(BranchCareerMapping).filter(BranchCareerMapping.branch_id == br.id).all()
            branch_weights = {m.job_role_id: m.relevance_weight for m in mappings}

    student_skill_rows, skill_id_to_name, profile_skill_tokens, dev_module_status = (
        _load_student_skill_inputs(db, user, student_ctx)
    )

    all_role_skills = db.query(JobRoleSkill).order_by(JobRoleSkill.learning_order.asc()).all()
    skills_by_role_id: dict[int, list[JobRoleSkill]] = {}
    for rs in all_role_skills:
        skills_by_role_id.setdefault(rs.job_role_id, []).append(rs)

    out: list[dict[str, Any]] = []
    search_norm = _norm(search)
    cat_norm = _norm(category)
    branch_code_req = normalize_branch_code(branch)

    for role in db.query(JobRole).order_by(JobRole.id.asc()).all():
        summary, _ = _build_role_evaluation(
            role=role,
            role_skills=skills_by_role_id.get(role.id, []),
            branch_weights=branch_weights,
            student_branch_code=student_home_branch,
            explicit_target_role=student_ctx.get("explicit_target_role"),
            career_goal=profile.career_goal if profile else None,
            preferred_domain=profile.preferred_domain if profile else (pref.preferred_domain if pref else None),
            student_skill_rows=student_skill_rows,
            skill_id_to_name=skill_id_to_name,
            profile_skill_tokens=profile_skill_tokens,
            dev_module_status=dev_module_status,
        )
        if branch_code_req and branch_code_req not in summary["relevant_branches"]:
            continue
        if cat_norm and cat_norm not in _norm(summary["category"]):
            continue
        if search_norm:
            haystack = f"{_norm(summary['title'])} {_norm(summary['category'])} {_norm(summary['overview'])} {' '.join(_norm(x) for x in summary['required_skills'])}"
            if search_norm not in haystack:
                continue
        out.append(summary)

    out.sort(key=lambda r: (r["is_target_role"], r["recommendation_score"], r["skill_match_percent"]), reverse=True)
    return out


def get_role_detail_personalized(db: Session, user: User, role_id: int) -> dict[str, Any] | None:
    """Return full personalized role overview + categorized skill match table for a single role_id."""
    ensure_catalog_seeded(db)
    role = db.query(JobRole).filter(JobRole.id == role_id).first()
    if not role:
        return None
    student_ctx = load_student_context(db, user)
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    pref = db.query(StudentCareerPreference).filter(StudentCareerPreference.user_id == user.id).first()
    student_home_branch = normalize_branch_code(profile.department if profile else None)

    branch_weights: dict[int, int] = {}
    if student_home_branch:
        br = db.query(AcademicBranch).filter(AcademicBranch.code == student_home_branch).first()
        if br:
            m = (
                db.query(BranchCareerMapping)
                .filter(BranchCareerMapping.branch_id == br.id, BranchCareerMapping.job_role_id == role.id)
                .first()
            )
            if m:
                branch_weights[role.id] = m.relevance_weight

    student_skill_rows, skill_id_to_name, profile_skill_tokens, dev_module_status = (
        _load_student_skill_inputs(db, user, student_ctx)
    )

    role_skills = (
        db.query(JobRoleSkill)
        .filter(JobRoleSkill.job_role_id == role.id)
        .order_by(JobRoleSkill.learning_order.asc())
        .all()
    )
    summary, skill_items = _build_role_evaluation(
        role=role,
        role_skills=role_skills,
        branch_weights=branch_weights,
        student_branch_code=student_home_branch,
        explicit_target_role=student_ctx.get("explicit_target_role"),
        career_goal=profile.career_goal if profile else None,
        preferred_domain=profile.preferred_domain if profile else (pref.preferred_domain if pref else None),
        student_skill_rows=student_skill_rows,
        skill_id_to_name=skill_id_to_name,
        profile_skill_tokens=profile_skill_tokens,
        dev_module_status=dev_module_status,
    )
    return {
        "role": summary,
        "categorized_skills": _group_skills(skill_items),
        "skill_rows": skill_items,
        "technical_interview_topics": safe_json_loads(role.technical_interview_topics_json, []),
        "aptitude_topics": safe_json_loads(role.aptitude_topics_json, []),
        "coding_requirements": role.coding_requirements,
        "communication_requirements": role.communication_requirements,
    }


def set_student_target_role(
    db: Session,
    user: User,
    *,
    job_role_id: int | None = None,
    target_role: str | None = None,
    career_goal: str | None = None,
    preferred_domain: str | None = None,
    skill_level: str | None = None,
) -> dict[str, Any]:
    """Update student's target role across StudentProfile, StudentCareerPreference, CareerGoal, and SkillAnalysis."""
    ensure_catalog_seeded(db)
    resolved_role: JobRole | None = None
    if job_role_id is not None:
        resolved_role = db.query(JobRole).filter(JobRole.id == job_role_id).first()
    if not resolved_role and target_role:
        target_norm = _norm(target_role)
        roles = db.query(JobRole).all()
        resolved_role = next((r for r in roles if _norm(r.title) == target_norm), None)
        if not resolved_role:
            resolved_role = next((r for r in roles if target_norm in _norm(r.title) or _norm(r.title) in target_norm), None)

    resolved_title = resolved_role.title if resolved_role else (target_role.strip() if target_role else None)

    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    if not profile:
        profile = StudentProfile(user_id=user.id)
        db.add(profile)

    if resolved_title:
        profile.target_job_role = resolved_title
    if career_goal is not None:
        profile.career_goal = career_goal.strip() or None
    elif resolved_title and not profile.career_goal:
        profile.career_goal = f"Become a {resolved_title}"

    if preferred_domain is not None:
        profile.preferred_domain = preferred_domain.strip() or None
    elif resolved_role and getattr(resolved_role, "preferred_domain", None):
        profile.preferred_domain = resolved_role.preferred_domain

    if skill_level is not None and skill_level.strip():
        profile.skill_level = skill_level.strip()

    pref = db.query(StudentCareerPreference).filter(StudentCareerPreference.user_id == user.id).first()
    if not pref:
        pref = StudentCareerPreference(user_id=user.id)
        db.add(pref)
    pref.preferred_branch = normalize_branch_code(profile.department)
    pref.specialization = profile.specialization
    pref.preferred_domain = profile.preferred_domain
    pref.current_skill_level = profile.skill_level or "Beginner"
    if resolved_role:
        pref.target_job_role_id = resolved_role.id

    db.commit()

    if resolved_title:
        from app.services.profile_sync_service import sync_profile_skills_and_roadmap

        sync_profile_skills_and_roadmap(db, user, profile=profile, auto_create_roadmap=True)

    return build_personalized_recommendations(db, user, sync_snapshot=True)


def update_student_skill_status(
    db: Session,
    user: User,
    *,
    skill_name: str,
    status: str,
    proficiency: int | None = None,
) -> dict[str, Any]:
    """Create or update a StudentSkill's status ('completed'|'learning'|'not_started') cleanly."""
    clean_name = skill_name.strip()
    target_prof = proficiency if proficiency is not None else (4 if status == "completed" else (2 if status == "learning" else 0))

    # Find matching Skill record case-insensitively or create one
    existing_skill = next((s for s in db.query(Skill).all() if _norm(s.name) == _norm(clean_name)), None)
    if not existing_skill:
        existing_skill = Skill(name=clean_name, category="Technical", description=f"Skill tracked via CareerPilot: {clean_name}")
        db.add(existing_skill)
        db.flush()

    st_skill = (
        db.query(StudentSkill)
        .filter(StudentSkill.user_id == user.id, StudentSkill.skill_id == existing_skill.id)
        .first()
    )
    if st_skill:
        st_skill.status = status
        st_skill.proficiency = target_prof
    else:
        db.add(
            StudentSkill(
                user_id=user.id,
                skill_id=existing_skill.id,
                proficiency=target_prof,
                status=status,
            )
        )

    # Also keep profile.technical_skills synchronized when student explicitly marks completed
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    if profile:
        tokens = [t.strip() for t in (profile.technical_skills or "").split(",") if t.strip()]
        lowered = {_norm(t) for t in tokens}
        if status == "completed" and _norm(clean_name) not in lowered:
            tokens.append(clean_name)
            profile.technical_skills = ", ".join(tokens)
        elif status == "not_started" and _norm(clean_name) in lowered:
            tokens = [t for t in tokens if _norm(t) != _norm(clean_name)]
            profile.technical_skills = ", ".join(tokens) or None

    db.commit()

    # Recompute recommendations + sync SkillGap rows if student has a target role
    student_ctx = load_student_context(db, user)
    if student_ctx.get("explicit_target_role"):
        run_skill_analysis_agent(db, user, student_ctx, target_role=student_ctx["explicit_target_role"])

    return build_personalized_recommendations(db, user, sync_snapshot=True)


def compare_roles_personalized(db: Session, user: User, role_ids: list[int]) -> dict[str, Any]:
    """Compare 2 to 4 job roles side by side with student skill coverage."""
    roles_out: list[dict[str, Any]] = []
    skills_by_role: dict[str, list[dict[str, Any]]] = {}
    req_sets: list[set[str]] = []
    for rid in role_ids[:4]:
        detail = get_role_detail_personalized(db, user, rid)
        if not detail:
            continue
        role_summary = detail["role"]
        roles_out.append(role_summary)
        skills_by_role[role_summary["title"]] = detail["skill_rows"]
        req_sets.append(set(role_summary["required_skills"]))

    common = sorted(set.intersection(*req_sets)) if len(req_sets) >= 2 else []
    return {
        "roles": roles_out,
        "common_required_skills": common,
        "skills_by_role": skills_by_role,
    }
