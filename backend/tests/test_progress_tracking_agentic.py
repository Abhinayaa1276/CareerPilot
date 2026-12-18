"""Comprehensive independent tests for Step 11: Agentic Progress Tracking Agent."""
from __future__ import annotations

from datetime import date, timedelta
import json
from types import SimpleNamespace

from google.genai import errors as genai_errors

from app.agents.specialized.progress_tracking_agent import run_progress_tracking_agent
from app.agents.student_context import load_student_context
from app.agents.tools.registry import AGENT_TOOL_ALLOWLISTS
from app.core.database import SessionLocal
from app.models.module2 import LearningRoadmap, RoadmapPhase, RoadmapTask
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
        ns = SimpleNamespace(name=fc["name"], args=fc.get("args", {}), id=fc.get("id", f"pt_fc_{idx}"))
        fc_objs.append(ns)
        parts.append(SimpleNamespace(function_call=ns, text=None))
    if text:
        parts.append(SimpleNamespace(function_call=None, text=text))
    return SimpleNamespace(
        text=text,
        function_calls=fc_objs or None,
        candidates=[SimpleNamespace(content=SimpleNamespace(role="model", parts=parts))],
        usage_metadata=SimpleNamespace(prompt_token_count=20, candidates_token_count=15, total_token_count=35),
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


def _create_verified_student(client, *, email: str):
    reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Confidential Progress User", "email": email, "password": "Password123!"},
    )
    assert reg.status_code == 201
    with SessionLocal() as db:
        u = db.query(User).filter(User.email == email).first()
        u.email_verified = True
        db.commit()
        uid = u.id
    login = client.post("/api/auth/student/login", json={"email": email, "password": "Password123!", "remember_me": True})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    client.put(
        "/api/student/profile",
        headers=headers,
        json={"department": "CSE", "target_job_role": "Python Developer", "technical_skills": "Python: Proficient"},
    )
    return uid, headers


def test_progress_agentic_delayed_milestones_missing_data_and_privacy(client):
    assert "get_authenticated_student_profile" not in AGENT_TOOL_ALLOWLISTS["progress_tracking_agent"]
    uid, _ = _create_verified_student(client, email="prog_agentic@example.com")

    # Add an overdue milestone on the existing roadmap
    with SessionLocal() as db:
        rm = db.query(LearningRoadmap).filter(LearningRoadmap.user_id == uid).first()
        if rm and rm.phases:
            task = RoadmapTask(
                roadmap_id=rm.id,
                phase_id=rm.phases[0].id,
                user_id=uid,
                sequence=99,
                title="Overdue Decorators Task",
                learning_topic="Python",
                daily_task_description="Complete decorators drill",
                estimated_duration="45 mins",
                priority="high",
                completion_status="pending",
                completed=False,
                due_date=date.today() - timedelta(days=3),
            )
            db.add(task)
            db.commit()

    def _step2(step_idx, contents, config):
        seen = _extract_func_responses(contents)
        serialized = json.dumps(seen)
        assert "Confidential Progress User" not in serialized
        assert "prog_agentic@example.com" not in serialized
        assert "user_id" not in seen["get_progress_analytics_overview"]["summary"]
        assert len(seen["get_progress_analytics_overview"]["delayed_milestones"]) >= 1
        return _make_fake_response(
            text=json.dumps(
                {
                    "recommendation_summary": "1 roadmap task is 3 days overdue; assessments and quizzes have not been attempted yet.",
                    "recommendations": ["Complete the overdue Decorators Task.", "Take a baseline Daily Quiz."],
                    "strengths": ["Python"],
                    "improvement_areas": ["Overdue Decorators Task"],
                    "missing_data_notes": ["no_assessments_completed", "no_quizzes_completed"],
                    "evidence_used": ["get_progress_analytics_overview", "get_roadmap_progress"],
                }
            )
        )

    fake_client = _ScriptedClient(
        [
            _make_fake_response(
                function_calls=[
                    {"name": "get_progress_analytics_overview", "args": {}},
                    {"name": "get_roadmap_progress", "args": {}},
                ]
            ),
            _step2,
        ]
    )

    with SessionLocal() as db:
        user = db.get(User, uid)
        res = run_progress_tracking_agent(
            db, user, load_student_context(db, user), client_override=fake_client
        )
        assert res["execution_mode"] == "gemini_agentic"
        assert res["agent_telemetry"]["is_agentic"] is True
        assert res["summary"]["assessments_completed"] == 0
        assert "no_assessments_completed" in res["missing_data"]
        assert len(res["delayed_milestones"]) >= 1
        assert res["incomplete_activities"]["incomplete_roadmap_tasks"] >= 1

        # Fallback on API error preserves authoritative numbers
        err_client = _ScriptedClient([genai_errors.APIError(503, {"error": {"message": "busy"}}) for _ in range(5)])
        fb = run_progress_tracking_agent(db, user, load_student_context(db, user), client_override=err_client)
        assert fb["execution_mode"] == "structured_fallback"
        assert len(fb["delayed_milestones"]) >= 1
