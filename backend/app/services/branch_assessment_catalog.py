"""Branch-aware subject catalogs, career programming-requirement rules, and AI validation."""
from __future__ import annotations

import json
import re
from typing import Any

from sqlalchemy.orm import Session

from app.agents.student_context import safe_json_loads
from app.models.career_recommendation import AcademicBranch, JobRoleSkill
from app.models.module2 import CareerGoal, JobRole
from app.models.user import StudentProfile
from app.services.career_recommendation_seed import normalize_branch_code

# Configurable default practical & quiz subjects per academic branch.
# Admins extend or override these via AcademicBranch.subjects_json in Branch & Exam Catalog.
DEFAULT_BRANCH_SUBJECTS: dict[str, dict[str, Any]] = {
    "CE": {
        "name": "Civil Engineering",
        "practical_subjects": [
            "Structural Analysis",
            "Building Materials",
            "Surveying",
            "Geotechnical Engineering",
            "Transportation Engineering",
            "Environmental Engineering",
            "Concrete Technology",
            "Construction Management",
            "Quantity Surveying",
            "Estimation and Costing",
        ],
        "quiz_subjects": [
            "Building Materials",
            "Surveying",
            "Structural Engineering",
            "Geotechnical Engineering",
            "Transportation Engineering",
            "Environmental Engineering",
            "Construction Management",
        ],
    },
    "EEE": {
        "name": "Electrical and Electronics Engineering",
        "practical_subjects": [
            "Electrical Machines",
            "Power Systems",
            "Power Electronics",
            "Electrical Circuits",
            "Control Systems",
            "Electrical Measurements",
            "Renewable Energy",
            "Electrical Design",
        ],
        "quiz_subjects": [
            "Electrical Machines",
            "Power Systems",
            "Power Electronics",
            "Circuit Theory",
            "Control Systems",
            "Measurements and Instrumentation",
            "Renewable Energy",
        ],
    },
    "ECE": {
        "name": "Electronics and Communication Engineering",
        "practical_subjects": [
            "Digital Electronics",
            "Analog Electronics",
            "Communication Systems",
            "Microprocessors and Microcontrollers",
            "VLSI",
            "Signal Processing",
            "Embedded Systems",
            "Electronic Circuit Analysis",
        ],
        "quiz_subjects": [
            "Digital Electronics",
            "Analog Electronics",
            "Communication Systems",
            "Microprocessors",
            "VLSI",
            "Signal Processing",
            "Embedded Systems",
        ],
    },
    "ME": {
        "name": "Mechanical Engineering",
        "practical_subjects": [
            "Engineering Mechanics",
            "Thermodynamics",
            "Fluid Mechanics",
            "Strength of Materials",
            "Machine Design",
            "Manufacturing Technology",
            "Heat Transfer",
            "CAD/CAM concepts",
        ],
        "quiz_subjects": [
            "Thermodynamics",
            "Fluid Mechanics",
            "Manufacturing Technology",
            "Machine Design",
            "Engineering Mechanics",
            "Heat Transfer",
            "CAD/CAM",
        ],
    },
    "CSE": {
        "name": "Computer Science and Engineering",
        "practical_subjects": [
            "Programming Fundamentals",
            "Data Structures and Algorithms",
            "Database Management Systems",
            "SQL",
            "Object-Oriented Programming",
            "Web Development",
            "Operating Systems",
            "Computer Networks",
            "Python and Java problem-solving",
        ],
        "quiz_subjects": [
            "Programming Fundamentals",
            "Data Structures and Algorithms",
            "DBMS",
            "Operating Systems",
            "Computer Networks",
            "Artificial Intelligence",
            "Web Technologies",
            "Software Engineering",
        ],
    },
    "IT": {
        "name": "Information Technology",
        "practical_subjects": [
            "Programming",
            "Database Management",
            "Web Technologies",
            "Software Engineering",
            "Cloud Computing",
            "Cybersecurity",
            "Data Analytics",
            "Computer Networks",
        ],
        "quiz_subjects": [
            "Programming Fundamentals",
            "Data Structures and Algorithms",
            "DBMS",
            "Operating Systems",
            "Computer Networks",
            "Web Technologies",
            "Software Engineering",
        ],
    },
    "AIML": {
        "name": "AI and Machine Learning",
        "practical_subjects": [
            "Python and Data Pipelines",
            "Machine Learning",
            "Deep Learning",
            "Data Science & Statistics",
            "Natural Language Processing",
            "Computer Vision",
            "SQL",
        ],
        "quiz_subjects": [
            "Machine Learning",
            "Deep Learning",
            "Data Science & Statistics",
            "Artificial Intelligence",
            "Programming Fundamentals",
            "DBMS",
        ],
    },
}

COMMON_QUIZ_SUBJECTS: list[str] = [
    "Quantitative Aptitude",
    "Logical Reasoning",
    "Verbal Ability",
    "English Grammar",
    "English Communication",
    "Problem Solving",
    "Analytical Thinking",
    "Workplace Communication",
    "Interview Preparation",
    "General Career Readiness",
]

FOUNDATION_PRACTICAL_SUBJECTS: list[str] = [
    "Engineering Problem Solving",
    "Technical Case Analysis",
    "Applied Quantitative Calculations",
]

_PROGRAMMING_ROLE_KEYWORDS = (
    "software",
    "developer",
    "programmer",
    "full stack",
    "fullstack",
    "frontend",
    "backend",
    "java ",
    "python",
    "web ",
    "data scientist",
    "data analyst",
    "data engineer",
    "machine learning",
    "ai/ml",
    "ai engineer",
    "ml engineer",
    "nlp",
    "computer vision",
    "cloud engineer",
    "devops",
    "cybersecurity",
    "qa engineer",
    "sdet",
    "embedded",
    "firmware",
    "iot developer",
    "vlsi",
    "fpga",
    "database developer",
)

_NON_PROGRAMMING_ROLE_KEYWORDS = (
    "site engineer",
    "structural",
    "civil",
    "quantity surveyor",
    "planning engineer",
    "bim engineer",
    "construction",
    "environmental engineer",
    "electrical design",
    "power systems",
    "power electronics",
    "control systems",
    "renewable energy",
    "ev systems",
    "mechanical design",
    "cad engineer",
    "manufacturing engineer",
    "production engineer",
    "quality engineer",
    "automotive engineer",
    "industrial automation",
)

_PROGRAMMING_SUBJECT_KEYWORDS = (
    "programming",
    "coding",
    "data structures",
    "algorithms",
    "dsa",
    "java",
    "python",
    "c++",
    "javascript",
    "react",
    "web dev",
    "web tech",
    "embedded",
    "microcontroller",
    "firmware",
    "sql",
    "database",
    "dbms",
    "machine learning",
    "deep learning",
)

_PROGRAMMING_CAREER_BRANCH_MAP = {
    "software": "CSE",
    "java": "CSE",
    "python": "CSE",
    "full stack": "CSE",
    "frontend": "CSE",
    "backend": "CSE",
    "web": "IT",
    "cloud": "IT",
    "cybersecurity": "IT",
    "database": "IT",
    "data analyst": "AIML",
    "data scientist": "AIML",
    "machine learning": "AIML",
    "ai": "AIML",
    "embedded": "ECE",
    "firmware": "ECE",
    "iot": "ECE",
    "vlsi": "ECE",
    "fpga": "ECE",
}


def get_branch_catalog_with_subjects(db: Session) -> list[dict[str, Any]]:
    """Return active AcademicBranch rows merged with configurable subjects."""
    branches = db.query(AcademicBranch).filter(AcademicBranch.is_active.is_(True)).order_by(AcademicBranch.id.asc()).all()
    items: list[dict[str, Any]] = []
    seen_codes: set[str] = set()
    for b in branches:
        code = (b.code or "").strip().upper()
        seen_codes.add(code)
        defaults = DEFAULT_BRANCH_SUBJECTS.get(code, {})
        stored_subjects = safe_json_loads(getattr(b, "subjects_json", "[]"), [])
        if not isinstance(stored_subjects, list):
            stored_subjects = []
        clean_stored = [str(s).strip() for s in stored_subjects if str(s).strip()]
        practical_subjects = clean_stored or defaults.get("practical_subjects", [])
        quiz_subjects = clean_stored or defaults.get("quiz_subjects", [])
        items.append(
            {
                "id": b.id,
                "code": code,
                "name": b.name,
                "description": b.description,
                "practical_subjects": practical_subjects,
                "quiz_subjects": quiz_subjects,
                "custom_subjects": clean_stored,
            }
        )
    # Include any default branches not yet created in DB
    for code, spec in DEFAULT_BRANCH_SUBJECTS.items():
        if code not in seen_codes:
            items.append(
                {
                    "id": None,
                    "code": code,
                    "name": spec["name"],
                    "description": "",
                    "practical_subjects": spec["practical_subjects"],
                    "quiz_subjects": spec["quiz_subjects"],
                    "custom_subjects": [],
                }
            )
    return items


def _infer_career_branch(role_or_goal: str, academic_branch: str | None) -> str | None:
    text = (role_or_goal or "").strip().lower()
    if not text:
        return academic_branch
    for kw, bcode in _PROGRAMMING_CAREER_BRANCH_MAP.items():
        if kw in text:
            return bcode
    if any(k in text for k in ("site engineer", "structural", "bim", "surveyor", "civil", "construction")):
        return "CE"
    if any(k in text for k in ("electrical design", "power system", "power electronics", "control system", "ev systems", "renewable")):
        return "EEE"
    if any(k in text for k in ("electronics", "telecom", "hardware", "signal")):
        return "ECE"
    if any(k in text for k in ("mechanical", "cad", "manufacturing", "production", "automotive", "robotics")):
        return "ME"
    return academic_branch


def resolve_assessment_profile(
    db: Session,
    student_ctx: dict[str, Any],
    *,
    override_branch: str | None = None,
    override_subject: str | None = None,
    override_topic: str | None = None,
    job_role_override: str | None = None,
) -> dict[str, Any]:
    """Evaluate student academic & career profile to determine branch, subjects, and programming need."""
    academic = student_ctx.get("academic") or {}
    uid = student_ctx.get("user_id")
    db_profile = db.query(StudentProfile).filter(StudentProfile.user_id == uid).first() if uid else None
    has_active_goal = (
        db.query(CareerGoal.id).filter(CareerGoal.user_id == uid, CareerGoal.status == "active").first() is not None
        if uid
        else False
    )

    raw_dept = ((db_profile.department if db_profile else None) or academic.get("department") or "").strip()
    academic_branch = normalize_branch_code(raw_dept) or (raw_dept.upper() if raw_dept else None)

    explicit_db_role = (
        (db_profile.target_job_role if db_profile and db_profile.target_job_role else "")
        if db_profile is not None
        else (student_ctx.get("target_job_role") or "")
    )
    target_role = (job_role_override or explicit_db_role or "").strip()
    career_goal = ((db_profile.career_goal if db_profile else None) or student_ctx.get("career_goal") or "").strip()
    preferred_domain = ((db_profile.preferred_domain if db_profile else None) or student_ctx.get("preferred_domain") or "").strip()
    interests = ((db_profile.interests if db_profile else None) or student_ctx.get("interests") or "").strip()
    skill_level = ((db_profile.skill_level if db_profile else None) or student_ctx.get("skill_level") or "Beginner").strip()
    skill_names = [str(s.get("name") or "").strip() for s in (student_ctx.get("skills") or []) if s.get("name")]

    explicit_branch = normalize_branch_code(override_branch) if override_branch else None
    if not explicit_branch and override_branch and override_branch.strip().upper() in {"COMMON", "GENERAL"}:
        explicit_branch = "COMMON"

    combined_career = " ".join(x for x in (target_role, career_goal, preferred_domain) if x).lower()
    inferred_career_branch = _infer_career_branch(combined_career, academic_branch)
    effective_branch = explicit_branch or inferred_career_branch or academic_branch or "COMMON"

    profile_incomplete = not bool(academic_branch or target_role or career_goal or preferred_domain or has_active_goal)
    cross_branch = bool(
        academic_branch
        and effective_branch != "COMMON"
        and academic_branch != effective_branch
    )

    # Check JobRole structured metadata if matched in DB
    matched_role_obj: JobRole | None = None
    if target_role:
        matched_role_obj = (
            db.query(JobRole)
            .filter(JobRole.title.ilike(f"%{target_role}%"))
            .order_by(JobRole.id.asc())
            .first()
        )

    programming_required = False
    programming_reason = "Target career and academic branch focus on core domain problem-solving rather than software coding."

    subj_topic_l = f"{override_subject or ''} {override_topic or ''}".lower()
    if any(k in subj_topic_l for k in _PROGRAMMING_SUBJECT_KEYWORDS):
        programming_required = True
        programming_reason = f"Selected topic '{override_subject or override_topic}' involves programming or database implementation."
    elif any(k in combined_career for k in _PROGRAMMING_ROLE_KEYWORDS):
        programming_required = True
        programming_reason = f"Target career '{target_role or career_goal}' requires programming or technical scripting."
    elif any(k in combined_career for k in _NON_PROGRAMMING_ROLE_KEYWORDS):
        programming_required = False
        programming_reason = f"Target career '{target_role or career_goal}' focuses on core domain calculations and engineering analysis."
    elif matched_role_obj is not None:
        cat_l = (matched_role_obj.category or "").lower()
        coding_req_l = (matched_role_obj.coding_requirements or "").lower()
        role_skills = [
            rs.skill_name.lower()
            for rs in db.query(JobRoleSkill).filter(JobRoleSkill.job_role_id == matched_role_obj.id).all()
        ]
        if any(tok in cat_l for tok in ("software", "data", "ai")) or any(
            tok in coding_req_l for tok in ("java", "python", "c ", "c++", "sql", "javascript", "dsa", "algorithm", "coding")
        ) or any(sk in {"python", "java", "c", "c++", "javascript", "sql", "data structures"} for sk in role_skills):
            programming_required = True
            programming_reason = f"Role '{matched_role_obj.title}' lists programming skills in its job requirements."
    elif effective_branch in {"CSE", "IT", "AIML"} and not profile_incomplete:
        programming_required = True
        programming_reason = f"Academic branch {effective_branch} aligns with software, algorithms, and technical computing."
    elif profile_incomplete:
        programming_required = False
        programming_reason = "Profile is incomplete; offering General Engineering & Career Foundation without assuming coding."

    branch_catalog = get_branch_catalog_with_subjects(db)
    branch_entry = next((b for b in branch_catalog if b["code"] == effective_branch), None)
    if effective_branch == "COMMON" or branch_entry is None:
        practical_subjects = list(FOUNDATION_PRACTICAL_SUBJECTS)
        quiz_subjects = list(COMMON_QUIZ_SUBJECTS)
    else:
        practical_subjects = list(branch_entry["practical_subjects"])
        quiz_subjects = list(branch_entry["quiz_subjects"])

    recommended_formats = (
        ["coding", "numerical", "written"] if programming_required else ["numerical", "written"]
    )
    completion_prompt = None
    if profile_incomplete:
        completion_prompt = (
            "Complete your Academic Branch and Target Job Role in My Profile for branch-personalized assessments. "
            "Showing General Foundation questions for now."
        )

    return {
        "academic_branch": academic_branch,
        "effective_branch": effective_branch,
        "branch_name": branch_entry["name"] if branch_entry else "General Engineering & Career Foundation",
        "target_job_role": target_role or None,
        "career_goal": career_goal or None,
        "preferred_domain": preferred_domain or None,
        "interests": interests or None,
        "skill_level": skill_level,
        "skills": skill_names,
        "programming_required": programming_required,
        "programming_reason": programming_reason,
        "cross_branch_career": cross_branch,
        "profile_incomplete": profile_incomplete,
        "profile_completion_prompt": completion_prompt,
        "recommended_answer_formats": recommended_formats,
        "practical_subjects": practical_subjects,
        "quiz_subjects": quiz_subjects,
        "common_quiz_subjects": COMMON_QUIZ_SUBJECTS,
    }


def validate_generated_question_item(
    item: dict[str, Any],
    *,
    kind: str,  # "practical" | "quiz"
    programming_required: bool,
    existing_prompts: set[str] | None = None,
) -> tuple[bool, str | None, str]:
    """Validate AI-generated question structure, consistency, and relevance.

    Returns (is_valid, rejection_reason, verification_status).
    """
    prompt_key = "question_text" if kind == "quiz" else "question"
    prompt_text = str(item.get(prompt_key) or "").strip()
    if len(prompt_text) < 12:
        return False, "Question prompt is too short or empty.", "rejected"

    normalized_prompt = re.sub(r"\s+", " ", prompt_text.lower())
    if existing_prompts and normalized_prompt in existing_prompts:
        return False, "Duplicate or near-duplicate question detected.", "rejected"

    answer_fmt = str(item.get("answer_format") or item.get("question_type") or ("mcq" if kind == "quiz" else "written")).lower()
    if not programming_required and answer_fmt in {"coding", "programming"}:
        return False, "Coding question rejected for non-programming student objective.", "rejected"

    if kind == "quiz" or answer_fmt == "mcq":
        options = [str(o).strip() for o in (item.get("options") or []) if str(o).strip()]
        correct = str(item.get("correct_answer") or "").strip()
        if len(options) < 2 or len(set(o.lower() for o in options)) < 2:
            return False, "MCQ requires distinct answer options.", "rejected"
        if not correct:
            return False, "Missing expected correct answer.", "rejected"
        if correct not in options and not any(o.lower() == correct.lower() for o in options):
            return False, "Expected answer does not match any provided MCQ option.", "pending_review"
        return True, None, "verified"

    if answer_fmt == "numerical":
        try:
            exp_val = float(item.get("expected_numeric") if item.get("expected_numeric") is not None else item.get("correct_answer"))
        except (TypeError, ValueError):
            return False, "Numerical question lacks a valid numeric expected value.", "pending_review"
        tol = item.get("tolerance")
        if tol is not None:
            try:
                if float(tol) < 0:
                    return False, "Numerical tolerance cannot be negative.", "rejected"
            except (TypeError, ValueError):
                return False, "Invalid tolerance value.", "rejected"
        if not str(item.get("explanation") or "").strip():
            return False, "Numerical question lacks a solution explanation.", "pending_review"
        _ = exp_val
        return True, None, "verified"

    # Written / short answer
    explanation = str(item.get("explanation") or "").strip()
    rubric = item.get("rubric") or safe_json_loads(item.get("rubric_json"), {})
    if isinstance(rubric, dict) and rubric.get("key_concepts"):
        return True, None, "verified"
    if len(explanation) >= 20:
        return True, None, "pending_review"
    return False, "Written question lacks rubric key concepts or reference explanation.", "pending_review"


def serialize_rubric(rubric: dict[str, Any] | None) -> str:
    if not rubric:
        return json.dumps({"key_concepts": [], "min_words": 20, "max_words": 300})
    return json.dumps(rubric)
