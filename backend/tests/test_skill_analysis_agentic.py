"""Independent tests for Step 4: Gemini-powered Agentic Skill Analysis Agent."""
from __future__ import annotations

from datetime import date, datetime, timezone
import json
from types import SimpleNamespace

from google.genai import errors as genai_errors

from app.agents.specialized.skill_analysis_agent import run_skill_analysis_agent
from app.agents.student_context import ensure_catalog_seeded, load_student_context
from app.agents.tools.registry import AGENT_TOOL_ALLOWLISTS, get_tools_for_agent
from app.core.database import SessionLocal
from app.models.assessment import Assessment, AssessmentAttempt
from app.models.module2 import AgentExecutionLog, AssessmentResult, Quiz, QuizAttempt
from app.models.skill_gap import SkillGap
from app.models.user import User


def _extract_function_responses(contents: list) -> dict[str, dict]:
    """Extract {tool_name: response_dict} pairs passed back to Gemini inside contents."""
    found: dict[str, dict] = {}
    for item in contents:
        for part in (getattr(item, "parts", None) or []):
            fr = getattr(part, "function_response", None)
            if fr is not None:
                found[getattr(fr, "name", "")] = dict(getattr(fr, "response", {}) or {})
    return found


def _make_fake_response(
    *,
    text: str | None = None,
    function_calls: list[dict] | None = None,
    prompt_tokens: int = 25,
    candidates_tokens: int = 12,
):
    parts = []
    fc_objs = []
    if function_calls:
        for idx, fc in enumerate(function_calls):
            fc_ns = SimpleNamespace(
                name=fc["name"],
                args=fc.get("args", {}),
                id=fc.get("id", f"sa_fc_{idx}"),
            )
            fc_objs.append(fc_ns)
            parts.append(SimpleNamespace(function_call=fc_ns, text=None))
    if text:
        parts.append(SimpleNamespace(function_call=None, text=text))

    content = SimpleNamespace(role="model", parts=parts)
    candidate = SimpleNamespace(content=content)
    usage = SimpleNamespace(
        prompt_token_count=prompt_tokens,
        candidates_token_count=candidates_tokens,
        total_token_count=prompt_tokens + candidates_tokens,
    )
    return SimpleNamespace(
        text=text,
        function_calls=fc_objs or None,
        candidates=[candidate],
        usage_metadata=usage,
        parsed=None,
    )


class _ScriptedSkillGeminiClient:
    """Fake google.genai.Client capturing tool declarations, prompts, and multi-turn responses."""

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


def _create_verified_student(
    client,
    *,
    email: str,
    full_name: str = "Aarav Sharma",
    profile_payload: dict | None = None,
) -> tuple[int, dict[str, str]]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": full_name, "email": email, "password": "Password123!"},
    )
    assert reg.status_code == 201
    with SessionLocal() as db:
        u = db.query(User).filter(User.email == email).first()
        assert u is not None
        u.email_verified = True
        db.commit()
        user_id = u.id

    login = client.post(
        "/api/auth/student/login",
        json={"email": email, "password": "Password123!", "remember_me": True},
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    if profile_payload:
        upd = client.put("/api/student/profile", headers=headers, json=profile_payload)
        assert upd.status_code == 200
    return user_id, headers


def test_skill_analysis_multi_step_gemini_tool_calling_and_result_inspection(client):
    user_id, _ = _create_verified_student(
        client,
        email="agentic_java@example.com",
        profile_payload={
            "department": "CSE",
            "target_job_role": "Java Developer",
            "technical_skills": "Java: Intermediate, SQL: Beginner, HTML: Intermediate, CSS: Intermediate",
        },
    )

    with SessionLocal() as db:
        ensure_catalog_seeded(db)
        user = db.get(User, user_id)
        # Seed a real assessment attempt so Gemini's assessment tool inspection retrieves DB evidence
        assess = Assessment(
            title="Core Java Assessment",
            assessment_mode="practical",
            topic="Java",
            target_role="Java Developer",
            difficulty="intermediate",
            total_marks=5.0,
        )
        db.add(assess)
        db.flush()
        attempt = AssessmentAttempt(
            assessment_id=assess.id,
            user_id=user.id,
            score=4,
            total_questions=5,
            status="submitted",
        )
        db.add(attempt)
        db.flush()
        db.add(
            AssessmentResult(
                user_id=user.id,
                assessment_id=assess.id,
                attempt_id=attempt.id,
                topic="Java",
                score=4,
                total_questions=5,
                percentage=80.0,
                time_taken_seconds=180,
                weak_topics_json='["Spring Boot"]',
                feedback_summary="Strong OOP basics; focus on Spring Boot.",
            )
        )
        db.commit()

        student_ctx = load_student_context(db, user)

        def step1(turn, contents, config):
            # Confirm initial prompt does NOT pre-feed deterministic gap lists or student skills
            initial_text = " ".join(
                getattr(p, "text", "") or ""
                for p in (getattr(contents[0], "parts", None) or [])
            )
            assert "missing_skills" not in initial_text.lower()
            assert "Spring Boot" not in initial_text
            assert "readiness_percent" not in initial_text.lower()

            # Confirm Gemini only receives the scoped read-only tool allowlist
            declared_names = {
                fd.name for fd in (config.tools[0].function_declarations if config.tools else [])
            }
            assert declared_names == set(AGENT_TOOL_ALLOWLISTS["skill_analysis_agent"])

            return _make_fake_response(
                function_calls=[
                    {"name": "get_authenticated_student_profile", "args": {}, "id": "t1_prof"},
                    {"name": "get_student_skills", "args": {}, "id": "t1_skills"},
                ]
            )

        def step2(turn, contents, config):
            responses = _extract_function_responses(contents)
            assert responses["get_authenticated_student_profile"]["ok"] is True
            assert responses["get_student_skills"]["ok"] is True
            prof_res = responses["get_authenticated_student_profile"]["result"]
            skills_res = responses["get_student_skills"]["result"]
            skill_names = {s["name"] for s in skills_res["recorded_skills"]}
            assert {"Java", "SQL"} <= skill_names

            # Next decision based on observed profile target_job_role
            target_from_prof = prof_res["target_job_role"]
            return _make_fake_response(
                function_calls=[
                    {"name": "get_career_required_skills", "args": {"role_title": target_from_prof}, "id": "t2_req"},
                    {"name": "identify_skill_gaps", "args": {"target_role": target_from_prof}, "id": "t2_gaps"},
                ]
            )

        def step3(turn, contents, config):
            responses = _extract_function_responses(contents)
            gaps_data = responses["identify_skill_gaps"]["result"]
            assert gaps_data["found"] is True
            assert "Spring Boot" in gaps_data["missing_skills"]
            # Inspect assessment performance as secondary evidence
            return _make_fake_response(
                function_calls=[
                    {"name": "get_assessment_performance_summary", "args": {}, "id": "t3_assess"}
                ]
            )

        def step4(turn, contents, config):
            responses = _extract_function_responses(contents)
            assess_data = responses["get_assessment_performance_summary"]["result"]
            assert assess_data["assessments_completed"] == 1
            assert assess_data["avg_assessment_score"] == 80.0

            payload = {
                "target_role": "Java Developer",
                "ai_summary": (
                    "Based on your recorded Java (Intermediate) and SQL (Beginner) skills plus your 80.0% "
                    "Core Java assessment score, prioritize Spring Boot, JDBC, and DSA next."
                ),
                "skill_recommendations": {
                    "Spring Boot": "Build a REST CRUD microservice after reviewing Core Java annotations.",
                    "JDBC": "Practice PreparedStatement transactions against SQLite/PostgreSQL.",
                },
                "missing_profile_fields": [],
                "evidence_used": [
                    "get_authenticated_student_profile",
                    "get_student_skills",
                    "identify_skill_gaps",
                    "get_assessment_performance_summary",
                ],
            }
            return _make_fake_response(text=json.dumps(payload))

        fake_client = _ScriptedSkillGeminiClient([step1, step2, step3, step4])
        res = run_skill_analysis_agent(
            db,
            user,
            student_ctx,
            target_role="Java Developer",
            client_override=fake_client,
        )

    assert res["execution_mode"] == "gemini_agentic"
    assert res["target_role"] == "Java Developer"
    assert "Spring Boot" in res["missing_skills"]
    assert "JDBC" in res["missing_skills"]
    assert "80.0%" in res["ai_summary"]
    spring_item = next(item for item in res["gap_report"] if item["skill_name"] == "Spring Boot")
    assert "REST CRUD microservice" in spring_item["recommendation"]

    telem = res["agent_telemetry"]
    assert telem["is_agentic"] is True
    assert telem["iterations"] == 4
    assert telem["tool_calls_count"] == 5
    assert telem["tools_called"] == [
        "get_authenticated_student_profile",
        "get_student_skills",
        "get_career_required_skills",
        "identify_skill_gaps",
        "get_assessment_performance_summary",
    ]
    assert all(entry["status"] == "completed" for entry in telem["tool_trace"])


def test_skill_analysis_dynamic_tool_selection_varies_by_student_context(client):
    ece_id, _ = _create_verified_student(
        client,
        email="agentic_ece@example.com",
        profile_payload={"department": "ECE", "technical_skills": "C: Intermediate"},
    )
    py_id, _ = _create_verified_student(
        client,
        email="agentic_py@example.com",
        profile_payload={"department": "CSE", "target_job_role": "Python Developer", "technical_skills": "Python: Advanced"},
    )

    with SessionLocal() as db:
        ensure_catalog_seeded(db)
        ece_user = db.get(User, ece_id)
        py_user = db.get(User, py_id)

        # Student A (no explicit target_role, ECE): Gemini checks academic details & branch catalog dynamically
        ece_client = _ScriptedSkillGeminiClient(
            [
                _make_fake_response(function_calls=[{"name": "get_student_academic_details", "args": {}}]),
                lambda t, c, cfg: _make_fake_response(
                    function_calls=[
                        {
                            "name": "get_career_requirements",
                            "args": {
                                "branch_code": _extract_function_responses(c)["get_student_academic_details"]["result"]["normalized_branch"]
                            },
                        }
                    ]
                ),
                lambda t, c, cfg: _make_fake_response(
                    text=json.dumps(
                        {
                            "target_role": _extract_function_responses(c)["get_career_requirements"]["result"]["roles"][0]["title"],
                            "ai_summary": "Analyzed ECE branch-aligned roles with your C skill.",
                            "evidence_used": ["get_student_academic_details", "get_career_requirements"],
                        }
                    )
                ),
            ]
        )
        res_ece = run_skill_analysis_agent(
            db,
            ece_user,
            load_student_context(db, ece_user),
            persist_gaps=False,
            client_override=ece_client,
        )

        # Student B (explicit Python Developer): Gemini inspects quiz performance & compares skills
        q = Quiz(
            user_id=py_user.id,
            title="Python Quiz",
            topic="Python",
            difficulty="medium",
            quiz_type="topic",
            scheduled_date=date.today(),
        )
        db.add(q)
        db.flush()
        db.add(QuizAttempt(quiz_id=q.id, user_id=py_user.id, score=7, total_questions=8, percentage=87.5, answers_json="{}", feedback_json="{}", completed_at=datetime.now(timezone.utc)))
        db.commit()

        py_client = _ScriptedSkillGeminiClient(
            [
                _make_fake_response(
                    function_calls=[
                        {"name": "compare_student_skills", "args": {"target_role": "Python Developer"}},
                        {"name": "get_quiz_performance", "args": {}},
                    ]
                ),
                lambda t, c, cfg: _make_fake_response(
                    text=json.dumps(
                        {
                            "target_role": "Python Developer",
                            "ai_summary": (
                                f"Python quiz accuracy is "
                                f"{_extract_function_responses(c)['get_quiz_performance']['result']['avg_quiz_score']}%."
                            ),
                            "evidence_used": ["compare_student_skills", "get_quiz_performance"],
                        }
                    )
                ),
            ]
        )
        res_py = run_skill_analysis_agent(
            db,
            py_user,
            load_student_context(db, py_user),
            target_role="Python Developer",
            persist_gaps=False,
            client_override=py_client,
        )

    assert res_ece["agent_telemetry"]["tools_called"] != res_py["agent_telemetry"]["tools_called"]
    assert res_ece["agent_telemetry"]["tools_called"] == ["get_student_academic_details", "get_career_requirements"]
    assert res_py["agent_telemetry"]["tools_called"] == ["compare_student_skills", "get_quiz_performance"]
    assert "87.5%" in res_py["ai_summary"]


def test_skill_analysis_accuracy_and_read_only_persistence_option(client):
    uid, _ = _create_verified_student(
        client,
        email="accuracy_check@example.com",
        profile_payload={
            "department": "CSE",
            "target_job_role": "Python Developer",
            "technical_skills": "Python: Proficient, SQL: Intermediate",
        },
    )

    with SessionLocal() as db:
        ensure_catalog_seeded(db)
        user = db.get(User, uid)
        ctx = load_student_context(db, user)
        # Clear any SkillGap rows auto-synced by PUT /api/student/profile so read-only check starts at 0
        db.query(SkillGap).filter(SkillGap.user_id == uid).delete()
        db.commit()

        det_res = run_skill_analysis_agent(
            db,
            user,
            ctx,
            target_role="Python Developer",
            use_llm=False,
            persist_gaps=False,
        )
        assert db.query(SkillGap).filter(SkillGap.user_id == uid).count() == 0

        gem_client = _ScriptedSkillGeminiClient(
            [
                _make_fake_response(function_calls=[{"name": "identify_skill_gaps", "args": {"target_role": "Python Developer"}}]),
                _make_fake_response(
                    text=json.dumps(
                        {
                            "target_role": "Python Developer",
                            "ai_summary": "Verified Python and SQL against catalog requirements.",
                        }
                    )
                ),
            ]
        )
        ag_res = run_skill_analysis_agent(
            db,
            user,
            ctx,
            target_role="Python Developer",
            persist_gaps=False,
            client_override=gem_client,
        )
        assert db.query(SkillGap).filter(SkillGap.user_id == uid).count() == 0

    assert ag_res["readiness_percent"] == det_res["readiness_percent"]
    assert ag_res["missing_skills"] == det_res["missing_skills"]
    assert ag_res["skills_needing_improvement"] == det_res["skills_needing_improvement"]
    assert ag_res["strong_skills"] == det_res["strong_skills"]
    assert ag_res["execution_mode"] == "gemini_agentic"
    assert det_res["execution_mode"] == "structured_fallback"


def test_skill_analysis_handles_missing_student_information(client):
    uid, _ = _create_verified_student(client, email="incomplete_student@example.com")

    with SessionLocal() as db:
        ensure_catalog_seeded(db)
        user = db.get(User, uid)
        ctx = load_student_context(db, user)

        def step1(turn, contents, config):
            return _make_fake_response(
                function_calls=[
                    {"name": "get_authenticated_student_profile", "args": {}},
                    {"name": "get_student_skills", "args": {}},
                ]
            )

        def step2(turn, contents, config):
            responses = _extract_function_responses(contents)
            assert responses["get_student_skills"]["result"]["recorded_skills"] == []
            assert not responses["get_authenticated_student_profile"]["result"].get("target_job_role")
            return _make_fake_response(
                text=json.dumps(
                    {
                        "target_role": "",
                        "ai_summary": (
                            "Your profile is currently missing recorded technical skills, academic department, "
                            "and a target job role. Complete your profile to unlock an accurate gap report."
                        ),
                        "missing_profile_fields": ["technical_skills", "target_job_role", "department"],
                        "evidence_used": ["get_authenticated_student_profile", "get_student_skills"],
                    }
                )
            )

        res = run_skill_analysis_agent(
            db,
            user,
            ctx,
            persist_gaps=False,
            client_override=_ScriptedSkillGeminiClient([step1, step2]),
        )

    assert res["execution_mode"] == "gemini_agentic"
    assert res["readiness_percent"] == 0.0
    assert "missing recorded technical skills" in res["ai_summary"].lower()
    assert set(res["agent_telemetry"]["missing_profile_fields"]) >= {
        "technical_skills",
        "target_job_role",
        "department",
    }


def test_skill_analysis_handles_invalid_tool_args_and_recovers(client):
    uid, _ = _create_verified_student(
        client,
        email="invalid_args_student@example.com",
        profile_payload={"target_job_role": "Java Developer", "technical_skills": "Java: Beginner"},
    )

    with SessionLocal() as db:
        ensure_catalog_seeded(db)
        user = db.get(User, uid)
        ctx = load_student_context(db, user)

        def step2_after_validation_error(turn, contents, config):
            responses = _extract_function_responses(contents)
            err_resp = responses["get_career_required_skills"]
            assert err_resp["ok"] is False
            assert "invalid arguments" in err_resp["error"].lower()
            return _make_fake_response(
                function_calls=[
                    {"name": "get_career_required_skills", "args": {"role_title": "Java Developer"}, "id": "fixed_call"}
                ]
            )

        fake_client = _ScriptedSkillGeminiClient(
            [
                # Invalid negative job_role_id violates Field(ge=1)
                _make_fake_response(
                    function_calls=[{"name": "get_career_required_skills", "args": {"job_role_id": -5}, "id": "bad_call"}]
                ),
                step2_after_validation_error,
                _make_fake_response(
                    text=json.dumps(
                        {
                            "target_role": "Java Developer",
                            "ai_summary": "Recovered after invalid role ID and retrieved Java Developer requirements.",
                        }
                    )
                ),
            ]
        )

        res = run_skill_analysis_agent(
            db,
            user,
            ctx,
            target_role="Java Developer",
            persist_gaps=False,
            client_override=fake_client,
        )

    assert res["execution_mode"] == "gemini_agentic"
    statuses = [t["status"] for t in res["agent_telemetry"]["tool_trace"]]
    assert statuses == ["validation_error", "completed"]


def test_skill_analysis_blocks_unauthorized_and_cross_student_tool_access(client):
    student_a_id, _ = _create_verified_student(
        client,
        email="student_a_iso@example.com",
        profile_payload={"target_job_role": "Java Developer", "technical_skills": "Java: Advanced"},
    )
    student_b_id, _ = _create_verified_student(
        client,
        email="student_b_iso@example.com",
        profile_payload={"target_job_role": "Data Scientist", "technical_skills": "R: Expert, TensorFlow: Expert"},
    )

    with SessionLocal() as db:
        ensure_catalog_seeded(db)
        user_a = db.get(User, student_a_id)
        tools = get_tools_for_agent("skill_analysis_agent", db=db, role=user_a.role)
        tool_names = {t.name for t in tools}
        assert "update_student_career_goal" not in tool_names
        assert "generate_learning_roadmap" not in tool_names
        assert all(t.permission_level == "read_only" for t in tools)

        rogue_client = _ScriptedSkillGeminiClient(
            [
                _make_fake_response(
                    function_calls=[
                        {"name": "update_student_career_goal", "args": {"target_role": "CEO"}},
                        {"name": "get_student_skills", "args": {"student_id": student_b_id}},
                    ]
                ),
                lambda t, c, cfg: _make_fake_response(
                    text=json.dumps(
                        {
                            "target_role": "Java Developer",
                            "ai_summary": "Cross-student and write tool attempts were blocked.",
                        }
                    )
                ),
            ]
        )

        res = run_skill_analysis_agent(
            db,
            user_a,
            load_student_context(db, user_a),
            target_role="Java Developer",
            persist_gaps=False,
            client_override=rogue_client,
        )

    trace = res["agent_telemetry"]["tool_trace"]
    # Unlisted mutation tool blocked by allowlist
    assert trace[0]["tool_name"] == "update_student_career_goal"
    assert trace[0]["status"] == "permission_denied"
    # Cross-student tool call blocked by assert_same_student ownership enforcement
    assert trace[1]["tool_name"] == "get_student_skills"
    assert trace[1]["status"] in {"permission_denied", "execution_error"}
    assert "cross-student data access is prohibited" in (trace[1]["error_message"] or "").lower()
    # Ensure Student B's skills never entered Gemini's context
    second_call_resps = _extract_function_responses(rogue_client.calls[1]["contents"])
    assert second_call_resps["get_student_skills"]["ok"] is False
    assert "TensorFlow" not in json.dumps(second_call_resps)


def test_skill_analysis_api_failure_falls_back_cleanly(client):
    uid, _ = _create_verified_student(
        client,
        email="fallback_api_err@example.com",
        profile_payload={
            "department": "CSE",
            "target_job_role": "Java Developer",
            "technical_skills": "Java: Intermediate, SQL: Beginner",
        },
    )

    with SessionLocal() as db:
        ensure_catalog_seeded(db)
        user = db.get(User, uid)
        ctx = load_student_context(db, user)

        failing_client = _ScriptedSkillGeminiClient(
            [
                genai_errors.ServerError(503, {"error": {"message": "Gemini overloaded"}}, None),
                genai_errors.ServerError(503, {"error": {"message": "Gemini overloaded"}}, None),
                genai_errors.ServerError(503, {"error": {"message": "Gemini overloaded"}}, None),
            ]
        )
        res = run_skill_analysis_agent(
            db,
            user,
            ctx,
            target_role="Java Developer",
            persist_gaps=False,
            client_override=failing_client,
        )

    assert res["execution_mode"] == "structured_fallback"
    assert res["target_role"] == "Java Developer"
    assert "Spring Boot" in res["missing_skills"]
    assert res["agent_telemetry"]["is_agentic"] is False
    assert "503" in (res["agent_telemetry"]["fallback_reason"] or "")


def test_skill_analysis_respects_execution_limits_and_cancellation(client):
    uid, _ = _create_verified_student(
        client,
        email="limits_cancel@example.com",
        profile_payload={"target_job_role": "Java Developer", "technical_skills": "Java: Intermediate"},
    )

    with SessionLocal() as db:
        ensure_catalog_seeded(db)
        user = db.get(User, uid)
        ctx = load_student_context(db, user)

        # 1. Iteration limit exceeded -> bounded stop + deterministic fallback
        loop_client = _ScriptedSkillGeminiClient(
            [
                _make_fake_response(function_calls=[{"name": "get_student_skills", "args": {}}]),
                _make_fake_response(function_calls=[{"name": "get_career_requirements", "args": {"role_title": "Java Developer"}}]),
                _make_fake_response(function_calls=[{"name": "get_quiz_performance", "args": {}}]),
            ]
        )
        limit_res = run_skill_analysis_agent(
            db,
            user,
            ctx,
            target_role="Java Developer",
            max_iterations=2,
            persist_gaps=False,
            client_override=loop_client,
        )
        assert limit_res["execution_mode"] == "structured_fallback"
        assert limit_res["agent_telemetry"]["iterations"] == 2
        assert "maximum reasoning iterations" in (limit_res["agent_telemetry"]["fallback_reason"] or "").lower()

        # 2. Cancellation callback -> aborts loop cleanly and falls back safely
        cancel_client = _ScriptedSkillGeminiClient(
            [_make_fake_response(function_calls=[{"name": "get_student_skills", "args": {}}])]
        )
        cancel_res = run_skill_analysis_agent(
            db,
            user,
            ctx,
            target_role="Java Developer",
            cancelled_check=lambda: True,
            persist_gaps=False,
            client_override=cancel_client,
        )
        assert cancel_res["execution_mode"] == "structured_fallback"
        assert "cancel" in (cancel_res["agent_telemetry"]["fallback_reason"] or "").lower()
        assert len(cancel_client.calls) == 0


def test_skill_analysis_http_endpoint_preserves_contract_and_logs(client, monkeypatch):
    uid, headers = _create_verified_student(
        client,
        email="route_compat@example.com",
        profile_payload={
            "department": "CSE",
            "target_job_role": "Java Developer",
            "technical_skills": "Java: Intermediate, SQL: Beginner, HTML: Intermediate, CSS: Intermediate",
        },
    )

    fake_client = _ScriptedSkillGeminiClient(
        [
            _make_fake_response(function_calls=[{"name": "identify_skill_gaps", "args": {"target_role": "Java Developer"}}]),
            _make_fake_response(
                text=json.dumps(
                    {
                        "target_role": "Java Developer",
                        "ai_summary": "Agentic endpoint analysis verified missing Spring Boot and JDBC skills.",
                        "evidence_used": ["identify_skill_gaps"],
                    }
                )
            ),
        ]
    )

    # Inject fake Gemini client into get_gemini_client for the route test
    monkeypatch.setattr("app.agents.specialized.skill_analysis_agent._can_invoke_gemini", lambda _override: True)
    monkeypatch.setattr("app.agents.gemini_engine.get_gemini_client", lambda: fake_client)

    resp = client.post(
        "/api/skills/analyze",
        headers=headers,
        json={"target_role": "Java Developer"},
    )
    assert resp.status_code == 200
    body = resp.json()

    # Exact existing public response contract + optional agent telemetry
    for required_key in (
        "target_role",
        "existing_skills",
        "missing_skills",
        "skills_needing_improvement",
        "strong_skills",
        "gap_report",
        "readiness_percent",
        "ai_summary",
        "execution_mode",
    ):
        assert required_key in body

    assert body["execution_mode"] == "gemini_agentic"
    assert body["target_role"] == "Java Developer"
    assert "Spring Boot" in body["missing_skills"]
    assert body["agent_telemetry"]["tool_calls_count"] == 1
    assert body["agent_telemetry"]["tools_called"] == ["identify_skill_gaps"]

    with SessionLocal() as db:
        log_row = (
            db.query(AgentExecutionLog)
            .filter(AgentExecutionLog.user_id == uid, AgentExecutionLog.agent_name == "skill_analysis_agent")
            .order_by(AgentExecutionLog.id.desc())
            .first()
        )
        assert log_row is not None
        assert log_row.execution_mode == "gemini_agentic"
