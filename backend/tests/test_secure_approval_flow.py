"""Dedicated security, LangGraph checkpoint/resume, concurrency, and crash-recovery tests (Step 5A)."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import json
import sqlite3
from types import SimpleNamespace

from app.agents.specialized.job_prep_agent import (
    finalize_resumed_job_prep_plan as orig_finalize_job_prep,
    run_job_preparation_agent,
)
from app.agents.student_context import ensure_catalog_seeded, load_student_context
from app.core.database import SessionLocal
from app.core.security import create_access_token, hash_password
from app.models.agent_approval import AgentPendingApproval
from app.models.module2 import CareerGoal
from app.models.user import StudentProfile, User
from app.services import recommendation_service
from app.services.approval_service import confirm_agent_approval


def _make_fake_response(*, text: str | None = None, function_calls: list[dict] | None = None):
    parts = []
    fc_objs = []
    for idx, fc in enumerate(function_calls or []):
        ns = SimpleNamespace(name=fc["name"], args=fc.get("args", {}), id=fc.get("id", f"sec_fc_{idx}"))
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


class _ScriptedGemini:
    def __init__(self, steps):
        self._steps = list(steps)
        self.calls: list[dict] = []
        self.models = self

    def generate_content(self, *, model, contents, config):
        self.calls.append({"model": model, "contents": list(contents), "config": config})
        nxt = self._steps.pop(0)
        if callable(nxt):
            return nxt(len(self.calls), list(contents), config)
        return nxt


def _extract_func_responses(contents: list) -> dict[str, dict]:
    found: dict[str, dict] = {}
    for c in contents:
        for p in (getattr(c, "parts", None) or []):
            fr = getattr(p, "function_response", None)
            if fr is not None:
                found[getattr(fr, "name", "")] = dict(getattr(fr, "response", {}) or {})
    return found


def _create_student(client, email: str, target_role: str = "Java Developer") -> tuple[int, dict[str, str]]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Sec Tester", "email": email, "password": "Password123!"},
    )
    assert reg.status_code == 201
    with SessionLocal() as db:
        u = db.query(User).filter(User.email == email).first()
        u.email_verified = True
        db.commit()
        uid = u.id
    login = client.post(
        "/api/auth/student/login",
        json={"email": email, "password": "Password123!", "remember_me": True},
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    upd = client.put(
        "/api/student/profile",
        headers=headers,
        json={"department": "CSE", "target_job_role": target_role, "technical_skills": "Java: Intermediate"},
    )
    assert upd.status_code == 200
    return uid, headers


def _final_plan_json(role_title: str = "Data Analyst") -> str:
    return json.dumps(
        {
            "resolved_role_title": role_title,
            "student_readiness_note": f"Updated target career to {role_title} via verified resume.",
            "preparation_plan": [
                "Master SQL joins and aggregations.",
                "Build analytics dashboards in Power BI.",
                "Analyze datasets in Python pandas.",
                "Practice analytical case interviews.",
            ],
            "interview_checklist": [
                "SQL window functions.",
                "KPI metric design.",
                "Data cleaning walkthrough.",
                "Business storytelling.",
            ],
            "evidence_used": ["get_student_skills", "update_student_career_goal"],
        }
    )


def test_normal_approval_checkpoint_resume_without_restarting_conversation(client, monkeypatch, caplog):
    uid, headers = _create_student(client, "sec_resume@example.com", "Java Developer")

    # Conversation continues cleanly from Turn 1 -> interrupt -> Turn 3 (does NOT re-run get_student_skills!)
    def turn3_after_resume(turn, contents, config):
        # Turn 1 had get_student_skills, Turn 2 paused on update_student_career_goal.
        # On resume, contents MUST contain both completed tool turns without restarting!
        resps = _extract_func_responses(contents)
        assert "get_student_skills" in resps
        assert "update_student_career_goal" in resps
        assert resps["update_student_career_goal"]["ok"] is True
        return _make_fake_response(text=_final_plan_json("Data Analyst"))

    scripted = _ScriptedGemini(
        [
            _make_fake_response(function_calls=[{"name": "get_student_skills", "args": {}, "id": "c1"}]),
            _make_fake_response(
                function_calls=[
                    {"name": "update_student_career_goal", "args": {"target_role": "Data Analyst"}, "id": "c2"}
                ]
            ),
            turn3_after_resume,
        ]
    )
    monkeypatch.setattr("app.agents.specialized.job_prep_agent._can_invoke_gemini", lambda _o: True)
    monkeypatch.setattr("app.agents.gemini_engine.get_gemini_client", lambda: scripted)

    # 1. Public API rejects client-supplied bypass fields
    bad = client.post(
        "/api/jobs/prepare",
        headers=headers,
        json={"job_title": "Data Analyst", "approved_actions": ["update_student_career_goal"]},
    )
    assert bad.status_code == 422

    # 2. Initial /jobs/prepare pauses for confirmation and leaves DB unchanged
    prep = client.post("/api/jobs/prepare", headers=headers, json={"job_title": "Data Analyst"})
    assert prep.status_code == 200
    body = prep.json()
    assert body["execution_mode"] == "approval_required"
    assert body["agent_telemetry"]["goal_updated"] is False
    pending = body["pending_approval"]
    raw_token = pending["approval_token"]
    assert pending["current_arguments"]["target_role"] == "Java Developer"
    assert pending["proposed_arguments"]["target_role"] == "Data Analyst"

    with SessionLocal() as db:
        prof = db.query(StudentProfile).filter(StudentProfile.user_id == uid).first()
        assert prof.target_job_role == "Java Developer"
        row = db.query(AgentPendingApproval).filter(AgentPendingApproval.user_id == uid).first()
        assert row is not None
        assert row.token_hash != raw_token
        assert len(row.token_hash) == 64

    # 3. GET /pending never exposes raw approval_token or token_hash or checkpoint_state
    pend_list = client.get("/api/agents/approvals/pending", headers=headers)
    assert pend_list.status_code == 200
    items = pend_list.json()
    assert len(items) == 1
    serialized_list = json.dumps(items)
    assert raw_token not in serialized_list
    assert "token_hash" not in serialized_list
    assert "checkpoint" not in serialized_list

    # 4. Confirm token via dedicated endpoint -> resumes LangGraph checkpoint directly at Turn 3
    conf = client.post(
        "/api/agents/approvals/confirm",
        headers=headers,
        json={"approval_token": raw_token, "decision": "approve"},
    )
    assert conf.status_code == 200
    cdata = conf.json()
    assert cdata["approval_status"] == "completed"
    assert cdata["goal_updated"] is True
    assert cdata["result"]["execution_mode"] == "gemini_agentic"
    assert len(scripted.calls) == 3  # Turn 1, Turn 2 (pause), Turn 3 (resume) — NO Turn 1 restart
    assert raw_token not in caplog.text

    with SessionLocal() as db:
        prof = db.query(StudentProfile).filter(StudentProfile.user_id == uid).first()
        assert prof.target_job_role == "Data Analyst"
        goal = db.query(CareerGoal).filter(CareerGoal.user_id == uid, CareerGoal.status == "active").first()
        assert goal.target_role == "Data Analyst"


def test_rejection_and_logout_invalidation_without_mutation(client, monkeypatch):
    uid, headers = _create_student(client, "sec_reject@example.com", "Java Developer")
    scripted = _ScriptedGemini(
        [
            _make_fake_response(
                function_calls=[{"name": "update_student_career_goal", "args": {"target_role": "Data Analyst"}}]
            ),
            _make_fake_response(
                function_calls=[{"name": "update_student_career_goal", "args": {"target_role": "Data Analyst"}}]
            ),
        ]
    )
    monkeypatch.setattr("app.agents.specialized.job_prep_agent._can_invoke_gemini", lambda _o: True)
    monkeypatch.setattr("app.agents.gemini_engine.get_gemini_client", lambda: scripted)

    p1 = client.post("/api/jobs/prepare", headers=headers, json={"job_title": "Data Analyst"})
    tok1 = p1.json()["pending_approval"]["approval_token"]

    rej = client.post(
        "/api/agents/approvals/confirm",
        headers=headers,
        json={"approval_token": tok1, "decision": "reject"},
    )
    assert rej.status_code == 200
    assert rej.json()["approval_status"] == "rejected"
    assert rej.json()["goal_updated"] is False

    # Rejected token cannot be confirmed afterwards
    replay_after_reject = client.post(
        "/api/agents/approvals/confirm",
        headers=headers,
        json={"approval_token": tok1, "decision": "approve"},
    )
    assert replay_after_reject.status_code == 409

    # Issuing a second pending token and logging out cancels it
    p2 = client.post("/api/jobs/prepare", headers=headers, json={"job_title": "Data Analyst"})
    tok2 = p2.json()["pending_approval"]["approval_token"]
    assert client.post("/api/auth/logout", headers=headers).status_code == 200

    with SessionLocal() as db:
        prof = db.query(StudentProfile).filter(StudentProfile.user_id == uid).first()
        assert prof.target_job_role == "Java Developer"
        row2 = db.query(AgentPendingApproval).order_by(AgentPendingApproval.id.desc()).first()
        assert row2.status == "cancelled"
        assert tok2 != row2.token_hash


def test_expired_cross_student_admin_and_replay_blocks(client, monkeypatch):
    stu1_id, stu1_headers = _create_student(client, "sec_s1@example.com", "Java Developer")
    _, stu2_headers = _create_student(client, "sec_s2@example.com", "Python Developer")

    scripted = _ScriptedGemini(
        [
            _make_fake_response(
                function_calls=[{"name": "update_student_career_goal", "args": {"target_role": "Data Analyst"}}]
            ),
            _make_fake_response(text=_final_plan_json("Data Analyst")),
            _make_fake_response(
                function_calls=[{"name": "update_student_career_goal", "args": {"target_role": "Cloud Engineer"}}]
            ),
        ]
    )
    monkeypatch.setattr("app.agents.specialized.job_prep_agent._can_invoke_gemini", lambda _o: True)
    monkeypatch.setattr("app.agents.gemini_engine.get_gemini_client", lambda: scripted)

    p1 = client.post("/api/jobs/prepare", headers=stu1_headers, json={"job_title": "Data Analyst"})
    tok1 = p1.json()["pending_approval"]["approval_token"]

    # Cross-student confirm attempt -> 403
    assert (
        client.post(
            "/api/agents/approvals/confirm",
            headers=stu2_headers,
            json={"approval_token": tok1, "decision": "approve"},
        ).status_code
        == 403
    )

    # Admin user confirm attempt -> 403
    with SessionLocal() as db:
        adm = User(
            full_name="Sec Admin",
            email="sec_admin@example.com",
            password_hash=hash_password("AdminPass@123"),
            role="admin",
            admin_role="super_admin",
            is_active=True,
            email_verified=True,
        )
        db.add(adm)
        db.commit()
        db.refresh(adm)
        adm_headers = {"Authorization": f"Bearer {create_access_token(str(adm.id), role='admin')}"}
    assert (
        client.post(
            "/api/agents/approvals/confirm",
            headers=adm_headers,
            json={"approval_token": tok1, "decision": "approve"},
        ).status_code
        == 403
    )

    # Student 1 confirms -> 200, then replay of tok1 -> 409 Conflict
    assert (
        client.post(
            "/api/agents/approvals/confirm",
            headers=stu1_headers,
            json={"approval_token": tok1, "decision": "approve"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/agents/approvals/confirm",
            headers=stu1_headers,
            json={"approval_token": tok1, "decision": "approve"},
        ).status_code
        == 409
    )

    # Expired token -> 410 Gone without mutation
    p2 = client.post("/api/jobs/prepare", headers=stu1_headers, json={"job_title": "Cloud Engineer"})
    tok2 = p2.json()["pending_approval"]["approval_token"]
    with SessionLocal() as db:
        latest = db.query(AgentPendingApproval).order_by(AgentPendingApproval.id.desc()).first()
        latest.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()
    exp_resp = client.post(
        "/api/agents/approvals/confirm",
        headers=stu1_headers,
        json={"approval_token": tok2, "decision": "approve"},
    )
    assert exp_resp.status_code == 410
    with SessionLocal() as db:
        prof = db.query(StudentProfile).filter(StudentProfile.user_id == stu1_id).first()
        assert prof.target_job_role == "Data Analyst"


def test_concurrent_confirmations_and_duplicate_tool_execution_prevention(client, monkeypatch):
    uid, headers = _create_student(client, "sec_concur@example.com", "Java Developer")

    exec_count = [0]
    orig_setter = recommendation_service.set_student_target_role

    def counting_setter(*args, **kwargs):
        exec_count[0] += 1
        return orig_setter(*args, **kwargs)

    monkeypatch.setattr("app.agents.tools.profile_tools.set_student_target_role", counting_setter)

    # Note: after tool execution, resume Gemini attempts to call update_student_career_goal AGAIN with different role ->
    # engine blocks it because resume runs with approved_actions=set()!
    scripted = _ScriptedGemini(
        [
            _make_fake_response(
                function_calls=[{"name": "update_student_career_goal", "args": {"target_role": "Data Analyst"}}]
            ),
            _make_fake_response(
                function_calls=[{"name": "update_student_career_goal", "args": {"target_role": "QA Engineer"}}]
            ),
            _make_fake_response(text=_final_plan_json("Data Analyst")),
        ]
    )
    monkeypatch.setattr("app.agents.specialized.job_prep_agent._can_invoke_gemini", lambda _o: True)
    monkeypatch.setattr("app.agents.gemini_engine.get_gemini_client", lambda: scripted)

    prep = client.post("/api/jobs/prepare", headers=headers, json={"job_title": "Data Analyst"})
    token = prep.json()["pending_approval"]["approval_token"]

    def _submit():
        return client.post(
            "/api/agents/approvals/confirm",
            headers=headers,
            json={"approval_token": token, "decision": "approve"},
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_submit)
        f2 = pool.submit(_submit)
        codes = sorted([f1.result(), f2.result()])

    assert codes == [200, 409]
    assert exec_count[0] == 1  # Executed strictly once!
    with SessionLocal() as db:
        prof = db.query(StudentProfile).filter(StudentProfile.user_id == uid).first()
        # Model's post-confirmation attempt to switch to QA Engineer was blocked -> remains Data Analyst
        assert prof.target_job_role == "Data Analyst"


def test_argument_tamper_detection_and_changed_args_blocked(client, monkeypatch):
    uid, headers = _create_student(client, "sec_tamper@example.com", "Java Developer")
    scripted = _ScriptedGemini(
        [
            _make_fake_response(
                function_calls=[{"name": "update_student_career_goal", "args": {"target_role": "Data Analyst"}}]
            )
        ]
    )
    monkeypatch.setattr("app.agents.specialized.job_prep_agent._can_invoke_gemini", lambda _o: True)
    monkeypatch.setattr("app.agents.gemini_engine.get_gemini_client", lambda: scripted)

    prep = client.post("/api/jobs/prepare", headers=headers, json={"job_title": "Data Analyst"})
    token = prep.json()["pending_approval"]["approval_token"]

    # Tamper canonical_args_json in DB without updating args_hash -> must abort with 409 & zero mutation
    with SessionLocal() as db:
        row = db.query(AgentPendingApproval).order_by(AgentPendingApproval.id.desc()).first()
        row.canonical_args_json = '{"target_role":"Cloud Engineer"}'
        db.commit()

    resp = client.post(
        "/api/agents/approvals/confirm",
        headers=headers,
        json={"approval_token": token, "decision": "approve"},
    )
    assert resp.status_code == 409
    with SessionLocal() as db:
        prof = db.query(StudentProfile).filter(StudentProfile.user_id == uid).first()
        assert prof.target_job_role == "Java Developer"
        row = db.query(AgentPendingApproval).order_by(AgentPendingApproval.id.desc()).first()
        assert row.status == "failed"


def test_server_failure_crash_recovery_without_double_execution(client, monkeypatch):
    uid, headers = _create_student(client, "sec_crash@example.com", "Java Developer")

    exec_count = [0]
    orig_setter = recommendation_service.set_student_target_role

    def counting_setter(*args, **kwargs):
        exec_count[0] += 1
        return orig_setter(*args, **kwargs)

    monkeypatch.setattr("app.agents.tools.profile_tools.set_student_target_role", counting_setter)

    # Simulate crash in resume_reason_node right AFTER approval_gate_node committed business_applied_at
    crash_turn = [True]

    def resume_or_crash(turn, contents, config):
        if crash_turn[0]:
            raise RuntimeError("Simulated mid-resume server crash")
        return _make_fake_response(text=_final_plan_json("Data Analyst"))

    scripted = _ScriptedGemini(
        [
            _make_fake_response(
                function_calls=[{"name": "update_student_career_goal", "args": {"target_role": "Data Analyst"}}]
            ),
            resume_or_crash,
        ]
    )
    monkeypatch.setattr("app.agents.specialized.job_prep_agent._can_invoke_gemini", lambda _o: True)
    monkeypatch.setattr("app.agents.gemini_engine.get_gemini_client", lambda: scripted)

    prep = client.post("/api/jobs/prepare", headers=headers, json={"job_title": "Data Analyst"})
    token = prep.json()["pending_approval"]["approval_token"]

    # Note: GeminiEngine catches non-TimeoutError exceptions cleanly into deterministic_fallback;
    # simulate hard crash inside finalize_resumed_job_prep_plan so confirm raises after business commit!
    def boom(*args, **kwargs):
        if crash_turn[0]:
            raise RuntimeError("Simulated server crash before approval completion commit")
        return orig_finalize_job_prep(*args, **kwargs)

    monkeypatch.setattr("app.agents.specialized.job_prep_agent.finalize_resumed_job_prep_plan", boom)

    first_attempt = client.post(
        "/api/agents/approvals/confirm",
        headers=headers,
        json={"approval_token": token, "decision": "approve"},
    )
    assert first_attempt.status_code == 409
    assert exec_count[0] == 1  # Business mutation ran once and stamped business_applied_at

    # Active lease blocks concurrent retry before lease expiry -> 409 without touching handler
    while_leased = client.post(
        "/api/agents/approvals/confirm",
        headers=headers,
        json={"approval_token": token, "decision": "approve"},
    )
    assert while_leased.status_code == 409
    assert exec_count[0] == 1

    with SessionLocal() as db:
        row = db.query(AgentPendingApproval).order_by(AgentPendingApproval.id.desc()).first()
        assert row.status == "executing"
        assert row.business_applied_at is not None
        # Expire lease to trigger deterministic crash recovery
        row.lease_expires_at = datetime.now(timezone.utc) - timedelta(seconds=5)
        db.commit()

    crash_turn[0] = False
    recovery = client.post(
        "/api/agents/approvals/confirm",
        headers=headers,
        json={"approval_token": token, "decision": "approve"},
    )
    assert recovery.status_code == 200
    assert recovery.json()["approval_status"] == "completed"
    assert recovery.json()["goal_updated"] is True
    assert exec_count[0] == 1  # Recovery did NOT re-execute career-goal mutation!


def test_checkpoint_persistence_failure_handling(client, monkeypatch, tmp_path):
    uid, headers = _create_student(client, "sec_ckpt@example.com", "Java Developer")

    # 1. Checkpoint failure during initial /jobs/prepare -> safe fallback, zero pending approval issued
    def broken_checkpointer(*args, **kwargs):
        raise sqlite3.OperationalError("Simulated checkpoint disk failure")

    scripted = _ScriptedGemini(
        [
            _make_fake_response(
                function_calls=[{"name": "update_student_career_goal", "args": {"target_role": "Data Analyst"}}]
            )
        ]
    )
    with SessionLocal() as db:
        ensure_catalog_seeded(db)
        user = db.get(User, uid)
        monkeypatch.setattr("app.services.approval_service.open_sqlite_checkpointer", broken_checkpointer)
        res = run_job_preparation_agent(
            db,
            user,
            load_student_context(db, user),
            job_title="Data Analyst",
            client_override=scripted,
        )
        assert res["execution_mode"] == "structured_fallback"
        assert res["pending_approval"] is None
        assert "checkpoint_persistence_failed" in (res["agent_telemetry"]["fallback_reason"] or "")
        assert db.query(AgentPendingApproval).filter(AgentPendingApproval.user_id == uid).count() == 0

    # 2. Missing checkpoint during confirm -> transitions approval to failed without touching StudentProfile
    monkeypatch.undo()
    monkeypatch.setattr("app.agents.specialized.job_prep_agent._can_invoke_gemini", lambda _o: True)
    monkeypatch.setattr("app.agents.gemini_engine.get_gemini_client", lambda: scripted)
    prep = client.post("/api/jobs/prepare", headers=headers, json={"job_title": "Data Analyst"})
    token = prep.json()["pending_approval"]["approval_token"]

    empty_ckpt = str(tmp_path / "empty_checkpoints.db")
    with SessionLocal() as db:
        user = db.get(User, uid)
        try:
            confirm_agent_approval(
                db,
                user,
                approval_token=token,
                decision="approve",
                checkpoint_db_path=empty_ckpt,
            )
            raise AssertionError("Expected missing checkpoint to raise ApprovalConflictError")
        except Exception as exc:
            assert "checkpoint" in str(exc).lower()
        row = db.query(AgentPendingApproval).order_by(AgentPendingApproval.id.desc()).first()
        assert row.status == "failed"
        prof = db.query(StudentProfile).filter(StudentProfile.user_id == uid).first()
        assert prof.target_job_role == "Java Developer"
