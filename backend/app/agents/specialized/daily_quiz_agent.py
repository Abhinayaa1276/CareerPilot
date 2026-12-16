"""Agent 7: Daily Quiz Agent generating randomized non-repeating daily & topic-wise quizzes."""
from __future__ import annotations

from datetime import date, datetime, timezone
import json
import random
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.llm_client import invoke_structured_llm
from app.agents.student_context import safe_json_loads
from app.models.module2 import Quiz, QuizAttempt, QuizQuestion
from app.models.user import User


class _LLMQuizItem(BaseModel):
    question_format: str = "mcq"
    question_text: str
    options: list[str] = Field(default_factory=list)
    correct_answer: str
    explanation: str


class _LLMQuizPayload(BaseModel):
    title: str
    questions: list[_LLMQuizItem] = Field(min_length=5, max_length=8)


_QUIZ_BANK: list[dict[str, Any]] = [
    # Java & OOP & Loops (5+ MCQs, 2+ Conceptual, 1+ Output Prediction)
    {"topic": "Java Loops", "format": "mcq", "difficulty": "easy", "question_text": "Which Java loop guarantees its body executes at least once before checking the condition?", "options": ["for", "while", "do-while", "enhanced for"], "correct_answer": "do-while", "explanation": "A do-while loop evaluates the condition after running the loop body."},
    {"topic": "Java Loops", "format": "mcq", "difficulty": "easy", "question_text": "Which keyword immediately skips the remaining statements in the current iteration and moves to the next iteration?", "options": ["break", "continue", "return", "skip"], "correct_answer": "continue", "explanation": "continue jumps to the loop update/condition check for the next iteration."},
    {"topic": "Java Loops", "format": "mcq", "difficulty": "medium", "question_text": "In a Java enhanced for-each loop `for (int x : arr)`, what does `x` hold on each step?", "options": ["Array index", "Element value copy", "Memory address", "Array length"], "correct_answer": "Element value copy", "explanation": "For primitive arrays, the loop variable holds a copy of each element's value."},
    {"topic": "Java Loops", "format": "mcq", "difficulty": "medium", "question_text": "What terminates only the innermost loop in nested loops when used without a label?", "options": ["System.exit(0)", "break", "continue", "yield"], "correct_answer": "break", "explanation": "An unlabeled break exits only its enclosing loop or switch."},
    {"topic": "Java Loops", "format": "mcq", "difficulty": "hard", "question_text": "What is the time complexity of two nested loops where outer runs N times and inner runs i times (1..N)?", "options": ["O(N)", "O(N log N)", "O(N^2)", "O(log N)"], "correct_answer": "O(N^2)", "explanation": "1 + 2 + ... + N = N(N+1)/2 = O(N^2)."},
    {"topic": "Java Loops", "format": "conceptual", "difficulty": "medium", "question_text": "Conceptual: When should you prefer a standard index-based `for` loop over an enhanced `for-each` loop in Java?", "options": ["When you need to modify elements by index or know the element index", "When iterating without indices", "When looping indefinitely", "Never"], "correct_answer": "When you need to modify elements by index or know the element index", "explanation": "Enhanced for-each hides the index and cannot reassign array slots directly."},
    {"topic": "Java Loops", "format": "conceptual", "difficulty": "medium", "question_text": "Conceptual: Why does calling `list.remove(...)` inside an enhanced for-each loop over an ArrayList throw ConcurrentModificationException?", "options": ["ArrayList uses fail-fast iterators tracking modCount", "for-each converts lists to arrays", "remove() returns void", "Java forbids deleting strings"], "correct_answer": "ArrayList uses fail-fast iterators tracking modCount", "explanation": "Mutating structure directly invalidates the Iterator's expected modCount; use Iterator.remove() or removeIf()."},
    {"topic": "Java Loops", "format": "output_prediction", "difficulty": "medium", "question_text": "Output Prediction: What prints for `int s=0; for(int i=1;i<=4;i++){ if(i==3) continue; s+=i; } System.out.println(s);`?", "options": ["7", "10", "6", "4"], "correct_answer": "7", "explanation": "i=1 (+1), i=2 (+2), i=3 skipped, i=4 (+4) => 1+2+4 = 7."},
    # Python & FastAPI & SQL & DSA
    {"topic": "Python", "format": "mcq", "difficulty": "easy", "question_text": "Which method adds a single item to the end of a Python list in-place?", "options": ["add()", "append()", "extend()", "push()"], "correct_answer": "append()", "explanation": "append(x) appends a single item to the list."},
    {"topic": "Python", "format": "mcq", "difficulty": "medium", "question_text": "What does `[x*2 for x in range(4) if x % 2 == 1]` evaluate to?", "options": ["[0, 2, 4, 6]", "[2, 6]", "[1, 3]", "[0, 4]"], "correct_answer": "[2, 6]", "explanation": "Odd numbers in range(4) are 1 and 3; multiplied by 2 gives [2, 6]."},
    {"topic": "Python", "format": "mcq", "difficulty": "medium", "question_text": "Which HTTP status code best represents a newly created resource in FastAPI?", "options": ["200", "201", "204", "409"], "correct_answer": "201", "explanation": "201 Created signals successful resource creation."},
    {"topic": "SQL", "format": "mcq", "difficulty": "easy", "question_text": "Which SQL constraint enforces uniqueness and non-null values for every row in a column?", "options": ["FOREIGN KEY", "PRIMARY KEY", "CHECK", "DEFAULT"], "correct_answer": "PRIMARY KEY", "explanation": "A PRIMARY KEY uniquely identifies every row and forbids NULL."},
    {"topic": "SQL", "format": "mcq", "difficulty": "hard", "question_text": "Which index type speeds up equality and range lookups on ordered columns in B-tree relational engines?", "options": ["Full-text scan", "B-Tree index", "Cartesian index", "View trigger"], "correct_answer": "B-Tree index", "explanation": "Relational databases such as PostgreSQL and SQLite use B-Tree indexes by default for equality and range scans."},
    {"topic": "Python", "format": "conceptual", "difficulty": "medium", "question_text": "Conceptual: Why is mutable default argument `def f(items=[]):` dangerous in Python?", "options": ["The default list is created once at function definition and shared across calls", "Lists cannot be defaults", "Python raises SyntaxError", "It slows down imports"], "correct_answer": "The default list is created once at function definition and shared across calls", "explanation": "Use `items=None` and initialize inside the function body."},
    {"topic": "SQL", "format": "conceptual", "difficulty": "medium", "question_text": "Conceptual: Why should backend queries always use parameterized bindings instead of string formatting SQL?", "options": ["Prevent SQL injection and allow query plan reuse", "Make queries longer", "Bypass database transactions", "Disable indexes"], "correct_answer": "Prevent SQL injection and allow query plan reuse", "explanation": "Bound parameters keep user data separate from SQL syntax."},
    {"topic": "Python", "format": "output_prediction", "difficulty": "medium", "question_text": "Output Prediction: What does `print(len({'a': 1, 'b': 2, 'a': 3}))` output?", "options": ["2", "3", "1", "Error"], "correct_answer": "2", "explanation": "Dictionary keys are unique; assigning 'a': 3 overwrites 'a': 1, leaving 2 keys."},
]


def _pick_quiz_questions(
    db: Session,
    user_id: int,
    topic: str,
    difficulty: str,
) -> list[dict[str, Any]]:
    recent_texts = {
        row[0]
        for row in (
            db.query(QuizQuestion.question_text)
            .join(Quiz, Quiz.id == QuizQuestion.quiz_id)
            .filter(Quiz.user_id == user_id)
            .order_by(QuizQuestion.id.desc())
            .limit(24)
            .all()
        )
    }

    topic_l = topic.lower()
    fresh_pool = [q for q in _QUIZ_BANK if q["question_text"] not in recent_texts]
    pool = fresh_pool if len(fresh_pool) >= 8 else list(_QUIZ_BANK)

    def score_item(item: dict[str, Any]) -> tuple[int, int, float]:
        topic_hit = 1 if (topic_l in item["topic"].lower() or item["topic"].lower() in topic_l) else 0
        diff_hit = 1 if item["difficulty"] == difficulty else 0
        return (topic_hit, diff_hit, random.random())

    ranked = sorted(pool, key=score_item, reverse=True)
    mcqs = [q for q in ranked if q["format"] == "mcq"][:5]
    conceptual = [q for q in ranked if q["format"] == "conceptual"][:2]
    output_q = [q for q in ranked if q["format"] == "output_prediction"][:1]

    selected = mcqs + conceptual + output_q
    if len(selected) < 8:
        for q in ranked:
            if q not in selected:
                selected.append(q)
            if len(selected) == 8:
                break
    return selected


def serialize_quiz_package(
    db: Session,
    quiz: Quiz,
    *,
    execution_mode: str = "stored",
) -> dict[str, Any]:
    attempts = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.user_id == quiz.user_id)
        .order_by(QuizAttempt.id.desc())
        .limit(8)
        .all()
    )
    return {
        "id": quiz.id,
        "title": quiz.title,
        "topic": quiz.topic,
        "difficulty": quiz.difficulty,
        "quiz_type": quiz.quiz_type,
        "scheduled_date": quiz.scheduled_date,
        "status": quiz.status,
        "questions": [
            {
                "id": q.id,
                "question_format": q.question_format,
                "difficulty": q.difficulty,
                "topic": q.topic,
                "question_text": q.question_text,
                "options": safe_json_loads(q.options_json, []),
            }
            for q in quiz.questions
        ],
        "recent_attempts": [
            {
                "id": a.id,
                "quiz_id": a.quiz_id,
                "score": a.score,
                "total_questions": a.total_questions,
                "percentage": a.percentage,
                "weak_topics": safe_json_loads(a.weak_topics_json, []),
                "completed_at": a.completed_at,
            }
            for a in attempts
        ],
        "execution_mode": execution_mode,
    }


def run_daily_quiz_agent(
    db: Session,
    user: User,
    student_ctx: dict[str, Any],
    *,
    topic: str | None = None,
    difficulty: str = "medium",
    quiz_type: str = "daily",
) -> dict[str, Any]:
    """Generate a daily/topic quiz with 5 MCQs, 2 conceptual questions, and 1 output prediction."""
    resolved_topic = (topic or "").strip() or student_ctx.get("target_job_role") or "Java Loops"
    today = date.today()

    llm_out, mode, run_id = invoke_structured_llm(
        system_prompt=(
            "You are the CareerPilot Daily Quiz Agent. Create a focused 8-question practice quiz "
            "containing 5 MCQs ('mcq'), 2 conceptual questions ('conceptual'), and 1 output prediction "
            "question ('output_prediction'). Provide 4 clear options and exact correct_answer."
        ),
        user_prompt=(
            f"Topic: {resolved_topic} | Difficulty: {difficulty} | Type: {quiz_type}\n"
            "Return title and 8 questions (question_format, question_text, options, correct_answer, explanation)."
        ),
        schema_model=_LLMQuizPayload,
        run_name="daily_quiz_agent",
        temperature=0.4,
    )

    if llm_out is not None and llm_out.questions:
        title = llm_out.title[:180]
        q_specs = [
            {
                "format": q.question_format,
                "difficulty": difficulty,
                "topic": resolved_topic,
                "question_text": q.question_text,
                "options": q.options,
                "correct_answer": q.correct_answer,
                "explanation": q.explanation,
            }
            for q in llm_out.questions[:8]
        ]
    else:
        title = f"Daily Practice Quiz: {resolved_topic} ({difficulty.title()})"
        q_specs = _pick_quiz_questions(db, user.id, resolved_topic, difficulty)

    quiz = Quiz(
        user_id=user.id,
        title=title,
        topic=resolved_topic,
        difficulty=difficulty,
        quiz_type=quiz_type,
        scheduled_date=today,
        status="ready",
    )
    db.add(quiz)
    db.flush()

    for q in q_specs:
        db.add(
            QuizQuestion(
                quiz_id=quiz.id,
                question_format=q.get("format", "mcq"),
                difficulty=q.get("difficulty", difficulty),
                topic=q.get("topic", resolved_topic),
                question_text=q["question_text"],
                options_json=json.dumps(q.get("options", [])),
                correct_answer=q["correct_answer"],
                explanation=q.get("explanation", ""),
            )
        )

    db.commit()
    db.refresh(quiz)
    pkg = serialize_quiz_package(db, quiz, execution_mode=mode)
    pkg["langsmith_run_id"] = run_id
    return pkg


def get_or_create_daily_quiz(db: Session, user: User, student_ctx: dict[str, Any]) -> dict[str, Any]:
    """Retrieve today's active quiz for the user, or generate one automatically."""
    today = date.today()
    existing = (
        db.query(Quiz)
        .filter(Quiz.user_id == user.id, Quiz.scheduled_date == today)
        .order_by(Quiz.id.desc())
        .first()
    )
    if existing and existing.questions:
        return serialize_quiz_package(db, existing, execution_mode="stored")
    return run_daily_quiz_agent(db, user, student_ctx, quiz_type="daily", difficulty="medium")


def evaluate_quiz_submission(
    db: Session,
    user: User,
    *,
    quiz_id: int,
    answers: list[dict[str, Any]],
) -> dict[str, Any]:
    """Deterministically grade quiz submission, produce instant explanations, and persist QuizAttempt."""
    quiz = db.query(Quiz).filter(Quiz.id == quiz_id, Quiz.user_id == user.id).first()
    if not quiz:
        raise ValueError("Quiz not found")

    q_map = {q.id: q for q in quiz.questions}
    score = 0
    weak_topics: list[str] = []
    feedback: list[dict[str, Any]] = []

    for ans in answers:
        q = q_map.get(ans["question_id"])
        if not q:
            raise ValueError(f"Question {ans['question_id']} does not belong to quiz {quiz_id}")
        is_correct = q.correct_answer.strip().casefold() == ans["answer"].strip().casefold()
        score += int(is_correct)
        if not is_correct and q.topic not in weak_topics:
            weak_topics.append(q.topic)
        feedback.append(
            {
                "question_id": q.id,
                "question_format": q.question_format,
                "question_text": q.question_text,
                "submitted_answer": ans["answer"],
                "correct_answer": q.correct_answer,
                "is_correct": is_correct,
                "explanation": q.explanation,
            }
        )

    total = len(answers)
    percentage = round((score / total) * 100, 1) if total else 0.0
    now = datetime.now(timezone.utc)
    quiz.status = "completed"

    attempt = QuizAttempt(
        quiz_id=quiz.id,
        user_id=user.id,
        score=score,
        total_questions=total,
        percentage=percentage,
        answers_json=json.dumps(answers),
        feedback_json=json.dumps(feedback),
        weak_topics_json=json.dumps(weak_topics),
        completed_at=now,
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)

    return {
        "attempt_id": attempt.id,
        "quiz_id": quiz.id,
        "topic": quiz.topic,
        "score": score,
        "total_questions": total,
        "percentage": percentage,
        "weak_topics": weak_topics,
        "feedback": feedback,
        "completed_at": attempt.completed_at,
    }
