"""Comprehensive independent tests for Steps 9 & 10: Agentic Daily Assessment & Daily Quiz Agents."""
from __future__ import annotations

import json
from types import SimpleNamespace

from google.genai import errors as genai_errors

from app.agents.specialized.daily_assessment_agent import (
    evaluate_assessment_submission,
    run_daily_assessment_agent,
)
from app.agents.specialized.daily_quiz_agent import (
    evaluate_quiz_submission,
    run_daily_quiz_agent,
)
from app.agents.student_context import load_student_context
from app.agents.tools.registry import AGENT_TOOL_ALLOWLISTS
from app.core.database import SessionLocal
from app.models.assessment import AssessmentQuestion
from app.models.module2 import QuizQuestion
from app.models.user import User


def _extract_func_responses(contents: list) -> dict[str, dict]:
    found: dict[str, dict] = {}
    for item in contents:
        for part in (getattr(item, "parts", None) or []):
            fr = getattr(part, "function_response", None)
            if fr is not None:
                raw = dict(getattr(fr, "response", {}) or {})
                found[getattr(fr, "name", "")] = dict(raw.get("result", raw)) if isinstance(raw.get("result"), dict) else raw
    return found


def _make_fake_response(*, text: str | None = None, function_calls: list[dict] | None = None):
    parts = []
    fc_objs = []
    for idx, fc in enumerate(function_calls or []):
        ns = SimpleNamespace(name=fc["name"], args=fc.get("args", {}), id=fc.get("id", f"aq_fc_{idx}"))
        fc_objs.append(ns)
        parts.append(SimpleNamespace(function_call=ns, text=None))
    if text:
        parts.append(SimpleNamespace(function_call=None, text=text))
    return SimpleNamespace(
        text=text,
        function_calls=fc_objs or None,
        candidates=[SimpleNamespace(content=SimpleNamespace(role="model", parts=parts))],
        usage_metadata=SimpleNamespace(prompt_token_count=25, candidates_token_count=15, total_token_count=40),
        parsed=None,
    )


class _ScriptedClient:
    def __init__(self, steps):
        self._steps = list(steps)
        self.calls: list[dict] = []
        self.models = self

    def generate_content(self, *, model, contents, config):
        self.calls.append({"model": model, "contents": list(contents), "config": config})
        nxt = self._steps.pop(0)
        if isinstance(nxt, Exception):
            raise nxt
        if callable(nxt):
            return nxt(len(self.calls), list(contents), config)
        return nxt


def _create_verified_student(client, *, email: str, department: str, target_role: str):
    reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Confidential Assess Learner", "email": email, "password": "Password123!"},
    )
    assert reg.status_code == 201
    with SessionLocal() as db:
        u = db.query(User).filter(User.email == email).first()
        u.email_verified = True
        db.commit()
        uid = u.id
    login = client.post("/api/auth/student/login", json={"email": email, "password": "Password123!", "remember_me": True})
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    upd = client.put(
        "/api/student/profile",
        headers=headers,
        json={"department": department, "target_job_role": target_role, "technical_skills": "Control Systems: Beginner"},
    )
    assert upd.status_code == 200
    return uid, headers


def test_assessment_agentic_bank_inspection_coverage_and_hidden_keys(client):
    assert "get_authenticated_student_profile" not in AGENT_TOOL_ALLOWLISTS["daily_assessment_agent"]
    uid, _ = _create_verified_student(
        client,
        email="assess_ece@example.com",
        department="Electronics and Communication Engineering",
        target_role="Embedded Systems Engineer",
    )

    def _step2(step_idx, contents, config):
        seen = _extract_func_responses(contents)
        bank = seen["inspect_practical_question_bank"]
        serialized = json.dumps(seen)
        # Never leak hidden answers, rubrics, or PII in tool responses
        assert "correct_answer" not in serialized
        assert "expected_numeric" not in serialized
        assert "rubric_json" not in serialized
        assert "Confidential Assess Learner" not in serialized
        assert "assess_ece@example.com" not in serialized
        assert bank["effective_branch"] == "ECE"
        return _make_fake_response(
            function_calls=[
                {
                    "name": "evaluate_assessment_coverage",
                    "args": {"branch_code": "ECE", "subject": "Digital Electronics", "topic": "Logic Gates", "difficulty": "intermediate", "question_count": 4},
                }
            ]
        )

    def _step3(step_idx, contents, config):
        return _make_fake_response(
            text=json.dumps(
                {
                    "selected_subject": "Digital Electronics",
                    "selected_topic": "Logic Gates",
                    "recommended_difficulty": "intermediate",
                    "preferred_answer_format": None,
                    "selection_rationale": "ECE student needs practical verification in Digital Electronics.",
                    "supplemental_questions": [],
                    "evidence_used": ["get_skill_learning_context", "inspect_practical_question_bank", "evaluate_assessment_coverage"],
                }
            )
        )

    fake_client = _ScriptedClient(
        [
            _make_fake_response(
                function_calls=[
                    {"name": "get_skill_learning_context", "args": {}},
                    {"name": "inspect_practical_question_bank", "args": {"branch_code": "ECE"}},
                ]
            ),
            _step2,
            _step3,
        ]
    )

    with SessionLocal() as db:
        user = db.get(User, uid)
        pkg = run_daily_assessment_agent(
            db,
            user,
            load_student_context(db, user),
            category="practical",
            difficulty="intermediate",
            question_count=4,
            client_override=fake_client,
        )
        assert pkg["execution_mode"] == "gemini_agentic"
        assert pkg["agent_telemetry"]["is_agentic"] is True
        assert len(pkg["questions"]) == 4
        for q in pkg["questions"]:
            assert "correct_answer" not in q
            assert "expected_numeric" not in q

        # Trusted grading on submit restores answer breakdown cleanly
        q_answers = {
            q.id: q.correct_answer
            for q in db.query(AssessmentQuestion).filter(AssessmentQuestion.assessment_id == pkg["id"]).all()
        }
        submitted = evaluate_assessment_submission(
            db,
            user,
            assessment_id=pkg["id"],
            answers=[{"question_id": q["id"], "answer": q_answers[q["id"]]} for q in pkg["questions"]],
        )
        assert submitted["assessment_id"] == pkg["id"]


def test_quiz_agentic_bank_inspection_non_repetition_and_hidden_keys(client):
    assert "get_authenticated_student_profile" not in AGENT_TOOL_ALLOWLISTS["daily_quiz_agent"]
    uid, _ = _create_verified_student(
        client,
        email="quiz_cse@example.com",
        department="CSE",
        target_role="Python Developer",
    )

    def _step2(step_idx, contents, config):
        seen = _extract_func_responses(contents)
        bank = seen["inspect_quiz_question_bank"]
        serialized = json.dumps(seen)
        assert "correct_answer" not in serialized
        assert "Confidential Assess Learner" not in serialized
        assert bank["effective_branch"] == "CSE"
        return _make_fake_response(
            function_calls=[
                {
                    "name": "evaluate_quiz_coverage",
                    "args": {"branch_code": "CSE", "subject": "Programming Fundamentals", "topic": "Control Flow", "difficulty": "medium", "question_count": 5},
                }
            ]
        )

    def _step3(step_idx, contents, config):
        return _make_fake_response(
            text=json.dumps(
                {
                    "selected_subject": "Programming Fundamentals",
                    "selected_topic": "Control Flow",
                    "recommended_difficulty": "medium",
                    "selection_rationale": "Targets CSE Programming Fundamentals without repeating prior quiz items.",
                    "supplemental_questions": [],
                    "evidence_used": ["get_skill_learning_context", "inspect_quiz_question_bank", "evaluate_quiz_coverage"],
                }
            )
        )

    fake_client = _ScriptedClient(
        [
            _make_fake_response(
                function_calls=[
                    {"name": "get_skill_learning_context", "args": {}},
                    {"name": "inspect_quiz_question_bank", "args": {"category": "branch", "branch_code": "CSE"}},
                ]
            ),
            _step2,
            _step3,
        ]
    )

    with SessionLocal() as db:
        user = db.get(User, uid)
        pkg = run_daily_quiz_agent(
            db,
            user,
            load_student_context(db, user),
            category="branch",
            difficulty="medium",
            question_count=5,
            client_override=fake_client,
        )
        assert pkg["execution_mode"] == "gemini_agentic"
        assert pkg["agent_telemetry"]["is_agentic"] is True
        assert len(pkg["questions"]) == 5
        q_texts = [q["question_text"].strip().lower() for q in pkg["questions"]]
        assert len(set(q_texts)) == len(q_texts)
        for q in pkg["questions"]:
            assert "correct_answer" not in q
            assert "explanation" not in q

        ans_map = {
            q.id: q.correct_answer
            for q in db.query(QuizQuestion).filter(QuizQuestion.quiz_id == pkg["id"]).all()
        }
        res = evaluate_quiz_submission(
            db,
            user,
            quiz_id=pkg["id"],
            answers=[{"question_id": q["id"], "answer": ans_map[q["id"]]} for q in pkg["questions"]],
        )
        assert res["score"] == 5 and res["percentage"] == 100.0

        # API failure fallback works cleanly
        err_client = _ScriptedClient([genai_errors.APIError(503, {"error": {"message": "down"}}) for _ in range(5)])
        fallback_quiz = run_daily_quiz_agent(
            db, user, load_student_context(db, user), question_count=4, client_override=err_client
        )
        assert fallback_quiz["execution_mode"] == "structured_fallback"
        assert len(fallback_quiz["questions"]) == 4
