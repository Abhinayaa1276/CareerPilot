"""Agent 2: Gemini-powered Agentic Exam Preparation Agent for Placement & Competitive Exams."""
from __future__ import annotations

import json
import logging
import re
from typing import Any, Callable
import uuid

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.orm import Session

from app.agents import llm_client
from app.agents.gemini_engine import (
    GeminiEngineResult,
    GeminiExecutionContext,
    is_gemini_configured,
    run_gemini_function_calling,
)
from app.agents.student_context import ensure_catalog_seeded, safe_json_loads, upsert_career_goal
from app.models.coding import CodingQuestion
from app.models.module2 import ExamCatalog, ExamPrepPlan
from app.models.resource import LearningResource
from app.models.user import StudentProfile, User
from app.services.branch_exam_resource_seed import resolve_branch_gate_codes
from app.services.career_recommendation_seed import normalize_branch_code
from app.services.coding_seed import seed_coding_questions

logger = logging.getLogger("careerpilot.exam_prep")

_EXAM_PREP_SYSTEM_INSTRUCTION = """You are the CareerPilot Exam Preparation Agent.
Your task is to create an accurate, personalized exam preparation strategy and topic-wise study plan for the authenticated student.

Operating rules:
1. You do NOT have the student's academic branch, prior exam plans, quiz/assessment scores, exam catalog, syllabus, or verified learning resources in advance. You MUST discover them dynamically using the provided read-only CareerPilot tools.
2. Inspect returned tool responses carefully before deciding your next action:
   - Discover the student's academic branch (`get_student_academic_details` / `get_authenticated_student_profile`) or browse relevant exams (`discover_exams`) when selecting the right paper or competitive exam.
   - Retrieve exact exam details and syllabus (`get_exam_details_and_syllabus`) and inspect specific subject topics (`get_exam_subject_topics`) when targeting declared weak areas.
   - Check the student's existing exam prep history (`get_exam_prep_progress`) and practical/quiz history (`get_quiz_performance`, `get_assessment_performance`, `get_assessment_performance_summary`) to detect incomplete topics and calibrate weekly hours & difficulty.
   - Retrieve curated study materials (`get_exam_preparation_resources`) when resources are needed.
3. CRITICAL GROUNDING RULE: Never invent exam names, official exam dates, cutoff scores, negative marking changes, syllabus sections/topics, student quiz/assessment scores, or external resource URLs. Cite ONLY facts returned by tools.
4. Honest missing-data reporting:
   - If an exam is not found (`found=false`), state that clearly in `evaluation_guidance` and `missing_info`.
   - If `syllabus_missing=true` or `topics_by_section` is empty, explicitly state the syllabus limitation in `missing_info` and `evaluation_guidance` rather than inventing syllabus topics.
   - If `get_exam_preparation_resources` returns 0 resources (`total == 0` / empty list), explicitly state in `missing_info` / `evaluation_guidance` that no verified exam resources were found in the catalog yet.
5. Adapt `weekly_hours` and `focus_strategy` realistically to `hours_per_day` (total weekly budget = `hours_per_day * 7`), declared weak subjects, preparation level, and inspected performance evidence.

Return ONLY valid JSON (no surrounding markdown prose) matching this schema:
{
  "resolved_exam_name": "<exact catalog exam name inspected, or empty string if not found>",
  "resolved_exam_id": <integer catalog exam id if inspected, or null>,
  "evaluation_guidance": "<concise grounded guidance explaining priorities, weak-subject allocation, and any missing syllabus/resource caveats>",
  "topic_wise_plan": [
    {
      "section": "<exact syllabus section name>",
      "topics": ["<syllabus topics from tool output>"],
      "weekly_hours": <integer >= 1>,
      "priority": "<high|medium|low>",
      "focus_strategy": "<concrete study & practice strategy adapted to level, weak areas, and inspected resources>"
    }
  ],
  "missing_info": ["<missing branch/exam/syllabus/resource notices if any>"],
  "evidence_used": ["<tool names inspected>"]
}
"""


class _TopicPlanItem(BaseModel):
    section: str = Field(min_length=1)
    topics: list[str] = Field(default_factory=list)
    weekly_hours: int = Field(ge=1, le=84)
    priority: str = "medium"
    focus_strategy: str = Field(min_length=1)


class _LLMExamPlan(BaseModel):
    resolved_exam_name: str | None = None
    resolved_exam_id: int | None = None
    evaluation_guidance: str = Field(min_length=1)
    topic_wise_plan: list[_TopicPlanItem] = Field(min_length=1, max_length=12)
    missing_info: list[str] = Field(default_factory=list)
    evidence_used: list[str] = Field(default_factory=list)


def serialize_exam(
    exam: ExamCatalog,
    *,
    student_branch: str | None = None,
    preferred_gate_codes: list[str] | None = None,
) -> dict[str, Any]:
    branches = safe_json_loads(getattr(exam, "relevant_branches_json", "[]"), [])
    exam_code = getattr(exam, "exam_code", None)
    preferred_codes = preferred_gate_codes or []
    is_rec = False
    rel_score = 1
    if student_branch:
        if exam_code and exam_code in preferred_codes:
            is_rec = True
            rel_score = 5 if preferred_codes and exam_code == preferred_codes[0] else 4
        elif student_branch in branches:
            is_rec = True
            rel_score = 4 if getattr(exam, "is_branch_specific", False) else 3
    return {
        "id": exam.id,
        "name": exam.name,
        "category": exam.category,
        "exam_code": exam_code,
        "relevant_branches": branches,
        "is_branch_specific": bool(getattr(exam, "is_branch_specific", False)),
        "resources": safe_json_loads(getattr(exam, "resources_json", "[]"), []),
        "is_recommended": is_rec,
        "branch_relevance": rel_score,
        "description": exam.description,
        "sections": safe_json_loads(exam.sections_json, []),
        "syllabus": safe_json_loads(exam.syllabus_json, {}),
        "official_notice": exam.official_notice,
    }


def _match_exam_in_list(
    all_exams: list[ExamCatalog],
    term: str,
    *,
    student_branch: str | None = None,
    raw_department: str | None = None,
) -> ExamCatalog | None:
    lowered = term.strip().lower()
    if not lowered:
        return None
    for ex in all_exams:
        if ex.name.lower() == lowered or (ex.exam_code and ex.exam_code.lower() == lowered):
            return ex
    if lowered == "gate" and (student_branch or raw_department):
        gate_codes = resolve_branch_gate_codes(raw_department or student_branch)
        for code in gate_codes:
            match = next((ex for ex in all_exams if ex.exam_code and ex.exam_code.lower() == code.lower()), None)
            if match is not None:
                return match
    if lowered.startswith("gate ") and len(lowered) <= 16:
        candidate_code = lowered.replace("gate", "", 1).strip()
        for ex in all_exams:
            if ex.exam_code and ex.exam_code.lower() == candidate_code:
                return ex
    for ex in all_exams:
        if lowered in ex.name.lower():
            return ex
    return None


def resolve_exam(
    db: Session,
    *,
    exam_id: int | None = None,
    exam_name: str | None = None,
    student_branch: str | None = None,
    raw_department: str | None = None,
) -> ExamCatalog:
    ensure_catalog_seeded(db)
    if exam_id is not None:
        exam = db.get(ExamCatalog, exam_id)
        if exam:
            return exam
    all_exams = db.query(ExamCatalog).order_by(ExamCatalog.id.asc()).all()
    if exam_name and exam_name.strip():
        matched = _match_exam_in_list(
            all_exams,
            exam_name,
            student_branch=student_branch,
            raw_department=raw_department,
        )
        if matched is not None:
            return matched
    if student_branch or raw_department:
        gate_codes = resolve_branch_gate_codes(raw_department or student_branch)
        for code in gate_codes:
            match = next((ex for ex in all_exams if ex.exam_code == code), None)
            if match:
                return match
    return all_exams[0]


def _inspect_exam_resolution(
    db: Session,
    *,
    exam_id: int | None,
    exam_name: str | None,
    student_branch: str | None,
    raw_department: str | None,
    agent_exam_id: int | None = None,
    agent_exam_name: str | None = None,
) -> tuple[ExamCatalog, bool, list[str]]:
    """Resolve ExamCatalog safely while recording unmatched requests honestly."""
    ensure_catalog_seeded(db)
    all_exams = (
        db.query(ExamCatalog)
        .filter(ExamCatalog.is_active.is_(True))
        .order_by(ExamCatalog.id.asc())
        .all()
    )
    if not all_exams:
        all_exams = db.query(ExamCatalog).order_by(ExamCatalog.id.asc()).all()

    warnings: list[str] = []

    if exam_id is not None:
        by_id = db.query(ExamCatalog).filter(ExamCatalog.id == exam_id, ExamCatalog.is_active.is_(True)).first()
        if by_id is not None:
            return by_id, True, warnings
        warnings.append(f"Requested exam_id={exam_id} was not found in the active ExamCatalog.")

    if exam_name and exam_name.strip():
        matched = _match_exam_in_list(
            all_exams,
            exam_name,
            student_branch=student_branch,
            raw_department=raw_department,
        )
        if matched is not None:
            return matched, True, warnings
        warnings.append(f"Requested exam '{exam_name.strip()}' was not found in the ExamCatalog.")

    if agent_exam_id is not None:
        by_agent_id = db.query(ExamCatalog).filter(ExamCatalog.id == agent_exam_id, ExamCatalog.is_active.is_(True)).first()
        if by_agent_id is not None and not warnings:
            return by_agent_id, True, warnings

    if agent_exam_name and agent_exam_name.strip() and not warnings:
        matched_agent = _match_exam_in_list(
            all_exams,
            agent_exam_name,
            student_branch=student_branch,
            raw_department=raw_department,
        )
        if matched_agent is not None:
            return matched_agent, True, warnings

    if student_branch or raw_department:
        gate_codes = resolve_branch_gate_codes(raw_department or student_branch)
        for code in gate_codes:
            match = next((ex for ex in all_exams if ex.exam_code == code), None)
            if match is not None:
                return match, False if warnings else True, warnings

    return all_exams[0], False if warnings else True, warnings


_EXAM_SAMPLE_BANK: dict[str, list[dict[str, Any]]] = {
    "Campus Placement Preparation": [
        {
            "section": "Quantitative Aptitude",
            "question": "If a student increases coding speed by 25% and reduces review time from 40 mins to 30 mins, what is the percentage time saved?",
            "options": ["20%", "25%", "30%", "15%"],
            "correct_answer": "25%",
            "explanation": "(40 - 30) / 40 * 100 = 25%.",
        },
        {
            "section": "Programming Fundamentals",
            "question": "What is the worst-case time complexity of binary search on a sorted array of N elements?",
            "options": ["O(1)", "O(log N)", "O(N)", "O(N log N)"],
            "correct_answer": "O(log N)",
            "explanation": "Each step halves the remaining search interval.",
        },
        {
            "section": "Technical MCQs",
            "question": "Which SQL clause filters grouped rows after an aggregation such as COUNT(*)?",
            "options": ["WHERE", "GROUP BY", "HAVING", "ORDER BY"],
            "correct_answer": "HAVING",
            "explanation": "WHERE filters rows before grouping; HAVING filters aggregated groups.",
        },
    ],
    "GATE (Computer Science & IT)": [
        {
            "section": "Operating Systems & DBMS",
            "question": "Which normal form eliminates transitive dependencies of non-prime attributes on a candidate key?",
            "options": ["1NF", "2NF", "3NF", "UNF"],
            "correct_answer": "3NF",
            "explanation": "Third Normal Form removes transitive functional dependencies.",
        },
        {
            "section": "Algorithms & Data Structures",
            "question": "Which graph traversal is naturally used to detect cycles in an undirected graph or compute shortest unweighted paths?",
            "options": ["BFS", "Binary Search", "Counting Sort", "Kadane's Algorithm"],
            "correct_answer": "BFS",
            "explanation": "Breadth-First Search visits vertices level-by-level for unweighted shortest paths.",
        },
    ],
    "GRE General Test": [
        {
            "section": "Quantitative Reasoning",
            "question": "If 3x + 7 = 22, what is the value of 6x - 4?",
            "options": ["24", "26", "28", "30"],
            "correct_answer": "26",
            "explanation": "3x = 15 => x = 5, so 6(5) - 4 = 26.",
        },
        {
            "section": "Verbal Reasoning",
            "question": "In Analytical Writing, what strengthens an Issue essay most effectively?",
            "options": [
                "Listing unrelated quotes",
                "Addressing counterarguments with concrete examples",
                "Repeating the prompt verbatim",
                "Avoiding a clear thesis",
            ],
            "correct_answer": "Addressing counterarguments with concrete examples",
            "explanation": "Evaluating nuanced counterexamples demonstrates analytical depth.",
        },
    ],
    "CAT": [
        {
            "section": "Quantitative Ability",
            "question": "A train covers 180 km at 60 km/h and returns at 90 km/h. What is the average speed for the round trip?",
            "options": ["72 km/h", "75 km/h", "70 km/h", "78 km/h"],
            "correct_answer": "72 km/h",
            "explanation": "Harmonic mean: 2*60*90 / (60+90) = 10800 / 150 = 72 km/h.",
        },
        {
            "section": "DILR",
            "question": "In a 4-person seating arrangement puzzle where A sits opposite B and C is to A's left, how many distinct seats remain for D around a circular table?",
            "options": ["1", "2", "3", "4"],
            "correct_answer": "1",
            "explanation": "Once 3 of 4 circular seats are fixed, the remaining seat is uniquely determined.",
        },
    ],
    "EC": [
        {
            "section": "Networks, Signals & Systems",
            "question": "For a continuous-time LTI system to be BIBO stable, the region of convergence (ROC) of its Laplace transform H(s) must:",
            "options": [
                "Include the entire left half-plane",
                "Include the jω (imaginary) axis",
                "Exclude the origin only",
                "Lie strictly in the right half-plane",
            ],
            "correct_answer": "Include the jω (imaginary) axis",
            "explanation": "Absolute integrability of h(t) holds if and only if the ROC of H(s) includes s = jω.",
        },
        {
            "section": "Digital Circuits",
            "question": "How many minimum 2-input NAND gates are required to implement a 2-input XOR gate?",
            "options": ["3", "4", "5", "6"],
            "correct_answer": "4",
            "explanation": "A standard minimal NAND realization of A XOR B uses 4 two-input NAND gates.",
        },
    ],
    "EE": [
        {
            "section": "Electrical Machines",
            "question": "In an ideal single-phase transformer, maximum efficiency occurs at the load current where:",
            "options": [
                "Core loss equals twice the copper loss",
                "Variable copper loss equals constant core (iron) loss",
                "Power factor is zero",
                "Secondary turns equal primary turns",
            ],
            "correct_answer": "Variable copper loss equals constant core (iron) loss",
            "explanation": "Differentiating efficiency wrt load current yields I^2*R_eq = P_core at maximum efficiency.",
        },
        {
            "section": "Power Systems",
            "question": "Which relay characteristic is commonly preferred for long EHV transmission line distance protection against power swings?",
            "options": ["Reactance relay", "Mho relay", "Overcurrent relay", "Differential thermal relay"],
            "correct_answer": "Mho relay",
            "explanation": "Mho relays are directional and inherently less affected by power swings on long EHV lines.",
        },
    ],
    "ME": [
        {
            "section": "Fluid Mechanics & Thermal Sciences",
            "question": "Which thermodynamic cycle consists of two reversible isothermal processes and two reversible adiabatic (isentropic) processes?",
            "options": ["Otto cycle", "Rankine cycle", "Carnot cycle", "Brayton cycle"],
            "correct_answer": "Carnot cycle",
            "explanation": "The idealized Carnot heat engine operates between two isotherms and two isentropes.",
        },
        {
            "section": "Applied Mechanics & Design",
            "question": "For a circular solid shaft of diameter d subjected solely to torque T, the maximum shear stress varies inversely with:",
            "options": ["d", "d^2", "d^3", "d^4"],
            "correct_answer": "d^3",
            "explanation": "tau_max = 16*T / (pi * d^3).",
        },
    ],
    "CE": [
        {
            "section": "Structural Engineering",
            "question": "At a point in a loaded beam where shear force changes sign (passes through zero), the bending moment is:",
            "options": ["Always zero", "At a local extremum (maximum or minimum)", "Undefined", "Equal to reaction"],
            "correct_answer": "At a local extremum (maximum or minimum)",
            "explanation": "Since dM/dx = V, V = 0 marks a stationary point (local max/min) of bending moment M.",
        },
        {
            "section": "Geotechnical Engineering",
            "question": "Terzaghi's one-dimensional consolidation theory primarily estimates:",
            "options": [
                "Ultimate pile skin friction",
                "Time rate and magnitude of primary settlement in saturated clay",
                "Asphalt binder viscosity",
                "Open-channel hydraulic jump length",
            ],
            "correct_answer": "Time rate and magnitude of primary settlement in saturated clay",
            "explanation": "1D consolidation relates excess pore water dissipation to time-dependent clay settlement.",
        },
    ],
    "DA": [
        {
            "section": "Machine Learning",
            "question": "Which regularization penalty encourages exact sparsity (many zero weights) in linear models?",
            "options": ["L2 (Ridge)", "L1 (Lasso)", "Min-Max scaling", "Dropout only at test time"],
            "correct_answer": "L1 (Lasso)",
            "explanation": "The L1 norm constraint corners intersect axes cleanly, driving irrelevant weights to zero.",
        },
        {
            "section": "Probability, Statistics & Linear Algebra",
            "question": "What is the rank of an n x n invertible matrix?",
            "options": ["0", "1", "n - 1", "n"],
            "correct_answer": "n",
            "explanation": "Invertible square matrices have full rank equal to their dimension n.",
        },
    ],
}


def _questions_for_exam(exam: ExamCatalog, exam_data: dict[str, Any]) -> list[dict[str, Any]]:
    code = getattr(exam, "exam_code", None)
    if exam.name in _EXAM_SAMPLE_BANK:
        return _EXAM_SAMPLE_BANK[exam.name]
    if code and code in _EXAM_SAMPLE_BANK:
        return _EXAM_SAMPLE_BANK[code]
    if code and code.endswith("-TECH"):
        base_code = code.split("-")[0][:2]
        if base_code in _EXAM_SAMPLE_BANK:
            return _EXAM_SAMPLE_BANK[base_code]

    generated: list[dict[str, Any]] = []
    syllabus = exam_data.get("syllabus") or {}
    for sec, topics in list(syllabus.items())[:2]:
        topic_preview = ", ".join(topics[:2]) if topics else sec
        generated.append(
            {
                "section": sec,
                "question": f"Which study strategy best targets high weightage in {exam.name} ({sec})?",
                "options": [
                    f"Concept mastery and previous-paper drills on {topic_preview}",
                    "Skipping core formulas and memorizing unrelated subjects",
                    "Ignoring General Aptitude (15% of GATE marks)",
                    "Studying without timed mock sets",
                ],
                "correct_answer": f"Concept mastery and previous-paper drills on {topic_preview}",
                "explanation": f"Focused problem solving on {topic_preview} aligns directly with {sec} in {exam.name}.",
            }
        )
    return generated or _EXAM_SAMPLE_BANK["Campus Placement Preparation"]


def _can_invoke_gemini(client_override: Any | None) -> bool:
    """Return True when Gemini execution should run, respecting live-LLM disable hooks in tests."""
    if client_override is not None:
        return True
    if not is_gemini_configured():
        return False
    fn = llm_client.is_llm_configured
    if getattr(fn, "__module__", "") != "app.agents.llm_client" and not fn():
        return False
    return True


def _build_exam_prep_user_prompt(
    *,
    exam_id: int | None,
    exam_name: str | None,
    weak_subjects: list[str] | None,
    hours_per_day: int,
    preparation_level: str | None,
    goal_note: str | None,
    student_branch: str | None = None,
    preferred_domain: str | None = None,
) -> str:
    """Build a privacy-minimized prompt with zero student PII or internal user IDs."""
    parts = [
        "Prepare a tailored exam study strategy for the current authenticated student.",
        f"Available study budget: {hours_per_day} hours/day ({hours_per_day * 7} hours/week).",
    ]
    if student_branch and student_branch.strip():
        parts.append(f"Registered academic branch: {student_branch.strip()}")
    if preferred_domain and preferred_domain.strip():
        parts.append(f"Preferred study domain: {preferred_domain.strip()}")
    if exam_id is not None:
        parts.append(f"Requested catalog exam_id: {exam_id}")
    if exam_name and exam_name.strip():
        parts.append(f"Requested exam_name: {exam_name.strip()}")
    if exam_id is None and not (exam_name and exam_name.strip()):
        parts.append(
            "No specific exam was selected in the request. Inspect the student's academic branch, career goals, "
            "and past exam progress first to choose the most suitable exam from the catalog."
        )
    cleaned_weak = [w.strip() for w in (weak_subjects or []) if w.strip()]
    if cleaned_weak:
        parts.append(f"Declared weak subjects: {', '.join(cleaned_weak)}")
    if preparation_level and preparation_level.strip():
        parts.append(f"Self-reported preparation level: {preparation_level.strip()}")
    if goal_note and goal_note.strip():
        parts.append(f"Study goal context: {goal_note.strip()}")
    parts.append(
        "Use the read-only CareerPilot tools dynamically to inspect the catalog, syllabus, subject topics, "
        "student progress, quiz/assessment history, and verified learning resources, then output valid JSON."
    )
    return "\n".join(parts)


def _parse_agentic_exam_plan_json(raw_text: str) -> _LLMExamPlan | None:
    cleaned = (raw_text or "").strip()
    if not cleaned:
        return None
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.IGNORECASE | re.DOTALL).strip()

    candidate = cleaned
    if not candidate.startswith("{"):
        match = re.search(r"\{.*\}", candidate, flags=re.DOTALL)
        if match:
            candidate = match.group(0)

    try:
        payload = json.loads(candidate)
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    try:
        return _LLMExamPlan.model_validate(payload)
    except ValidationError:
        return None


def _build_deterministic_exam_plan(
    exam: ExamCatalog,
    exam_data: dict[str, Any],
    *,
    normalized_weak: list[str],
    hours_per_day: int,
    preparation_level: str | None,
    missing_info: list[str],
) -> tuple[list[dict[str, Any]], str]:
    sections = exam_data["sections"]
    syllabus = exam_data["syllabus"]
    weekly_budget = max(1, int(hours_per_day)) * 7
    level_label = (preparation_level or "intermediate").strip().lower()

    topic_plan: list[dict[str, Any]] = []
    target_sections = sections or list(syllabus.keys()) or [exam.name]
    for idx, section in enumerate(target_sections):
        is_weak = any(w.lower() in section.lower() for w in normalized_weak)
        base_share = max(2, round(weekly_budget / max(len(target_sections), 1)))
        share = base_share + (2 if is_weak else 0)
        if level_label == "beginner":
            strategy_prefix = f"Build core fundamentals before timed drills in {section}."
        elif level_label == "advanced":
            strategy_prefix = f"Focus on speed, multi-concept past-paper sets, and error elimination in {section}."
        else:
            strategy_prefix = (
                f"Allocate extra timed drills and error-log review to {section}."
                if is_weak
                else f"Maintain steady concept revision and timed practice sets for {section}."
            )
        topic_plan.append(
            {
                "section": section,
                "topics": syllabus.get(section, [] if not syllabus else [section]),
                "weekly_hours": share,
                "priority": "high" if is_weak or idx < 2 else "medium",
                "focus_strategy": strategy_prefix,
            }
        )

    guidance_parts = [
        f"With {hours_per_day} hrs/day ({weekly_budget} hrs/week), prioritize weak areas "
        f"({', '.join(normalized_weak) or exam.name}) first using timed topic sets and Daily Assessments."
    ]
    if not syllabus:
        guidance_parts.append(
            f"Note: Detailed syllabus entries for '{exam.name}' are not currently stored in the database."
        )
    if missing_info:
        guidance_parts.append(f"Additional notices: {'; '.join(missing_info)}.")
    guidance_parts.append(exam.official_notice)
    return topic_plan, " ".join(guidance_parts).strip()


def _detect_missing_exam_info(
    db: Session,
    *,
    exam: ExamCatalog,
    exam_data: dict[str, Any],
    raw_department: str | None,
    exam_warnings: list[str],
) -> list[str]:
    missing: list[str] = list(exam_warnings)
    if not raw_department:
        missing.append("department")
    if not (exam_data.get("syllabus") or {}):
        missing.append(f"syllabus_missing:{exam.name}")

    # Check if either ExamCatalog.resources_json or LearningResource has verified items for this exam/branch
    inline_resources = exam_data.get("resources") or []
    verified_count = (
        db.query(LearningResource.id)
        .filter(
            LearningResource.is_verified.is_(True),
            LearningResource.verification_status == "verified",
        )
        .limit(1)
        .count()
    )
    if not inline_resources and verified_count == 0:
        missing.append(f"learning_resources_missing:{exam.name}")
    return missing


def run_exam_preparation_agent(
    db: Session,
    user: User,
    student_ctx: dict[str, Any],
    *,
    exam_id: int | None = None,
    exam_name: str | None = None,
    weak_subjects: list[str] | None = None,
    hours_per_day: int = 2,
    preparation_level: str | None = None,
    goal_note: str | None = None,
    use_llm: bool = True,
    persist_plan: bool = True,
    client_override: Any | None = None,
    max_iterations: int | None = None,
    max_tool_calls: int | None = None,
    max_duration_seconds: float | None = None,
    cancelled_check: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    """Run Gemini-powered agentic exam preparation with read-only tools and deterministic fallback."""
    llm_client.configure_langsmith_env()

    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    raw_dept = profile.department if profile else None
    norm_branch = normalize_branch_code(raw_dept)
    preferred_codes = resolve_branch_gate_codes(raw_dept or norm_branch)

    engine_res: GeminiEngineResult | None = None
    parsed_plan: _LLMExamPlan | None = None
    mode = "structured_fallback"
    fallback_reason: str | None = None
    run_id: str | None = None

    if use_llm and _can_invoke_gemini(client_override):
        from app.agents.tools.registry import get_tools_for_agent

        # Scoped strictly read-only tools; note that no consequential CareerGoal tool is exposed here
        tools = get_tools_for_agent("exam_preparation_agent", db=db, role=user.role)
        exec_ctx = GeminiExecutionContext(
            user_id=user.id,
            role=user.role,
            execution_id=f"exam-prep-{uuid.uuid4().hex[:12]}",
            agent_name="exam_preparation_agent",
            cancelled_check=cancelled_check,
        )
        engine_res = run_gemini_function_calling(
            system_instruction=_EXAM_PREP_SYSTEM_INSTRUCTION,
            user_prompt=_build_exam_prep_user_prompt(
                exam_id=exam_id,
                exam_name=exam_name,
                weak_subjects=weak_subjects,
                hours_per_day=hours_per_day,
                preparation_level=preparation_level or (profile.skill_level if profile else None),
                goal_note=goal_note,
                student_branch=norm_branch,
                preferred_domain=profile.preferred_domain if profile else None,
            ),
            tools=tools,
            context=exec_ctx,
            max_iterations=max_iterations,
            max_tool_calls=max_tool_calls,
            max_duration_seconds=max_duration_seconds,
            client_override=client_override,
        )
        run_id = exec_ctx.execution_id

        if engine_res.ok:
            parsed_plan = _parse_agentic_exam_plan_json(engine_res.answer or "")
            if parsed_plan is not None:
                mode = engine_res.execution_mode
            else:
                mode = "structured_fallback"
                fallback_reason = "unparseable_gemini_output"
        else:
            mode = "structured_fallback"
            fallback_reason = engine_res.error_reason or engine_res.execution_mode
    else:
        fallback_reason = "llm_disabled" if not use_llm else "gemini_not_configured"

    exam, requested_exam_found, exam_warnings = _inspect_exam_resolution(
        db,
        exam_id=exam_id,
        exam_name=exam_name,
        student_branch=norm_branch,
        raw_department=raw_dept,
        agent_exam_id=parsed_plan.resolved_exam_id if parsed_plan else None,
        agent_exam_name=parsed_plan.resolved_exam_name if parsed_plan else None,
    )
    exam_data = serialize_exam(exam, student_branch=norm_branch, preferred_gate_codes=preferred_codes)
    sections = exam_data["sections"]
    normalized_weak = [w.strip() for w in (weak_subjects or []) if w.strip()]
    if not normalized_weak and sections:
        normalized_weak = [sections[0]]

    missing_info = _detect_missing_exam_info(
        db,
        exam=exam,
        exam_data=exam_data,
        raw_department=raw_dept,
        exam_warnings=exam_warnings,
    )

    if mode in {"gemini_agentic", "gemini_single_shot"} and parsed_plan is not None:
        topic_plan = [item.model_dump() for item in parsed_plan.topic_wise_plan]
        eval_guidance = parsed_plan.evaluation_guidance
        for note in parsed_plan.missing_info:
            if note and note not in missing_info:
                missing_info.append(note)
        if not requested_exam_found and exam_warnings:
            prefix = " ".join(exam_warnings)
            if prefix.lower() not in eval_guidance.lower():
                eval_guidance = f"{prefix} {eval_guidance}".strip()
    else:
        topic_plan, eval_guidance = _build_deterministic_exam_plan(
            exam,
            exam_data,
            normalized_weak=normalized_weak,
            hours_per_day=hours_per_day,
            preparation_level=preparation_level,
            missing_info=missing_info,
        )

    questions = _questions_for_exam(exam, exam_data)

    # Preserve existing ExamPrepPlan history and exam goal tracking only for valid resolved exams
    if persist_plan and requested_exam_found:
        upsert_career_goal(
            db,
            user,
            goal_type="exam_preparation",
            target_exam=exam.name,
        )
        plan_row = ExamPrepPlan(
            user_id=user.id,
            exam_id=exam.id,
            exam_name=exam.name,
            plan_json=json.dumps(topic_plan),
            weak_subjects_json=json.dumps(normalized_weak),
        )
        db.add(plan_row)
        db.commit()

    # Only attach software coding IDE drills to exams where programming / DSA is part of the syllabus
    coding_relevant = getattr(exam, "exam_code", None) in {"PLACEMENT", "CS", "DA", "ECE-TECH", None}
    coding_rows = []
    if coding_relevant:
        if db.query(CodingQuestion.id).first() is None:
            seed_coding_questions(db)
        coding_rows = (
            db.query(CodingQuestion)
            .filter(CodingQuestion.is_published.is_(True))
            .order_by(CodingQuestion.id.asc())
            .limit(3)
            .all()
        )

    tool_trace_payload = [
        {
            "iteration": item.iteration,
            "call_index": item.call_index,
            "tool_name": item.tool_name,
            "arguments": item.arguments,
            "status": item.status,
            "duration_ms": item.duration_ms,
            "error_message": item.error_message,
        }
        for item in (engine_res.tool_trace if engine_res else [])
    ]

    agent_telemetry: dict[str, Any] = {
        "execution_mode": mode,
        "engine_execution_mode": engine_res.execution_mode if engine_res else "deterministic_fallback",
        "is_agentic": mode == "gemini_agentic",
        "requested_exam_found": requested_exam_found,
        "student_branch": norm_branch,
        "model": engine_res.model if engine_res else None,
        "iterations": engine_res.iterations if engine_res else 0,
        "tool_calls_count": engine_res.tool_calls_count if engine_res else 0,
        "tools_called": [item["tool_name"] for item in tool_trace_payload],
        "tool_trace": tool_trace_payload,
        "retry_count": engine_res.retry_count if engine_res else 0,
        "duration_ms": engine_res.duration_ms if engine_res else 0,
        "token_usage": engine_res.token_usage if engine_res else {},
        "fallback_reason": fallback_reason,
        "missing_info": missing_info,
        "evidence_used": (
            parsed_plan.evidence_used
            if parsed_plan and parsed_plan.evidence_used
            else ["exam_catalog", "student_profile"]
        ),
    }

    logger.info(
        "exam_preparation_agent completed user_id=%s exam=%s branch=%s mode=%s tool_calls=%s iterations=%s fallback_reason=%s",
        user.id,
        exam.name,
        norm_branch,
        mode,
        agent_telemetry["tool_calls_count"],
        agent_telemetry["iterations"],
        fallback_reason,
    )

    return {
        "exam": exam_data,
        "topic_wise_plan": topic_plan,
        "practice_questions": questions,
        "weak_subjects": normalized_weak,
        "evaluation_guidance": eval_guidance,
        "recommended_coding_questions": [
            {
                "id": cq.id,
                "title": cq.title,
                "difficulty": cq.difficulty,
                "category": cq.category,
                "marks": cq.marks,
            }
            for cq in coding_rows
        ],
        "execution_mode": mode,
        "langsmith_run_id": run_id,
        "agent_telemetry": agent_telemetry,
    }
