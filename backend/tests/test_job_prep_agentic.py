"""Independent tests for Step 5: Gemini-powered Agentic Job Preparation Agent."""
from __future__ import annotations

from datetime import date, datetime, timezone
import json
import time
from types import SimpleNamespace

from google.genai import errors as genai_errors
import pytest

from app.agents.specialized.job_prep_agent import run_job_preparation_agent
from app.services.approval_service import (
    ApprovalForbiddenError,
    confirm_agent_approval,
)
from app.agents.student_context import ensure_catalog_seeded, load_student_context
from app.agents.tools.registry import AGENT_TOOL_ALLOWLISTS, get_tools_for_agent
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.assessment import Assessment, AssessmentAttempt
from app.models.module2 import AgentExecutionLog, AssessmentResult, CareerGoal, Quiz, QuizAttempt
from app.models.user import StudentProfile, User


def _extract_function_responses(contents: list) -> dict[str, dict]:
    """Extract {tool_name: response_dict} passed back to Gemini inside contents."""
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
    prompt_tokens: int = 30,
    candidates_tokens: int = 18,
):
    parts = []
    fc_objs = []
    if function_calls:
        for idx, fc in enumerate(function_calls):
            fc_ns = SimpleNamespace(
                name=fc["name"],
                args=fc.get("args", {}),
                id=fc.get("id", f"jp_fc_{idx}"),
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


class _ScriptedJobGeminiClient:
    """Fake google.genai.Client capturing requests and executing dynamic turn callbacks."""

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
    full_name: str = "Diya Verma",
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


def test_job_prep_multi_step_gemini_calling_and_tool_result_inspection(client):
    uid, _ = _create_verified_student(
        client,
        email="jobprep_java@example.com",
        profile_payload={
            "department": "CSE",
            "target_job_role": "Java Developer",
            "technical_skills": "Java: Intermediate, SQL: Beginner, HTML: Intermediate",
        },
    )

    with SessionLocal() as db:
        ensure_catalog_seeded(db)
        user = db.get(User, uid)

        # Seed practical assessment evidence
        assess = Assessment(
            title="Java Coding Check",
            assessment_mode="practical",
            topic="Java",
            target_role="Java Developer",
            difficulty="intermediate",
            total_marks=10.0,
        )
        db.add(assess)
        db.flush()
        attempt = AssessmentAttempt(
            assessment_id=assess.id,
            user_id=uid,
            score=7,
            total_questions=10,
            status="submitted",
        )
        db.add(attempt)
        db.flush()
        db.add(
            AssessmentResult(
                user_id=uid,
                assessment_id=assess.id,
                attempt_id=attempt.id,
                topic="Java",
                score=7,
                total_questions=10,
                percentage=70.0,
                time_taken_seconds=240,
                weak_topics_json='["Spring Boot", "DSA"]',
                feedback_summary="Solid Java basics; practice Spring Boot REST APIs.",
            )
        )
        db.commit()

        ctx = load_student_context(db, user)

        def step1(turn, contents, config):
            # Initial prompt must NOT pre-embed required skills, student skills, or gap report
            prompt_text = " ".join(
                getattr(p, "text", "") or ""
                for p in (getattr(contents[0], "parts", None) or [])
            )
            assert "Spring Boot" not in prompt_text
            assert "missing_skills" not in prompt_text.lower()
            assert "Java: Intermediate" not in prompt_text

            declared_names = {
                fd.name for fd in (config.tools[0].function_declarations if config.tools else [])
            }
            assert declared_names == set(AGENT_TOOL_ALLOWLISTS["job_preparation_agent"])

            return _make_fake_response(
                function_calls=[
                    {"name": "get_authenticated_student_profile", "args": {}},
                    {"name": "get_student_skills", "args": {}},
                ]
            )

        def step2(turn, contents, config):
            resps = _extract_function_responses(contents)
            prof = resps["get_authenticated_student_profile"]["result"]
            skills = {s["name"] for s in resps["get_student_skills"]["result"]["recorded_skills"]}
            assert {"Java", "SQL"} <= skills
            target = prof["target_job_role"]
            return _make_fake_response(
                function_calls=[
                    {"name": "get_career_requirements", "args": {"role_title": target}},
                    {"name": "identify_skill_gaps", "args": {"target_role": target}},
                ]
            )

        def step3(turn, contents, config):
            resps = _extract_function_responses(contents)
            req_res = resps["get_career_requirements"]["result"]
            gap_res = resps["identify_skill_gaps"]["result"]
            assert req_res["found"] is True
            assert "Spring Boot" in gap_res["missing_skills"]
            # Follow-up tools based on observed gaps & profile
            return _make_fake_response(
                function_calls=[
                    {"name": "get_job_preparation_resources", "args": {"role_title": "Java Developer"}},
                    {"name": "get_assessment_performance_summary", "args": {}},
                ]
            )

        def step4(turn, contents, config):
            resps = _extract_function_responses(contents)
            resources = resps["get_job_preparation_resources"]["result"]["resources"]
            assess_summary = resps["get_assessment_performance_summary"]["result"]
            assert assess_summary["assessments_completed"] == 1
            assert assess_summary["avg_assessment_score"] == 70.0
            first_resource_title = resources[0]["title"] if resources else "Official Java Documentation"

            return _make_fake_response(
                text=json.dumps(
                    {
                        "resolved_role_title": "Java Developer",
                        "student_readiness_note": (
                            "With Java and SQL on your profile and a 70.0% Java assessment score, focus next on "
                            "Spring Boot, JDBC, and DSA to meet Java Developer expectations."
                        ),
                        "preparation_plan": [
                            "Review JDBC PreparedStatement transactions and connection pooling.",
                            f"Study verified CareerPilot material: {first_resource_title}.",
                            "Build a Spring Boot REST API with JPA and SQLite/PostgreSQL persistence.",
                            "Solve 25 core DSA array, string, and collection problems in Java.",
                            "Complete timed aptitude and OOP debugging mocks before interviews.",
                        ],
                        "interview_checklist": [
                            "Explain JVM memory model, Collections, and Stream API differences.",
                            "Walk through Spring Boot dependency injection and REST exception handling.",
                            "Solve two SQL JOIN and indexing queries on whiteboard.",
                            "Prepare STAR stories covering backend debugging and teamwork.",
                        ],
                        "missing_info": [],
                        "evidence_used": [
                            "get_authenticated_student_profile",
                            "get_student_skills",
                            "get_career_requirements",
                            "identify_skill_gaps",
                            "get_job_preparation_resources",
                            "get_assessment_performance_summary",
                        ],
                    }
                )
            )

        fake_client = _ScriptedJobGeminiClient([step1, step2, step3, step4])
        res = run_job_preparation_agent(
            db,
            user,
            ctx,
            job_title="Java Developer",
            custom_focus="Backend API Readiness",
            client_override=fake_client,
        )

    assert res["execution_mode"] == "gemini_agentic"
    assert res["job_role"]["title"] == "Java Developer"
    assert "70.0%" in res["student_readiness_note"]
    assert len(res["preparation_plan"]) == 5
    assert len(res["interview_checklist"]) == 4

    telem = res["agent_telemetry"]
    assert telem["is_agentic"] is True
    assert telem["iterations"] == 4
    assert telem["tool_calls_count"] == 6
    assert telem["tools_called"] == [
        "get_authenticated_student_profile",
        "get_student_skills",
        "get_career_requirements",
        "identify_skill_gaps",
        "get_job_preparation_resources",
        "get_assessment_performance_summary",
    ]


def test_job_prep_dynamic_tool_selection_and_personalized_interview_prep(client):
    ece_id, _ = _create_verified_student(
        client,
        email="jobprep_ece@example.com",
        profile_payload={
            "department": "ECE",
            "target_job_role": "Embedded Systems Engineer",
            "technical_skills": "Embedded C: Intermediate, Microcontrollers: Beginner",
        },
    )
    da_id, _ = _create_verified_student(
        client,
        email="jobprep_da@example.com",
        profile_payload={
            "department": "CSE",
            "target_job_role": "Data Analyst",
            "technical_skills": "SQL: Intermediate, Excel: Proficient",
        },
    )

    with SessionLocal() as db:
        ensure_catalog_seeded(db)
        ece_user = db.get(User, ece_id)
        da_user = db.get(User, da_id)

        # Seed a quiz attempt for ECE student
        qz = Quiz(
            user_id=ece_id,
            title="Embedded C Quiz",
            topic="Embedded C",
            difficulty="medium",
            quiz_type="topic",
            scheduled_date=date.today(),
        )
        db.add(qz)
        db.flush()
        db.add(
            QuizAttempt(
                quiz_id=qz.id,
                user_id=ece_id,
                score=6,
                total_questions=8,
                percentage=75.0,
                answers_json="{}",
                feedback_json="{}",
                completed_at=datetime.now(timezone.utc),
            )
        )
        db.commit()

        # Role A: ECE Embedded Systems Engineer -> Gemini checks required skills, resources & quiz history
        ece_client = _ScriptedJobGeminiClient(
            [
                _make_fake_response(
                    function_calls=[
                        {"name": "get_career_required_skills", "args": {"role_title": "Embedded Systems Engineer"}},
                        {"name": "get_quiz_performance", "args": {}},
                    ]
                ),
                lambda t, c, cfg: _make_fake_response(
                    text=json.dumps(
                        {
                            "resolved_role_title": "Embedded Systems Engineer",
                            "student_readiness_note": (
                                f"Embedded quiz score is {_extract_function_responses(c)['get_quiz_performance']['result']['avg_quiz_score']}%; "
                                "deepen RTOS and communication protocol readiness."
                            ),
                            "preparation_plan": [
                                "Practice bit manipulation and volatile keyword scenarios in Embedded C.",
                                "Implement UART, SPI, and I2C drivers on a microcontroller board.",
                                "Study RTOS task scheduling, interrupts, and mutex synchronization.",
                                "Build an end-to-end sensor telemetry project using RTOS queues.",
                            ],
                            "interview_checklist": [
                                "Explain interrupt latency, ISR safety, and memory-mapped I/O.",
                                "Compare SPI vs I2C vs UART timing and hardware wiring.",
                                "Debug pointer alignment and volatile register examples.",
                                "Review C bitwise coding interview problems.",
                            ],
                            "evidence_used": ["get_career_required_skills", "get_quiz_performance"],
                        }
                    )
                ),
            ]
        )
        res_ece = run_job_preparation_agent(
            db,
            ece_user,
            load_student_context(db, ece_user),
            job_title="Embedded Systems Engineer",
            client_override=ece_client,
        )

        # Role B: CSE Data Analyst with custom_focus -> Gemini checks goals & skill gaps
        da_client = _ScriptedJobGeminiClient(
            [
                _make_fake_response(
                    function_calls=[
                        {"name": "get_student_career_goals", "args": {}},
                        {"name": "identify_skill_gaps", "args": {"target_role": "Data Analyst"}},
                    ]
                ),
                lambda t, c, cfg: _make_fake_response(
                    text=json.dumps(
                        {
                            "resolved_role_title": "Data Analyst",
                            "student_readiness_note": "SQL and Excel are strong starting points; focus next on Power BI and Python.",
                            "preparation_plan": [
                                "Master window functions and CTE optimization in SQL.",
                                "Build an executive KPI dashboard in Power BI / Tableau.",
                                "Clean and visualize datasets with Python pandas and matplotlib.",
                                "Practice A/B testing metrics and business case studies.",
                            ],
                            "interview_checklist": [
                                "Explain SQL INNER vs LEFT JOIN and GROUP BY/HAVING semantics.",
                                "Present a Power BI dashboard walkthrough highlighting KPI insights.",
                                "Practice descriptive statistics and funnel conversion case questions.",
                                "Communicate data storytelling tradeoffs concisely.",
                            ],
                            "evidence_used": ["get_student_career_goals", "identify_skill_gaps"],
                        }
                    )
                ),
            ]
        )
        res_da = run_job_preparation_agent(
            db,
            da_user,
            load_student_context(db, da_user),
            job_title="Data Analyst",
            custom_focus="SQL & Power BI Dashboards",
            client_override=da_client,
        )

    assert res_ece["agent_telemetry"]["tools_called"] == ["get_career_required_skills", "get_quiz_performance"]
    assert res_da["agent_telemetry"]["tools_called"] == ["get_student_career_goals", "identify_skill_gaps"]
    assert "75.0%" in res_ece["student_readiness_note"]
    assert any("RTOS" in item or "SPI" in item for item in res_ece["interview_checklist"])
    assert any("SQL" in item and "Power BI" in " ".join(res_da["interview_checklist"]) for item in res_da["interview_checklist"])


def test_job_prep_handles_missing_invalid_roles_and_missing_student_info(client):
    uid, _ = _create_verified_student(client, email="jobprep_empty@example.com")

    with SessionLocal() as db:
        ensure_catalog_seeded(db)
        user = db.get(User, uid)
        ctx = load_student_context(db, user)

        # 1. Invalid target role name -> Gemini sees found=false, does not invent role requirements
        invalid_role_client = _ScriptedJobGeminiClient(
            [
                _make_fake_response(function_calls=[{"name": "get_career_requirements", "args": {"role_title": "Galactic Pilot"}}]),
                lambda t, c, cfg: (
                    assert_found_false(_extract_function_responses(c)["get_career_requirements"]["result"])
                    or _make_fake_response(
                        text=json.dumps(
                            {
                                "resolved_role_title": "",
                                "student_readiness_note": "Requested role 'Galactic Pilot' was not found in the catalog.",
                                "preparation_plan": [
                                    "Select a recognized career track from the CareerPilot catalog.",
                                    "Complete your profile academic branch and target job role.",
                                    "Record existing technical skills for baseline readiness.",
                                    "Run a Skill Analysis check once profile fields are saved.",
                                ],
                                "interview_checklist": [
                                    "Confirm target job role matches catalog options.",
                                    "List foundational programming or core domain skills.",
                                    "Review general aptitude preparation topics.",
                                    "Prepare a 60-second career introduction.",
                                ],
                                "missing_info": ["unmatched_requested_role: Galactic Pilot"],
                                "evidence_used": ["get_career_requirements"],
                            }
                        )
                    )
                ),
            ]
        )
        res_invalid = run_job_preparation_agent(
            db,
            user,
            ctx,
            job_title="Galactic Pilot",
            client_override=invalid_role_client,
        )
        assert res_invalid["execution_mode"] == "gemini_agentic"
        assert res_invalid["agent_telemetry"]["requested_role_found"] is False
        assert "not found" in res_invalid["student_readiness_note"].lower()

        # 2. Missing student info & no explicit role -> deterministic mode also flags missing info cleanly
        res_missing = run_job_preparation_agent(db, user, ctx, use_llm=False)
        assert res_missing["execution_mode"] == "structured_fallback"
        assert set(res_missing["agent_telemetry"]["missing_info"]) >= {
            "technical_skills",
            "target_job_role",
            "department",
        }


def assert_found_false(result_dict: dict) -> None:
    assert result_dict.get("found") is False


def test_job_prep_goal_update_requires_student_confirm_and_revalidates_ownership(client):
    stu1_id, _ = _create_verified_student(
        client,
        email="goal_owner1@example.com",
        profile_payload={
            "department": "CSE",
            "target_job_role": "Java Developer",
            "technical_skills": "Java: Intermediate",
        },
    )
    stu2_id, _ = _create_verified_student(
        client,
        email="goal_owner2@example.com",
        profile_payload={"department": "CSE", "target_job_role": "QA Engineer"},
    )

    with SessionLocal() as db:
        ensure_catalog_seeded(db)
        stu1 = db.get(User, stu1_id)
        ctx1 = load_student_context(db, stu1)

        # A. Exploring another job role MUST NOT silently overwrite profile or CareerGoal
        explore_client = _ScriptedJobGeminiClient(
            [
                _make_fake_response(function_calls=[{"name": "get_career_requirements", "args": {"role_title": "Data Analyst"}}]),
                _make_fake_response(
                    text=json.dumps(
                        {
                            "resolved_role_title": "Data Analyst",
                            "student_readiness_note": "Exploration plan for Data Analyst without modifying saved target.",
                            "preparation_plan": [
                                "Learn SQL queries and aggregations.",
                                "Build Power BI dashboards.",
                                "Practice Python pandas.",
                                "Solve analytics case studies.",
                            ],
                            "interview_checklist": [
                                "Explain SQL joins.",
                                "Discuss KPI dashboards.",
                                "Explain A/B testing basics.",
                                "Present one data project.",
                            ],
                        }
                    )
                ),
            ]
        )
        run_job_preparation_agent(db, stu1, ctx1, job_title="Data Analyst", client_override=explore_client)
        prof_after_explore = db.query(StudentProfile).filter(StudentProfile.user_id == stu1_id).first()
        assert prof_after_explore.target_job_role == "Java Developer"

        # B. Agent attempts update_student_career_goal WITHOUT student confirmation -> pauses for approval
        #    and issues a server-generated approval_token backed by SQLite LangGraph checkpoint
        confirm_client = _ScriptedJobGeminiClient(
            [
                _make_fake_response(
                    function_calls=[
                        {"name": "update_student_career_goal", "args": {"target_role": "Data Analyst"}}
                    ]
                ),
                lambda t, c, cfg: (
                    assert_goal_updated(_extract_function_responses(c)["update_student_career_goal"])
                    or _make_fake_response(
                        text=json.dumps(
                            {
                                "resolved_role_title": "Data Analyst",
                                "student_readiness_note": "Target role updated to Data Analyst with your confirmation.",
                                "preparation_plan": [
                                    "Complete SQL intermediate joins and window functions.",
                                    "Learn Python pandas and data cleaning workflows.",
                                    "Build a Power BI portfolio dashboard.",
                                    "Complete mock analytics interviews.",
                                ],
                                "interview_checklist": [
                                    "SQL aggregations and window queries.",
                                    "Data cleaning scenario walkthrough.",
                                    "KPI definition and dashboard storytelling.",
                                    "Communication and analytical case framing.",
                                ],
                                "evidence_used": ["update_student_career_goal"],
                            }
                        )
                    )
                ),
            ]
        )
        paused_res = run_job_preparation_agent(
            db,
            stu1,
            ctx1,
            job_title="Data Analyst",
            client_override=confirm_client,
        )
        assert paused_res["execution_mode"] == "approval_required"
        assert paused_res["pending_approval"]["tool_name"] == "update_student_career_goal"
        assert paused_res["pending_approval"]["proposed_arguments"]["target_role"] == "Data Analyst"
        assert paused_res["pending_approval"]["approval_token"]
        assert paused_res["agent_telemetry"]["is_agentic"] is False
        assert paused_res["agent_telemetry"]["approval_required"] is True
        assert paused_res["agent_telemetry"]["goal_updated"] is False
        db.refresh(prof_after_explore)
        assert prof_after_explore.target_job_role == "Java Developer"

        token = paused_res["pending_approval"]["approval_token"]
        stu2 = db.get(User, stu2_id)

        # C. Cross-student confirmation attempt must fail ownership validation
        with pytest.raises(ApprovalForbiddenError, match="Cross-student approval"):
            confirm_agent_approval(
                db,
                stu2,
                approval_token=token,
                decision="approve",
                client_override=confirm_client,
            )

        # D. Admin role cannot approve student career-goal mutation
        admin_user = User(
            full_name="Admin Approver",
            email="admin_approver@example.com",
            password_hash=hash_password("AdminPass@123"),
            role="admin",
            admin_role="super_admin",
            is_active=True,
            email_verified=True,
        )
        db.add(admin_user)
        db.commit()
        db.refresh(admin_user)
        with pytest.raises(ApprovalForbiddenError):
            confirm_agent_approval(
                db,
                admin_user,
                approval_token=token,
                decision="approve",
                client_override=confirm_client,
            )

        # E. Valid authenticated student confirmation resumes checkpointed LangGraph cleanly
        confirmed = confirm_agent_approval(
            db,
            stu1,
            approval_token=token,
            decision="approve",
            client_override=confirm_client,
        )
        assert confirmed["approval_status"] == "completed"
        assert confirmed["goal_updated"] is True
        approved_res = confirmed["result"]
        assert approved_res["execution_mode"] == "gemini_agentic"
        assert approved_res["agent_telemetry"]["goal_updated"] is True
        db.refresh(prof_after_explore)
        assert prof_after_explore.target_job_role == "Data Analyst"
        goal_row = db.query(CareerGoal).filter(CareerGoal.user_id == stu1_id, CareerGoal.status == "active").first()
        assert goal_row is not None
        assert goal_row.target_role == "Data Analyst"


def assert_goal_updated(tool_resp: dict) -> None:
    assert tool_resp.get("ok") is True
    assert tool_resp["result"]["updated"] is True


def test_job_prep_blocks_unauthorized_and_cross_student_access(client):
    stu1_id, _ = _create_verified_student(
        client,
        email="jp_iso1@example.com",
        profile_payload={"target_job_role": "Java Developer", "technical_skills": "Java: Advanced"},
    )
    stu2_id, _ = _create_verified_student(
        client,
        email="jp_iso2@example.com",
        profile_payload={"target_job_role": "Cloud Engineer", "technical_skills": "Terraform: Expert, Kubernetes: Expert"},
    )

    with SessionLocal() as db:
        ensure_catalog_seeded(db)
        stu1 = db.get(User, stu1_id)
        tools = get_tools_for_agent("job_preparation_agent", db=db, role=stu1.role)
        tool_names = {t.name for t in tools}
        assert "generate_learning_roadmap" not in tool_names
        assert "admin_manage_question_bank_status" not in tool_names

        rogue_client = _ScriptedJobGeminiClient(
            [
                _make_fake_response(
                    function_calls=[
                        {"name": "generate_learning_roadmap", "args": {"target": "Hacked"}},
                        {"name": "get_student_skills", "args": {"student_id": stu2_id}},
                    ]
                ),
                _make_fake_response(
                    text=json.dumps(
                        {
                            "resolved_role_title": "Java Developer",
                            "student_readiness_note": "Blocked unauthorized roadmap mutation and cross-student skill read.",
                            "preparation_plan": [
                                "Focus on Java backend services.",
                                "Build Spring Boot APIs.",
                                "Strengthen SQL indexing.",
                                "Practice coding rounds.",
                            ],
                            "interview_checklist": [
                                "Core Java OOP.",
                                "Spring Boot basics.",
                                "SQL queries.",
                                "System design fundamentals.",
                            ],
                        }
                    )
                ),
            ]
        )

        res = run_job_preparation_agent(
            db,
            stu1,
            load_student_context(db, stu1),
            job_title="Java Developer",
            client_override=rogue_client,
        )

    trace = res["agent_telemetry"]["tool_trace"]
    assert trace[0]["tool_name"] == "generate_learning_roadmap"
    assert trace[0]["status"] == "permission_denied"
    assert trace[1]["tool_name"] == "get_student_skills"
    assert trace[1]["status"] == "execution_error"
    assert "cross-student data access is prohibited" in (trace[1]["error_message"] or "").lower()
    second_turn_resps = _extract_function_responses(rogue_client.calls[1]["contents"])
    assert "Terraform" not in json.dumps(second_turn_resps)
    # Neither tool completed -> cannot be classified as gemini_agentic
    assert res["execution_mode"] == "gemini_single_shot"
    assert res["agent_telemetry"]["is_agentic"] is False


def test_job_prep_api_failure_single_shot_limits_cancellation_and_timeout(client):
    uid, _ = _create_verified_student(
        client,
        email="jp_resilience@example.com",
        profile_payload={"target_job_role": "Python Developer", "technical_skills": "Python: Intermediate"},
    )

    with SessionLocal() as db:
        ensure_catalog_seeded(db)
        user = db.get(User, uid)
        ctx = load_student_context(db, user)

        # 1. Persistent 503 API failure -> deterministic structured_fallback
        err_client = _ScriptedJobGeminiClient(
            [
                genai_errors.ServerError(503, {"error": {"message": "Service unavailable"}}, None),
                genai_errors.ServerError(503, {"error": {"message": "Service unavailable"}}, None),
                genai_errors.ServerError(503, {"error": {"message": "Service unavailable"}}, None),
            ]
        )
        res_err = run_job_preparation_agent(db, user, ctx, job_title="Python Developer", client_override=err_client)
        assert res_err["execution_mode"] == "structured_fallback"
        assert res_err["agent_telemetry"]["is_agentic"] is False
        assert "503" in (res_err["agent_telemetry"]["fallback_reason"] or "")

        # 2. Single-shot (0 tool calls) -> gemini_single_shot, not gemini_agentic
        single_client = _ScriptedJobGeminiClient(
            [
                _make_fake_response(
                    text=json.dumps(
                        {
                            "resolved_role_title": "Python Developer",
                            "student_readiness_note": "Single-shot overview for Python Developer.",
                            "preparation_plan": [
                                "Review Python internals.",
                                "Build FastAPI services.",
                                "Practice SQL queries.",
                                "Complete algorithm exercises.",
                            ],
                            "interview_checklist": [
                                "Python decorators and generators.",
                                "REST API design.",
                                "Database transactions.",
                                "Testing with pytest.",
                            ],
                        }
                    )
                )
            ]
        )
        res_single = run_job_preparation_agent(db, user, ctx, job_title="Python Developer", client_override=single_client)
        assert res_single["execution_mode"] == "gemini_single_shot"
        assert res_single["agent_telemetry"]["is_agentic"] is False

        # 3. Iteration limit reached before completion -> structured_fallback
        loop_client = _ScriptedJobGeminiClient(
            [
                _make_fake_response(function_calls=[{"name": "get_student_skills", "args": {}}]),
                _make_fake_response(function_calls=[{"name": "get_career_requirements", "args": {"role_title": "Python Developer"}}]),
            ]
        )
        res_limit = run_job_preparation_agent(
            db,
            user,
            ctx,
            job_title="Python Developer",
            max_iterations=2,
            client_override=loop_client,
        )
        assert res_limit["execution_mode"] == "structured_fallback"
        assert res_limit["agent_telemetry"]["iterations"] == 2
        assert "maximum reasoning iterations" in (res_limit["agent_telemetry"]["fallback_reason"] or "").lower()

        # 4. Cancellation callback -> structured_fallback without executing LLM calls
        cancel_client = _ScriptedJobGeminiClient(
            [_make_fake_response(function_calls=[{"name": "get_student_skills", "args": {}}])]
        )
        res_cancel = run_job_preparation_agent(
            db,
            user,
            ctx,
            job_title="Python Developer",
            cancelled_check=lambda: True,
            client_override=cancel_client,
        )
        assert res_cancel["execution_mode"] == "structured_fallback"
        assert "cancel" in (res_cancel["agent_telemetry"]["fallback_reason"] or "").lower()
        assert len(cancel_client.calls) == 0

        # 5. Execution timeout exceeded between iterations -> structured_fallback
        def slow_step(turn, contents, config):
            time.sleep(0.05)
            return _make_fake_response(function_calls=[{"name": "get_student_skills", "args": {}}])

        timeout_client = _ScriptedJobGeminiClient([slow_step, slow_step])
        res_timeout = run_job_preparation_agent(
            db,
            user,
            ctx,
            job_title="Python Developer",
            max_duration_seconds=0.01,
            client_override=timeout_client,
        )
        assert res_timeout["execution_mode"] == "structured_fallback"
        assert "timeout" in (res_timeout["agent_telemetry"]["fallback_reason"] or "").lower()


def test_job_prep_http_endpoint_preserves_contract_logs_and_rbac(client, monkeypatch):
    uid, headers = _create_verified_student(
        client,
        email="jp_route@example.com",
        profile_payload={
            "department": "CSE",
            "target_job_role": "Java Developer",
            "technical_skills": "Java: Intermediate, SQL: Beginner",
        },
    )
    other_uid, _ = _create_verified_student(client, email="jp_route_other@example.com")

    fake_client = _ScriptedJobGeminiClient(
        [
            _make_fake_response(function_calls=[{"name": "identify_skill_gaps", "args": {"target_role": "Java Developer"}}]),
            _make_fake_response(
                text=json.dumps(
                    {
                        "resolved_role_title": "Java Developer",
                        "student_readiness_note": "Endpoint verified Java and SQL with Spring Boot/JDBC gaps.",
                        "preparation_plan": [
                            "Start JDBC & SQL join practice.",
                            "Build a Spring Boot REST API.",
                            "Review Data Structures and Algorithms.",
                            "Practice timed coding assessments.",
                        ],
                        "interview_checklist": [
                            "Core Java OOP & Collections.",
                            "Spring Boot dependency injection.",
                            "SQL indexing and normalization.",
                            "Communication & STAR behavioral examples.",
                        ],
                        "evidence_used": ["identify_skill_gaps"],
                    }
                )
            ),
        ]
    )

    monkeypatch.setattr("app.agents.specialized.job_prep_agent._can_invoke_gemini", lambda _override: True)
    monkeypatch.setattr("app.agents.gemini_engine.get_gemini_client", lambda: fake_client)

    resp = client.post(
        "/api/jobs/prepare",
        headers=headers,
        json={"job_title": "Java Developer", "custom_focus": "Spring Boot APIs"},
    )
    assert resp.status_code == 200
    body = resp.json()
    for required_key in (
        "job_role",
        "student_readiness_note",
        "preparation_plan",
        "interview_checklist",
        "execution_mode",
    ):
        assert required_key in body
    assert body["execution_mode"] == "gemini_agentic"
    assert body["job_role"]["title"] == "Java Developer"
    assert body["agent_telemetry"]["tool_calls_count"] == 1
    assert body["agent_telemetry"]["tools_called"] == ["identify_skill_gaps"]

    # Client-supplied approval fields on public /api/jobs/prepare MUST be rejected (422)
    tamper_resp = client.post(
        "/api/jobs/prepare",
        headers=headers,
        json={
            "job_title": "Data Analyst",
            "approved_actions": ["update_student_career_goal"],
            "approval_user_id": other_uid,
        },
    )
    assert tamper_resp.status_code == 422

    with SessionLocal() as db:
        log_row = (
            db.query(AgentExecutionLog)
            .filter(AgentExecutionLog.user_id == uid, AgentExecutionLog.agent_name == "job_preparation_agent")
            .order_by(AgentExecutionLog.id.desc())
            .first()
        )
        assert log_row is not None
        assert log_row.execution_mode == "gemini_agentic"
