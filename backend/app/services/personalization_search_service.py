"""Branch-aware exam personalization, verified resource filtering, and Skill Analysis/Dev search."""
from __future__ import annotations

import json
import re
from typing import Any

from sqlalchemy.orm import Session

from app.agents.specialized.exam_prep_agent import serialize_exam
from app.agents.student_context import ensure_catalog_seeded, load_student_context, safe_json_loads
from app.models.career_recommendation import AcademicBranch, BranchCareerMapping
from app.models.module2 import ExamCatalog, ExamPrepPlan, JobRole, SkillDevelopmentModule
from app.models.resource import LearningResource
from app.models.skill import Skill
from app.models.user import StudentProfile, User
from app.services.branch_exam_resource_seed import resolve_branch_gate_codes
from app.services.career_recommendation_seed import normalize_branch_code
from app.services.recommendation_service import list_catalog_roles_personalized

# Curated study topic shortcuts linked directly to real Skills in Skill Development Agent
CURATED_DEV_TOPICS: list[dict[str, Any]] = [
    {"topic": "Python Basics", "skill_name": "Python", "level": "beginner", "branches": ["CSE", "IT", "AIML", "ECE"]},
    {"topic": "Java OOP", "skill_name": "Java", "level": "beginner", "branches": ["CSE", "IT"]},
    {"topic": "Data Structures", "skill_name": "Data Structures", "level": "intermediate", "branches": ["CSE", "IT", "AIML"]},
    {"topic": "SQL Joins", "skill_name": "SQL", "level": "intermediate", "branches": ["CSE", "IT", "AIML"]},
    {"topic": "React Hooks", "skill_name": "React", "level": "intermediate", "branches": ["IT", "CSE"]},
    {"topic": "Machine Learning", "skill_name": "Machine Learning", "level": "beginner", "branches": ["AIML", "CSE", "IT"]},
    {"topic": "Embedded C", "skill_name": "Embedded C", "level": "beginner", "branches": ["ECE", "EEE"]},
    {"topic": "Power Systems", "skill_name": "Power Systems", "level": "beginner", "branches": ["EEE"]},
    {"topic": "Thermodynamics", "skill_name": "Thermodynamics", "level": "beginner", "branches": ["ME"]},
    {"topic": "Structural Engineering", "skill_name": "Structural Engineering", "level": "beginner", "branches": ["CE"]},
    {"topic": "Spring Boot REST APIs", "skill_name": "Spring Boot", "level": "intermediate", "branches": ["CSE", "IT"]},
    {"topic": "Control Systems", "skill_name": "Control Systems", "level": "intermediate", "branches": ["EEE", "ECE"]},
    {"topic": "SolidWorks 3D CAD", "skill_name": "SolidWorks", "level": "beginner", "branches": ["ME"]},
    {"topic": "AutoCAD Drafting", "skill_name": "AutoCAD", "level": "beginner", "branches": ["CE", "ME", "EEE"]},
    {"topic": "Digital Electronics & Verilog", "skill_name": "Verilog", "level": "beginner", "branches": ["ECE"]},
]

# Skill category -> branch affinities for search prioritization (never used to exclude)
_CATEGORY_BRANCH_AFFINITY: dict[str, set[str]] = {
    "programming": {"CSE", "IT", "AIML", "ECE"},
    "web development": {"IT", "CSE"},
    "database": {"CSE", "IT", "AIML"},
    "data & analytics": {"AIML", "CSE", "IT"},
    "data and ai": {"AIML", "CSE", "IT"},
    "computer science core": {"CSE", "IT"},
    "devops & cloud": {"CSE", "IT"},
    "security & cloud": {"CSE", "IT"},
    "embedded & ece": {"ECE", "EEE"},
    "vlsi & hardware": {"ECE"},
    "ece core": {"ECE"},
    "eee core": {"EEE"},
    "simulation & modeling": {"EEE", "ECE", "ME"},
    "industrial automation": {"EEE", "ME"},
    "mechanical core": {"ME"},
    "cad & simulation": {"ME"},
    "cad & manufacturing": {"ME"},
    "robotics & automation": {"ME", "ECE", "EEE"},
    "civil core": {"CE"},
    "civil & bim tools": {"CE"},
    "cad & drafting": {"CE", "ME", "EEE"},
}


def _norm(text: str | None) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def get_personalized_exams_overview(
    db: Session,
    user: User,
    *,
    branch: str | None = None,
    category: str | None = None,
    search: str | None = None,
) -> dict[str, Any]:
    """Return personalized GATE & placement/competitive exam catalog preserving full manual exploration."""
    ensure_catalog_seeded(db)
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    raw_dept = branch or (profile.department if profile else None)
    norm_branch = normalize_branch_code(raw_dept)
    gate_codes = resolve_branch_gate_codes(raw_dept or norm_branch)

    all_exams = (
        db.query(ExamCatalog)
        .filter(ExamCatalog.is_active.is_(True))
        .order_by(ExamCatalog.id.asc())
        .all()
    )
    serialized_all = [
        serialize_exam(ex, student_branch=norm_branch, preferred_gate_codes=gate_codes)
        for ex in all_exams
    ]

    cat_norm = _norm(category)
    search_norm = _norm(search)

    filtered: list[dict[str, Any]] = []
    for item in serialized_all:
        if cat_norm and cat_norm != "all":
            if cat_norm == "recommended":
                if not item["is_recommended"]:
                    continue
            elif cat_norm not in _norm(item["category"]):
                continue
        if search_norm:
            haystack = (
                f"{_norm(item['name'])} {_norm(item['exam_code'])} "
                f"{_norm(item['category'])} {_norm(item['description'])} "
                f"{' '.join(_norm(s) for s in item['sections'])}"
            )
            if search_norm not in haystack:
                continue
        filtered.append(item)

    # Sort recommended GATE paper & branch exams to the top when student has a registered branch
    def _sort_key(item: dict[str, Any]) -> tuple[int, int, int, int]:
        code = item.get("exam_code") or ""
        primary_gate_rank = 2 if (gate_codes and code == gate_codes[0]) else (1 if code in gate_codes else 0)
        is_rec = 1 if item.get("is_recommended") else 0
        rel = int(item.get("branch_relevance") or 1)
        return (-primary_gate_rank, -is_rec, -rel, item["id"])

    filtered.sort(key=_sort_key)
    all_sorted = sorted(serialized_all, key=_sort_key)

    rec_gate = None
    if gate_codes:
        rec_gate = next((e for e in all_sorted if e.get("exam_code") == gate_codes[0]), None)
    if rec_gate is None and norm_branch:
        rec_gate = next((e for e in all_sorted if e["category"] == "GATE Papers" and e["is_recommended"]), None)

    history_rows = (
        db.query(ExamPrepPlan)
        .filter(ExamPrepPlan.user_id == user.id)
        .order_by(ExamPrepPlan.id.desc())
        .limit(15)
        .all()
    )

    return {
        "student_branch": norm_branch,
        "raw_department": profile.department if profile else None,
        "preferred_gate_codes": gate_codes,
        "recommended_gate_paper": rec_gate,
        "recommended_exam_ids": [e["id"] for e in all_sorted if e["is_recommended"]],
        "exams": filtered,
        "prep_history": [
            {
                "id": h.id,
                "exam_id": h.exam_id,
                "exam_name": h.exam_name,
                "weak_subjects": safe_json_loads(h.weak_subjects_json, []),
                "created_at": h.created_at,
            }
            for h in history_rows
        ],
    }


def list_personalized_resources(
    db: Session,
    user: User,
    *,
    branch: str | None = None,
    topic: str | None = None,
    role: str | None = None,
    exam: str | None = None,
    resource_type: str | None = None,
    difficulty: str | None = None,
    verified_only: bool = False,
    search: str | None = None,
) -> dict[str, Any]:
    """Filter and branch-rank learning resources cleanly without inventing links or duplicating rows."""
    ensure_catalog_seeded(db)
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    home_branch = normalize_branch_code(profile.department if profile else None)
    active_branch = normalize_branch_code(branch) if branch else home_branch
    target_role = role or (profile.target_job_role if profile else None)

    skill_names = {s.id: s.name for s in db.query(Skill).all()}
    rows = db.query(LearningResource).order_by(LearningResource.id.desc()).all()

    branch_req = normalize_branch_code(branch) if branch else None
    topic_norm = _norm(topic)
    role_norm = _norm(role)
    exam_norm = _norm(exam)
    type_norm = _norm(resource_type)
    diff_norm = _norm(difficulty)
    search_norm = _norm(search)

    items: list[dict[str, Any]] = []
    for r in rows:
        r_branch = getattr(r, "related_branch", None)
        r_topic = getattr(r, "topic", None) or skill_names.get(r.skill_id, "")
        r_role = getattr(r, "related_role", None) or ""
        r_exam = getattr(r, "related_exam", None) or ""

        if verified_only and not r.is_verified:
            continue
        if branch_req and branch_req != "ALL":
            if not r_branch or (r_branch.upper() != branch_req and r_branch.upper() != "ALL"):
                continue
        if topic_norm and topic_norm not in _norm(r_topic) and topic_norm not in _norm(r.title):
            continue
        if role_norm and role_norm not in _norm(r_role) and role_norm not in _norm(r_topic) and role_norm not in _norm(r.description):
            continue
        if exam_norm and exam_norm not in _norm(r_exam) and exam_norm not in _norm(r_topic):
            continue
        if type_norm and type_norm != "all" and type_norm != _norm(r.resource_type):
            continue
        if diff_norm and diff_norm != "all" and diff_norm != _norm(r.difficulty):
            continue
        if search_norm:
            haystack = (
                f"{_norm(r.title)} {_norm(r.description)} {_norm(r.provider)} "
                f"{_norm(r_topic)} {_norm(r_branch)} {_norm(r_role)} {_norm(r_exam)}"
            )
            if search_norm not in haystack:
                continue

        rel_score = 0
        if active_branch and r_branch and r_branch.upper() == active_branch:
            rel_score += 5
        if target_role and r_role and _norm(target_role) in _norm(r_role):
            rel_score += 4
        if exam and r_exam and _norm(exam) in _norm(r_exam):
            rel_score += 4
        if r.is_verified:
            rel_score += 2

        items.append(
            {
                "id": r.id,
                "title": r.title,
                "description": r.description or "",
                "topic": r_topic or "General",
                "provider": r.provider or "Verified Source",
                "url": r.url,
                "resource_type": r.resource_type,
                "difficulty": r.difficulty,
                "related_branch": r_branch or "General",
                "related_role": r_role or None,
                "related_exam": r_exam or None,
                "is_verified": bool(r.is_verified),
                "verification_status": "Verified" if r.is_verified else "Unverified Recommendation",
                "last_verified_at": getattr(r, "last_verified_at", None),
                "relevance_score": rel_score,
            }
        )

    items.sort(key=lambda x: (-x["relevance_score"], -int(x["is_verified"]), -x["id"]))
    return {
        "student_branch": home_branch,
        "active_filter_branch": branch_req or home_branch,
        "total_count": len(items),
        "resources": items,
    }


def search_skills_and_roles(
    db: Session,
    user: User,
    *,
    q: str = "",
    kind: str = "all",
    branch: str | None = None,
) -> dict[str, Any]:
    """Branch-prioritized search across ALL existing and expanded skills, topics, and job roles."""
    ensure_catalog_seeded(db)
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    home_branch = normalize_branch_code(branch or (profile.department if profile else None))
    query_norm = _norm(q)

    skills_out: list[dict[str, Any]] = []
    roles_out: list[dict[str, Any]] = []
    topics_out: list[dict[str, Any]] = []

    if kind in {"all", "skill", "skills"}:
        all_skills = db.query(Skill).order_by(Skill.name.asc()).all()
        for sk in all_skills:
            name_low = _norm(sk.name)
            cat_low = _norm(sk.category)
            desc_low = _norm(sk.description)
            if query_norm:
                if query_norm not in name_low and query_norm not in cat_low and query_norm not in desc_low:
                    continue
            branch_hit = bool(
                home_branch and home_branch in _CATEGORY_BRANCH_AFFINITY.get(cat_low, set())
            )
            match_rank = (
                (100 if query_norm and name_low == query_norm else 0)
                + (50 if query_norm and name_low.startswith(query_norm) else 0)
                + (30 if branch_hit else 0)
                + (10 if query_norm and query_norm in name_low else 0)
            )
            skills_out.append(
                {
                    "id": sk.id,
                    "name": sk.name,
                    "category": sk.category,
                    "description": sk.description,
                    "is_branch_relevant": branch_hit,
                    "relevance_score": match_rank,
                }
            )
        skills_out.sort(key=lambda s: (-s["relevance_score"], s["name"]))

        # Curated Skill Development topic shortcuts
        for item in CURATED_DEV_TOPICS:
            t_low = _norm(item["topic"])
            sk_low = _norm(item["skill_name"])
            if query_norm and query_norm not in t_low and query_norm not in sk_low:
                continue
            branch_hit = bool(home_branch and home_branch in item["branches"])
            rank = (
                (100 if query_norm and t_low == query_norm else 0)
                + (50 if query_norm and t_low.startswith(query_norm) else 0)
                + (30 if branch_hit else 0)
            )
            topics_out.append(
                {
                    "topic": item["topic"],
                    "skill_name": item["skill_name"],
                    "level": item["level"],
                    "branches": item["branches"],
                    "is_branch_relevant": branch_hit,
                    "relevance_score": rank,
                }
            )
        topics_out.sort(key=lambda t: (-t["relevance_score"], t["topic"]))

    if kind in {"all", "role", "roles"}:
        all_roles = list_catalog_roles_personalized(db, user, branch=None, search=None)
        for role in all_roles:
            title_low = _norm(role["title"])
            cat_low = _norm(role["category"])
            skills_text = " ".join(_norm(s) for s in role.get("required_skills", []))
            if query_norm:
                if (
                    query_norm not in title_low
                    and query_norm not in cat_low
                    and query_norm not in _norm(role["overview"])
                    and query_norm not in skills_text
                ):
                    continue
            branch_rel = int(role.get("branch_relevance") or 0)
            rank = (
                (100 if query_norm and title_low == query_norm else 0)
                + (50 if query_norm and title_low.startswith(query_norm) else 0)
                + (branch_rel * 8)
                + (20 if role.get("is_target_role") else 0)
                + (10 if query_norm and query_norm in title_low else 0)
            )
            roles_out.append(
                {
                    "id": role["id"],
                    "title": role["title"],
                    "category": role["category"],
                    "relevant_branches": role.get("relevant_branches", []),
                    "skill_match_percent": role.get("skill_match_percent", 0.0),
                    "is_target_role": role.get("is_target_role", False),
                    "is_branch_relevant": branch_rel >= 2,
                    "relevance_score": rank,
                }
            )
        roles_out.sort(key=lambda r: (-r["relevance_score"], r["title"]))

    return {
        "query": q,
        "student_branch": home_branch,
        "total_count": len(skills_out) + len(roles_out) + len(topics_out),
        "skills": skills_out,
        "roles": roles_out,
        "topics": topics_out,
    }
