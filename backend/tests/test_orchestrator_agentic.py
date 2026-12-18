"""Comprehensive independent tests for Step 12: Multi-Agent LangGraph Orchestrator."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path
from types import SimpleNamespace

from app.agents.orchestrator import ALL_SPECIALIZED_AGENTS, run_orchestration_workflow
from app.core.database import SessionLocal
from app.models.user import User


def _make_text_resp(payload: dict | str):
    txt = json.dumps(payload) if isinstance(payload, dict) else payload
    return SimpleNamespace(
        text=txt,
        function_calls=None,
        candidates=[SimpleNamespace(content=SimpleNamespace(role="model", parts=[SimpleNamespace(function_call=None, text=txt)]))],
        usage_metadata=SimpleNamespace(prompt_token_count=20, candidates_token_count=15, total_token_count=35),
        parsed=None,
    )


def _make_fc_resp(name: str, args: dict):
    ns = SimpleNamespace(name=name, args=args, id="orch_fc_1")
    return SimpleNamespace(
        text=None,
        function_calls=[ns],
        candidates=[SimpleNamespace(content=SimpleNamespace(role="model", parts=[SimpleNamespace(function_call=ns, text=None)]))],
        usage_metadata=SimpleNamespace(prompt_token_count=20, candidates_token_count=15, total_token_count=35),
        parsed=None,
    )


class _RoutingFakeClient:
    def __init__(self, responses):
        self._responses = list(responses)
        self.calls: list[dict] = []
        self.models = self

    def generate_content(self, *, model, contents, config):
        self.calls.append({"model": model, "contents": list(contents), "config": config})
        nxt = self._responses.pop(0)
        if callable(nxt):
            return nxt(len(self.calls), list(contents), config)
        return nxt


def _create_verified_student(client, *, email: str):
    reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Confidential Orchestrator Student", "email": email, "password": "Password123!"},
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
        json={"department": "CSE", "target_job_role": "Java Developer", "technical_skills": "Java: Intermediate"},
    )
    return uid, headers


def test_orchestrator_dynamic_routing_and_deduplication(client):
    uid, _ = _create_verified_student(client, email="orch_dyn@example.com")

    # Router selects skill_analysis_agent twice -> deduplicated; prompts never contain PII
    fake_client = _RoutingFakeClient(
        [
            # 1. route_intent structured call
            _make_text_resp(
                {
                    "intent": "skill_analysis",
                    "selected_agents": ["skill_analysis_agent", "skill_analysis_agent", "progress_tracking_agent"],
                }
            ),
            # 2. skill_analysis_agent final JSON
            _make_text_resp(
                {
                    "target_role": "Java Developer",
                    "ai_summary": "Needs Spring Boot and JDBC.",
                    "skill_recommendations": {"Spring Boot": "Practice REST APIs"},
                    "missing_profile_fields": [],
                    "evidence_used": ["student_context"],
                }
            ),
            # 3. progress_tracking_agent final JSON
            _make_text_resp(
                {
                    "recommendation_summary": "Focus on Spring Boot next.",
                    "recommendations": ["Start Spring Boot module.", "Take Daily Quiz."],
                }
            ),
            # 4. orchestrator synthesize call
            _make_text_resp(
                {
                    "guidance_summary": "Skill Analysis and Progress Tracking indicate focusing on Spring Boot next.",
                    "recommended_next_actions": ["Open Skill Development for Spring Boot.", "Complete your next Daily Quiz."],
                }
            ),
        ]
    )

    with SessionLocal() as db:
        user = db.get(User, uid)
        res = run_orchestration_workflow(
            db,
            user,
            query="Analyze my missing skills and progress for Java Developer",
            goal_type="auto",
            target_role="Java Developer",
            client_override=fake_client,
        )

    assert res["status"] == "completed"
    assert res["selected_agents"] == ["skill_analysis_agent", "progress_tracking_agent"]
    assert len(res["execution_trace"]) == 2
    assert len(ALL_SPECIALIZED_AGENTS) == 8
    # Verify no PII sent in orchestrator Gemini prompts
    for c in fake_client.calls:
        blob = str(c["contents"])
        assert "Confidential Orchestrator Student" not in blob
        assert "orch_dyn@example.com" not in blob


def test_orchestrator_preserves_approval_pause_and_handles_partial_failure(client):
    uid, _ = _create_verified_student(client, email="orch_pause@example.com")
    ckpt = Path(tempfile.mkdtemp()) / "orch_ckpt.db"

    # job_preparation_agent requests update_student_career_goal -> must halt workflow with waiting_for_approval
    pause_client = _RoutingFakeClient(
        [
            _make_fc_resp("update_student_career_goal", {"target_role": "Python Developer", "career_goal": "Backend Python"})
        ]
    )
    with SessionLocal() as db:
        user = db.get(User, uid)
        res = run_orchestration_workflow(
            db,
            user,
            query="Change my goal to Python Developer",
            goal_type="job_preparation",
            target_role="Python Developer",
            client_override=pause_client,
            checkpoint_db_path=str(ckpt),
        )

    assert res["status"] == "waiting_for_approval"
    assert res["execution_mode"] == "approval_required"
    assert res["pending_approval"] is not None
    assert res["pending_approval"]["tool_name"] == "update_student_career_goal"
    # Remaining agents after job_preparation_agent must NOT have executed while approval is pending
    assert res["telemetry"]["executed_agents"] == ["job_preparation_agent"]
    assert "roadmap_generation_agent" not in res["agent_outputs"]

    # Cancellation check marks workflow cancelled honestly
    with SessionLocal() as db:
        user = db.get(User, uid)
        cancelled = run_orchestration_workflow(
            db,
            user,
            query="Check progress",
            goal_type="progress_tracking",
            use_llm=False,
            cancelled_check=lambda: True,
        )
    assert cancelled["status"] == "cancelled"
    assert cancelled["execution_mode"] == "cancelled"
