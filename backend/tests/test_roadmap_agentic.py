"""Comprehensive independent tests for Step 8: Gemini-powered Agentic Roadmap Agent."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path
from types import SimpleNamespace

from google.genai import errors as genai_errors

from app.agents.specialized.roadmap_agent import run_roadmap_generation_agent
from app.agents.student_context import load_student_context
from app.agents.tools.registry import AGENT_TOOL_ALLOWLISTS
from app.core.database import SessionLocal
from app.models.module2 import LearningRoadmap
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
        ns = SimpleNamespace(name=fc["name"], args=fc.get("args", {}), id=fc.get("id", f"rm_fc_{idx}"))
        fc_objs.append(ns)
        parts.append(SimpleNamespace(function_call=ns, text=None))
    if text:
        parts.append(SimpleNamespace(function_call=None, text=text))
    return SimpleNamespace(
        text=text,
        function_calls=fc_objs or None,
        candidates=[SimpleNamespace(content=SimpleNamespace(role="model", parts=parts))],
        usage_metadata=SimpleNamespace(prompt_token_count=30, candidates_token_count=20, total_token_count=50),
        parsed=None,
    )


class _ScriptedRoadmapClient:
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
            res = nxt(len(self.calls), list(contents), config)
            if isinstance(res, Exception):
                raise res
            return res
        return nxt


def _create_verified_student(client, *, email: str, department: str = "CSE", target_role: str = "Java Developer"):
    reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Roadmap Privacy User", "email": email, "password": "Password123!"},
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
        json={"department": department, "target_job_role": target_role, "technical_skills": "Java: Intermediate"},
    )
    assert upd.status_code == 200
    return uid, headers


def _sample_roadmap_json(target: str = "Java Developer", phases_count: int = 6):
    phases = [
        {
            "phase_name": f"Phase {i}: {target} Stage {i}",
            "learning_topics": [f"{target} Topic {i}A", f"{target} Topic {i}B"],
            "milestones": [f"Complete {target} Stage {i} drills"],
            "prerequisites": [f"Phase {i-1}: {target} Stage {i-1}"] if i > 1 else [],
            "daily_task": f"Practice {target} exercises for stage {i} (45 mins/day).",
            "estimated_duration": "1 week",
            "priority": "high" if i <= 3 else "medium",
            "completion_criteria": f"Pass Stage {i} verification checks.",
        }
        for i in range(1, phases_count + 1)
    ]
    return json.dumps(
        {
            "title": f"{target} Personalized Agentic Roadmap",
            "career_goal": target,
            "target_role": target,
            "current_proficiency": 2,
            "required_proficiency": 4,
            "priority_skills": ["Spring Boot", "JDBC", "SQL"],
            "phases": phases,
            "estimated_duration": "8 weeks (~8 hrs/week)",
            "weekly_schedule": [f"Week {i}: Stage {i}" for i in range(1, phases_count + 1)],
            "recommended_resource_titles": [],
            "completion_criteria": ["Complete all milestones and pass practical verification."],
            "expected_outcomes": [f"Achieve target readiness for {target}."],
            "missing_info": [],
            "evidence_used": ["get_skill_learning_context", "identify_skill_gaps", "evaluate_roadmap_coverage"],
        }
    )


def test_roadmap_agentic_multi_step_coverage_and_privacy(client):
    assert "get_authenticated_student_profile" not in AGENT_TOOL_ALLOWLISTS["roadmap_generation_agent"]
    uid, _ = _create_verified_student(client, email="rm_agentic@example.com")

    def _step2(step_idx, contents, config):
        seen = _extract_func_responses(contents)
        assert "get_skill_learning_context" in seen
        assert "Roadmap Privacy User" not in json.dumps(seen)
        assert "rm_agentic@example.com" not in json.dumps(seen)
        return _make_fake_response(
            function_calls=[
                {
                    "name": "evaluate_roadmap_coverage",
                    "args": {
                        "roadmap_type": "job_preparation",
                        "target": "Java Developer",
                        "planned_phases": ["Phase 1: Core"],
                        "planned_topics": ["Java"],
                        "duration_weeks": 8,
                    },
                }
            ]
        )

    def _step3(step_idx, contents, config):
        seen = _extract_func_responses(contents)
        cov = seen["evaluate_roadmap_coverage"]
        assert cov["revision_needed"] is True
        return _make_fake_response(text=_sample_roadmap_json("Java Developer", 6))

    fake_client = _ScriptedRoadmapClient(
        [
            _make_fake_response(
                function_calls=[
                    {"name": "get_skill_learning_context", "args": {}},
                    {"name": "identify_skill_gaps", "args": {"target_role": "Java Developer"}},
                    {"name": "get_existing_roadmap", "args": {}},
                ]
            ),
            _step2,
            _step3,
        ]
    )

    with SessionLocal() as db:
        user = db.get(User, uid)
        # First verify draft mode (persist=False) writes ZERO database rows
        before_cnt = db.query(LearningRoadmap).filter(LearningRoadmap.user_id == uid).count()
        draft = run_roadmap_generation_agent(
            db,
            user,
            load_student_context(db, user),
            roadmap_type="job_preparation",
            target="Java Developer",
            persist=False,
            client_override=fake_client,
        )
        assert draft["execution_mode"] == "gemini_agentic"
        assert draft["draft_only"] is True
        assert draft["id"] == 0
        assert len(draft["phases"]) == 6
        assert db.query(LearningRoadmap).filter(LearningRoadmap.user_id == uid).count() == before_cnt

        for call in fake_client.calls:
            blob = str(call["contents"])
            assert "Roadmap Privacy User" not in blob
            assert "rm_agentic@example.com" not in blob


def test_roadmap_duplicate_prevention_and_approval_resume(client):
    uid, headers = _create_verified_student(client, email="rm_approval@example.com")

    # Test API non-duplicate reuse + force_new behavior
    with SessionLocal() as db:
        user = db.get(User, uid)
        ctx = load_student_context(db, user)
        # Profile sync creates 1 Java Developer roadmap; verify second call without force_new reuses it instead of duplicating
        initial_cnt = db.query(LearningRoadmap).filter(LearningRoadmap.user_id == uid).count()
        res1 = run_roadmap_generation_agent(db, user, ctx, roadmap_type="job_preparation", target="Java Developer", use_llm=False)
        res2 = run_roadmap_generation_agent(db, user, ctx, roadmap_type="job_preparation", target="Java Developer", use_llm=False)
        assert res1["id"] == res2["id"]
        assert db.query(LearningRoadmap).filter(LearningRoadmap.user_id == uid).count() == initial_cnt

    # Test secure LangGraph checkpointed approval flow for roadmap creation
    ckpt = Path(tempfile.mkdtemp()) / "rm_ckpt.db"
    pause_client = _ScriptedRoadmapClient(
        [
            _make_fake_response(
                function_calls=[
                    {
                        "name": "generate_learning_roadmap",
                        "args": {"roadmap_type": "skill_development", "target": "SQL", "duration_weeks": 6, "force_new": True},
                    }
                ]
            )
        ]
    )
    with SessionLocal() as db:
        user = db.get(User, uid)
        paused = run_roadmap_generation_agent(
            db,
            user,
            load_student_context(db, user),
            roadmap_type="skill_development",
            target="SQL",
            duration_weeks=6,
            require_approval=True,
            client_override=pause_client,
            checkpoint_db_path=str(ckpt),
        )
    assert paused["execution_mode"] == "approval_required"
    assert paused["draft_only"] is True
    token = paused["pending_approval"]["approval_token"]

    # Confirm via API -> resumes checkpoint and creates SQL roadmap
    from app.services.approval_service import confirm_agent_approval

    resume_client = _ScriptedRoadmapClient([_make_fake_response(text=_sample_roadmap_json("SQL", 5))])
    with SessionLocal() as db:
        user = db.get(User, uid)
        confirmed = confirm_agent_approval(
            db,
            user,
            approval_token=token,
            decision="approve",
            client_override=resume_client,
            checkpoint_db_path=str(ckpt),
        )
    assert confirmed["approval_status"] == "completed"
    assert confirmed["result"]["target_job_or_skill"] == "SQL"


def test_roadmap_api_failure_limits_cancellation_fallback(client):
    uid, _ = _create_verified_student(client, email="rm_fail@example.com")
    with SessionLocal() as db:
        user = db.get(User, uid)
        ctx = load_student_context(db, user)
        err_client = _ScriptedRoadmapClient([genai_errors.APIError(503, {"error": {"message": "down"}}) for _ in range(5)])
        r1 = run_roadmap_generation_agent(db, user, ctx, roadmap_type="job_preparation", target="Java Developer", persist=False, client_override=err_client)
        assert r1["execution_mode"] == "structured_fallback"
        assert r1["agent_telemetry"]["is_agentic"] is False
        assert len(r1["phases"]) == 8

        r2 = run_roadmap_generation_agent(
            db, user, ctx, roadmap_type="skill_development", target="Python", persist=False, cancelled_check=lambda: True,
            client_override=_ScriptedRoadmapClient([_make_fake_response(text=_sample_roadmap_json("Python", 5))]),
        )
        assert r2["execution_mode"] == "structured_fallback"
        assert "cancelled" in (r2["agent_telemetry"]["fallback_reason"] or "").lower()
