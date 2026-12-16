"""Agent 6: Daily Assessment Agent for generating, evaluating, and persisting assessments."""
from __future__ import annotations

from datetime import datetime, timezone
import json
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.llm_client import invoke_structured_llm
from app.agents.student_context import safe_json_loads
from app.models.assessment import Assessment, AssessmentAnswer, AssessmentAttempt, AssessmentQuestion
from app.models.coding import CodingQuestion
from app.models.module2 import AssessmentResult
from app.models.skill import Skill
from app.models.user import User
from app.services.coding_seed import seed_coding_questions


class _LLMAssessmentQuestion(BaseModel):
    question: str
    question_type: str = "mcq"
    options: list[str] = Field(default_factory=list)
    correct_answer: str
    explanation: str


class _LLMAssessmentSet(BaseModel):
    title: str
    description: str
    questions: list[_LLMAssessmentQuestion] = Field(min_length=3, max_length=12)


_ASSESSMENT_QUESTION_BANK: list[dict[str, Any]] = [
    {
        "topic": "Java",
        "question_type": "mcq",
        "question": "Which Java collection guarantees unique elements while preserving insertion order?",
        "options": ["HashSet", "LinkedHashSet", "TreeSet", "ArrayList"],
        "correct_answer": "LinkedHashSet",
        "explanation": "LinkedHashSet enforces uniqueness via a hash table and preserves insertion order with a doubly-linked list.",
    },
    {
        "topic": "Java",
        "question_type": "programming",
        "question": "Which keyword is used in Java to handle checked exceptions at the method signature level without catching them inside the method?",
        "options": ["catch", "throw", "throws", "finally"],
        "correct_answer": "throws",
        "explanation": "'throws' declares exceptions a method may propagate to its caller.",
    },
    {
        "topic": "Python",
        "question_type": "mcq",
        "question": "In Python, which built-in data structure is immutable and safe to use as a dictionary key if its elements are immutable?",
        "options": ["list", "set", "tuple", "dict"],
        "correct_answer": "tuple",
        "explanation": "Tuples are immutable and hashable when all contained elements are hashable.",
    },
    {
        "topic": "Python",
        "question_type": "short_answer",
        "question": "What Python keyword defines an asynchronous coroutine function that can use 'await'?",
        "options": [],
        "correct_answer": "async",
        "explanation": "'async def' defines a coroutine function in Python.",
    },
    {
        "topic": "SQL",
        "question_type": "mcq",
        "question": "Which SQL join returns all rows from the left table and matching rows from the right table, filling NULL when no match exists?",
        "options": ["INNER JOIN", "LEFT JOIN", "CROSS JOIN", "SELF JOIN"],
        "correct_answer": "LEFT JOIN",
        "explanation": "LEFT JOIN preserves every row from the left table regardless of matches on the right.",
    },
    {
        "topic": "Data Structures and Algorithms",
        "question_type": "aptitude",
        "question": "If an algorithm takes O(N log N) operations and N doubles from 1,024 to 2,048, roughly by what factor does runtime grow?",
        "options": ["~1.1x", "~2.2x", "~4.0x", "~8.0x"],
        "correct_answer": "~2.2x",
        "explanation": "2048*11 / (1024*10) = 2 * 1.1 = 2.2x.",
    },
    {
        "topic": "React",
        "question_type": "mcq",
        "question": "Which React hook lets you run side effects such as fetching API data after rendering?",
        "options": ["useState", "useMemo", "useEffect", "useRef"],
        "correct_answer": "useEffect",
        "explanation": "useEffect synchronizes a component with external systems after commit.",
    },
    {
        "topic": "Aptitude",
        "question_type": "aptitude",
        "question": "A project milestone takes 12 hours for 1 developer. Working cleanly at equal pace without overhead, how many hours would 3 developers take in parallel?",
        "options": ["3 hours", "4 hours", "6 hours", "9 hours"],
        "correct_answer": "4 hours",
        "explanation": "12 developer-hours / 3 developers = 4 hours.",
    },
]


def _select_curated_questions(topic: str, count: int) -> list[dict[str, Any]]:
    topic_lower = topic.lower()
    matched = [q for q in _ASSESSMENT_QUESTION_BANK if topic_lower in q["topic"].lower() or q["topic"].lower() in topic_lower]
    remaining = [q for q in _ASSESSMENT_QUESTION_BANK if q not in matched]
    ordered = matched + remaining
    return ordered[:count]


def serialize_assessment_package(
    assessment: Assessment,
    questions: list[AssessmentQuestion],
    *,
    category: str,
    topic: str,
    duration_minutes: int,
    execution_mode: str = "stored",
) -> dict[str, Any]:
    return {
        "id": assessment.id,
        "title": assessment.title,
        "description": assessment.description,
        "category": category,
        "topic": topic,
        "difficulty": assessment.difficulty,
        "duration_minutes": duration_minutes,
        "questions": [
            {
                "id": q.id,
                "assessment_id": q.assessment_id,
                "question": q.question,
                "question_type": q.question_type,
                "difficulty": q.difficulty,
                "options": safe_json_loads(q.options_json, []),
                "skill_id": q.skill_id,
            }
            for q in questions
        ],
        "execution_mode": execution_mode,
    }


def run_daily_assessment_agent(
    db: Session,
    user: User,
    student_ctx: dict[str, Any],
    *,
    category: str = "daily",
    topic: str | None = None,
    job_role: str | None = None,
    difficulty: str = "intermediate",
    question_count: int = 6,
    duration_minutes: int = 15,
) -> dict[str, Any]:
    """Generate and persist an assessment tailored to the student's topic/job/skill without exposing answers."""
    resolved_topic = (
        (topic or "").strip()
        or (job_role or "").strip()
        or student_ctx.get("target_job_role")
        or "Software Engineering"
    )
    skill_obj = db.query(Skill).filter(Skill.name.ilike(resolved_topic)).first()

    llm_out, mode, run_id = invoke_structured_llm(
        system_prompt=(
            "You are the CareerPilot Daily Assessment Agent. Generate accurate, unambiguous "
            "technical, aptitude, programming, or short-answer questions with concise explanations."
        ),
        user_prompt=(
            f"Category: {category} | Topic/Role: {resolved_topic} | Difficulty: {difficulty}\n"
            f"Question Count: {question_count}\n"
            "Mix mcq, aptitude, programming, and short_answer types. For mcq/aptitude/programming include 4 options and exact correct_answer."
        ),
        schema_model=_LLMAssessmentSet,
        run_name="daily_assessment_agent",
    )

    if llm_out is not None and llm_out.questions:
        title = llm_out.title
        desc = llm_out.description
        q_items = [q.model_dump() for q in llm_out.questions[:question_count]]
    else:
        title = f"{resolved_topic} — {category.title()} Assessment ({difficulty.title()})"
        desc = f"Timed {duration_minutes}-minute {category} assessment covering {resolved_topic} concepts and aptitude."
        q_items = _select_curated_questions(resolved_topic, question_count)

    assessment = Assessment(
        title=title[:160],
        description=desc,
        difficulty=difficulty,
    )
    db.add(assessment)
    db.flush()

    created_questions: list[AssessmentQuestion] = []
    for item in q_items:
        q_row = AssessmentQuestion(
            assessment_id=assessment.id,
            question=item["question"],
            question_type=item.get("question_type", "mcq"),
            difficulty=difficulty,
            options_json=json.dumps(item.get("options", [])),
            correct_answer=item["correct_answer"],
            explanation=item.get("explanation", f"Topic focus: {resolved_topic}"),
            skill_id=skill_obj.id if skill_obj else None,
        )
        db.add(q_row)
        created_questions.append(q_row)

    db.commit()
    for q_row in created_questions:
        db.refresh(q_row)

    if db.query(CodingQuestion.id).first() is None:
        seed_coding_questions(db)
    coding_rows = (
        db.query(CodingQuestion)
        .filter(CodingQuestion.is_published.is_(True))
        .order_by(CodingQuestion.id.asc())
        .limit(3)
        .all()
    )
    pkg = serialize_assessment_package(
        assessment,
        created_questions,
        category=category,
        topic=resolved_topic,
        duration_minutes=duration_minutes,
        execution_mode=mode,
    )
    pkg["recommended_coding_questions"] = [
        {"id": cq.id, "title": cq.title, "difficulty": cq.difficulty, "category": cq.category, "marks": cq.marks}
        for cq in coding_rows
    ]
    pkg["langsmith_run_id"] = run_id
    return pkg


def _is_answer_correct(question: AssessmentQuestion, submitted: str) -> bool:
    expected = (question.correct_answer or "").strip().casefold()
    actual = submitted.strip().casefold()
    if not expected or not actual:
        return False
    if question.question_type == "short_answer":
        return expected == actual or expected in actual
    return expected == actual


def evaluate_assessment_submission(
    db: Session,
    user: User,
    *,
    assessment_id: int,
    answers: list[dict[str, Any]],
    time_taken_seconds: int = 0,
    category: str = "daily",
) -> dict[str, Any]:
    """Deterministically score an assessment submission, identify weak topics, and persist AssessmentResult."""
    assessment = db.get(Assessment, assessment_id)
    if not assessment:
        raise ValueError("Assessment not found")

    attempt = AssessmentAttempt(
        user_id=user.id,
        assessment_id=assessment_id,
        total_questions=len(answers),
        status="submitted",
        submitted_at=datetime.now(timezone.utc),
    )
    db.add(attempt)
    db.flush()

    score = 0
    weak_topics: list[str] = []
    breakdown: list[dict[str, Any]] = []

    for ans in answers:
        q = db.get(AssessmentQuestion, ans["question_id"])
        if not q or q.assessment_id != assessment_id:
            raise ValueError(f"Question {ans['question_id']} does not belong to assessment {assessment_id}")
        is_correct = _is_answer_correct(q, ans["answer"])
        score += int(is_correct)
        if not is_correct:
            topic_label = q.question_type.replace("_", " ").title()
            if q.skill and q.skill.name:
                topic_label = q.skill.name
            if topic_label not in weak_topics:
                weak_topics.append(topic_label)
        db.add(
            AssessmentAnswer(
                attempt_id=attempt.id,
                question_id=q.id,
                answer=ans["answer"],
                is_correct=is_correct,
            )
        )
        breakdown.append(
            {
                "question_id": q.id,
                "question": q.question,
                "submitted_answer": ans["answer"],
                "correct_answer": q.correct_answer,
                "is_correct": is_correct,
                "explanation": q.explanation or "Review core fundamentals for this topic.",
            }
        )

    attempt.score = score
    total = len(answers)
    percentage = round((score / total) * 100, 1) if total else 0.0
    topic_name = assessment.title.split("—")[0].strip()

    if percentage >= 80:
        feedback = f"Strong performance ({score}/{total}, {percentage}%). Maintain momentum with advanced challenges."
    elif weak_topics:
        feedback = (
            f"Scored {score}/{total} ({percentage}%). Practice recommended in: {', '.join(weak_topics)}."
        )
    else:
        feedback = f"Scored {score}/{total} ({percentage}%). Review incorrect explanations to strengthen recall."

    res_row = AssessmentResult(
        user_id=user.id,
        assessment_id=assessment_id,
        attempt_id=attempt.id,
        assessment_category=category,
        topic=topic_name,
        score=score,
        total_questions=total,
        percentage=percentage,
        time_taken_seconds=time_taken_seconds,
        weak_topics_json=json.dumps(weak_topics),
        feedback_summary=feedback,
    )
    db.add(res_row)
    db.commit()
    db.refresh(res_row)

    return {
        "result_id": res_row.id,
        "attempt_id": attempt.id,
        "assessment_id": assessment_id,
        "topic": topic_name,
        "score": score,
        "total_questions": total,
        "percentage": percentage,
        "time_taken_seconds": time_taken_seconds,
        "weak_topics": weak_topics,
        "feedback_summary": feedback,
        "question_breakdown": breakdown,
        "created_at": res_row.created_at,
    }
