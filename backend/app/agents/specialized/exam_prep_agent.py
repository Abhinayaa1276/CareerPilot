"""Agent 2: Exam Preparation Agent for Placement Prep and Competitive Exams (GATE, GRE, CAT)."""
from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.llm_client import invoke_structured_llm
from app.agents.student_context import ensure_catalog_seeded, safe_json_loads, upsert_career_goal
from app.models.coding import CodingQuestion
from app.models.module2 import ExamCatalog, ExamPrepPlan
from app.models.user import StudentProfile, User
from app.services.branch_exam_resource_seed import resolve_branch_gate_codes
from app.services.career_recommendation_seed import normalize_branch_code
from app.services.coding_seed import seed_coding_questions


class _LLMExamPlan(BaseModel):
    evaluation_guidance: str
    topic_wise_plan: list[dict[str, Any]] = Field(min_length=3, max_length=8)


def serialize_exam(exam: ExamCatalog, *, student_branch: str | None = None, preferred_gate_codes: list[str] | None = None) -> dict[str, Any]:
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
        lowered = exam_name.strip().lower()
        # Exact name or exact exam_code match first
        for ex in all_exams:
            if ex.name.lower() == lowered or (ex.exam_code and ex.exam_code.lower() == lowered):
                return ex
        # If querying generic "GATE", prefer the student's registered branch GATE paper
        if lowered == "gate" and (student_branch or raw_department):
            gate_codes = resolve_branch_gate_codes(raw_department or student_branch)
            for code in gate_codes:
                match = next((ex for ex in all_exams if ex.exam_code == code), None)
                if match:
                    return match
        for ex in all_exams:
            if lowered in ex.name.lower():
                return ex
    if student_branch or raw_department:
        gate_codes = resolve_branch_gate_codes(raw_department or student_branch)
        for code in gate_codes:
            match = next((ex for ex in all_exams if ex.exam_code == code), None)
            if match:
                return match
    return all_exams[0]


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

    # Branch-specific fallback generated strictly from the selected paper's own syllabus sections (never CSE fallback)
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


def run_exam_preparation_agent(
    db: Session,
    user: User,
    student_ctx: dict[str, Any],
    *,
    exam_id: int | None = None,
    exam_name: str | None = None,
    weak_subjects: list[str] | None = None,
    hours_per_day: int = 2,
) -> dict[str, Any]:
    """Build and store a topic-wise exam prep plan without fabricating official exam patterns."""
    profile = db.query(StudentProfile).filter(StudentProfile.user_id == user.id).first()
    raw_dept = profile.department if profile else None
    norm_branch = normalize_branch_code(raw_dept)
    preferred_codes = resolve_branch_gate_codes(raw_dept or norm_branch)

    exam = resolve_exam(
        db,
        exam_id=exam_id,
        exam_name=exam_name,
        student_branch=norm_branch,
        raw_department=raw_dept,
    )
    exam_data = serialize_exam(exam, student_branch=norm_branch, preferred_gate_codes=preferred_codes)
    upsert_career_goal(
        db,
        user,
        goal_type="exam_preparation",
        target_exam=exam.name,
    )

    sections = exam_data["sections"]
    syllabus = exam_data["syllabus"]
    normalized_weak = [w.strip() for w in (weak_subjects or []) if w.strip()]
    if not normalized_weak and sections:
        normalized_weak = [sections[0]]

    system_prompt = (
        "You are the CareerPilot Exam Preparation Agent. Build a realistic topic-wise study plan. "
        "CRITICAL RULE: Never invent official exam eligibility, cutoff scores, negative marking changes, or dates."
    )
    user_prompt = (
        f"Exam: {exam.name} ({exam.category})\n"
        f"Sections: {sections}\n"
        f"Syllabus Topics: {syllabus}\n"
        f"Declared Weak Subjects: {normalized_weak}\n"
        f"Daily Study Budget: {hours_per_day} hours/day\n"
        "Provide evaluation_guidance and topic_wise_plan items with keys: section, topics, weekly_hours, focus_strategy."
    )
    llm_out, mode, run_id = invoke_structured_llm(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        schema_model=_LLMExamPlan,
        run_name="exam_preparation_agent",
    )

    if llm_out is not None:
        topic_plan = llm_out.topic_wise_plan
        eval_guidance = llm_out.evaluation_guidance
    else:
        weekly_budget = hours_per_day * 7
        topic_plan = []
        for idx, section in enumerate(sections):
            is_weak = any(w.lower() in section.lower() for w in normalized_weak)
            share = max(2, round(weekly_budget / max(len(sections), 1)) + (2 if is_weak else 0))
            topic_plan.append(
                {
                    "section": section,
                    "topics": syllabus.get(section, [section]),
                    "weekly_hours": share,
                    "priority": "high" if is_weak or idx < 2 else "medium",
                    "focus_strategy": (
                        f"Allocate extra timed drills and error-log review to {section}."
                        if is_weak
                        else f"Maintain steady concept revision and timed practice sets for {section}."
                    ),
                }
            )
        eval_guidance = (
            f"With {hours_per_day} hrs/day ({weekly_budget} hrs/week), prioritize weak areas "
            f"({', '.join(normalized_weak)}) first using timed topic sets and Daily Assessments. "
            f"{exam.official_notice}"
        )

    questions = _questions_for_exam(exam, exam_data)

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

    return {
        "exam": exam_data,
        "topic_wise_plan": topic_plan,
        "practice_questions": questions,
        "weak_subjects": normalized_weak,
        "evaluation_guidance": eval_guidance,
        "recommended_coding_questions": [
            {"id": cq.id, "title": cq.title, "difficulty": cq.difficulty, "category": cq.category, "marks": cq.marks}
            for cq in coding_rows
        ],
        "execution_mode": mode,
        "langsmith_run_id": run_id,
    }
