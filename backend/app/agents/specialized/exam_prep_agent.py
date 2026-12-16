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
from app.models.user import User
from app.services.coding_seed import seed_coding_questions


class _LLMExamPlan(BaseModel):
    evaluation_guidance: str
    topic_wise_plan: list[dict[str, Any]] = Field(min_length=3, max_length=8)


def serialize_exam(exam: ExamCatalog) -> dict[str, Any]:
    return {
        "id": exam.id,
        "name": exam.name,
        "category": exam.category,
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
) -> ExamCatalog:
    ensure_catalog_seeded(db)
    if exam_id is not None:
        exam = db.get(ExamCatalog, exam_id)
        if exam:
            return exam
    all_exams = db.query(ExamCatalog).order_by(ExamCatalog.id.asc()).all()
    if exam_name and exam_name.strip():
        lowered = exam_name.strip().lower()
        for ex in all_exams:
            if ex.name.lower() == lowered or lowered in ex.name.lower():
                return ex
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
}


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
    exam = resolve_exam(db, exam_id=exam_id, exam_name=exam_name)
    exam_data = serialize_exam(exam)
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

    questions = _EXAM_SAMPLE_BANK.get(exam.name, _EXAM_SAMPLE_BANK["Campus Placement Preparation"])

    plan_row = ExamPrepPlan(
        user_id=user.id,
        exam_id=exam.id,
        exam_name=exam.name,
        plan_json=json.dumps(topic_plan),
        weak_subjects_json=json.dumps(normalized_weak),
    )
    db.add(plan_row)
    db.commit()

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
