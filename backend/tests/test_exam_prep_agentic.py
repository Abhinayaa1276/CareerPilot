"""Comprehensive independent tests for Step 6: Gemini-powered Agentic Exam Preparation Agent."""
from __future__ import annotations

from datetime import date, datetime, timezone
import json
import time
from types import SimpleNamespace

from google.genai import errors as genai_errors

from app.agents.specialized.exam_prep_agent import run_exam_preparation_agent
from app.agents.student_context import ensure_catalog_seeded, load_student_context
from app.agents.tools.registry import AGENT_TOOL_ALLOWLISTS, get_tools_for_agent
from app.core.database import SessionLocal
from app.models.module2 import (
    AgentExecutionLog,
    ExamCatalog,
    ExamPrepPlan,
    Quiz,
    QuizAttempt,
)
from app.models.resource import LearningResource
from app.models.user import User


def _extract_func_responses(contents: list) -> dict[str, dict]:
    """Extract {tool_name: response_dict} passed back to Gemini across turns."""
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
    prompt_tokens: int = 28,
    candidates_tokens: int = 16,
):
    parts = []
    fc_objs = []
    for idx, fc in enumerate(function_calls or []):
        ns = SimpleNamespace(name=fc["name"], args=fc.get("args", {}), id=fc.get("id", f"ex_fc_{idx}"))
        fc_objs.append(ns)
        parts.append(SimpleNamespace(function_call=ns, text=None))
    if text:
        parts.append(SimpleNamespace(function_call=None, text=text))
    return SimpleNamespace(
        text=text,
        function_calls=fc_objs or None,
        candidates=[SimpleNamespace(content=SimpleNamespace(role="model", parts=parts))],
        usage_metadata=SimpleNamespace(
            prompt_token_count=prompt_tokens,
            candidates_token_count=candidates_tokens,
            total_token_count=prompt_tokens + candidates_tokens,
        ),
        parsed=None,
    )


class _ScriptedExamGeminiClient:
    """Fake google.genai.Client scripting multi-step exam tool reasoning."""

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
    department: str | None = None,
    technical_skills: str | None = None,
    skill_level: str | None = None,
) -> tuple[int, dict[str, str]]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Exam Scholar", "email": email, "password": "Password123!"},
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
    profile_payload = {
        k: v
        for k, v in {
            "department": department,
            "technical_skills": technical_skills,
            "skill_level": skill_level,
        }.items()
        if v is not None
    }
    if profile_payload:
        upd = client.put("/api/student/profile", headers=headers, json=profile_payload)
        assert upd.status_code == 200
    return uid, headers


def test_exam_prep_multi_step_tool_calling_and_result_inspection(client, caplog):
    uid, _ = _create_verified_student(
        client,
        email="exam_ece@example.com",
        department="Electronics and Communication Engineering",
        technical_skills="Signals, Embedded C",
        skill_level="Beginner",
    )

    with SessionLocal() as db:
        ensure_catalog_seeded(db)
        user = db.get(User, uid)

        # Seed prior quiz performance + a prior ExamPrepPlan for progress inspection
        qz = Quiz(
            user_id=uid,
            title="ECE Signals Quiz",
            topic="Signals & Systems",
            difficulty="medium",
            quiz_type="branch",
            branch_code="ECE",
            scheduled_date=date.today(),
        )
        db.add(qz)
        db.flush()
        db.add(
            QuizAttempt(
                quiz_id=qz.id,
                user_id=uid,
                score=5,
                total_questions=8,
                percentage=62.5,
                answers_json="{}",
                feedback_json="{}",
                completed_at=datetime.now(timezone.utc),
            )
        )
        ec_exam = db.query(ExamCatalog).filter(ExamCatalog.exam_code == "EC").first()
        assert ec_exam is not None
        db.add(
            ExamPrepPlan(
                user_id=uid,
                exam_id=ec_exam.id,
                exam_name=ec_exam.name,
                plan_json=json.dumps([{"section": "Digital Circuits", "weekly_hours": 4}]),
                weak_subjects_json=json.dumps(["Analog Circuits"]),
            )
        )
        db.commit()

        ctx = load_student_context(db, user)

        def step1(turn, contents, config):
            # Initial prompt MUST NOT include student PII/IDs or pre-dump syllabus/scores
            prompt_text = " ".join(
                getattr(p, "text", "") or ""
                for p in (getattr(contents[0], "parts", None) or [])
            )
            assert "Exam Scholar" not in prompt_text
            assert "exam_ece@example.com" not in prompt_text
            assert "user_id=" not in prompt_text
            assert "Analog Circuits" in prompt_text  # caller weak subject
            assert "Laplace" not in prompt_text
            assert "62.5" not in prompt_text

            declared = {fd.name for fd in (config.tools[0].function_declarations if config.tools else [])}
            assert declared == set(AGENT_TOOL_ALLOWLISTS["exam_preparation_agent"])

            return _make_fake_response(
                function_calls=[
                    {"name": "get_student_academic_details", "args": {}},
                    {"name": "discover_exams", "args": {"search": "GATE"}},
                ]
            )

        def step2(turn, contents, config):
            resps = _extract_func_responses(contents)
            acad = resps["get_student_academic_details"]["result"]
            disc = resps["discover_exams"]["result"]
            assert acad["normalized_branch"] == "ECE"
            assert disc["recommended_gate_paper"]["exam_code"] == "EC"
            rec_id = disc["recommended_gate_paper"]["id"]
            return _make_fake_response(
                function_calls=[
                    {"name": "get_exam_details_and_syllabus", "args": {"exam_id": rec_id}},
                    {"name": "get_exam_subject_topics", "args": {"exam_id": rec_id, "subject": "Analog"}},
                ]
            )

        def step3(turn, contents, config):
            resps = _extract_func_responses(contents)
            det = resps["get_exam_details_and_syllabus"]["result"]
            subj = resps["get_exam_subject_topics"]["result"]
            assert det["found"] is True
            assert det["exam"]["exam_code"] == "EC"
            assert subj["subject_found"] is True
            return _make_fake_response(
                function_calls=[
                    {"name": "get_exam_prep_progress", "args": {}},
                    {"name": "get_quiz_performance", "args": {}},
                    {"name": "get_exam_preparation_resources", "args": {"exam_name": "GATE", "branch_code": "ECE"}},
                ]
            )

        def step4(turn, contents, config):
            resps = _extract_func_responses(contents)
            prog = resps["get_exam_prep_progress"]["result"]
            qperf = resps["get_quiz_performance"]["result"]
            ex_res = resps["get_exam_preparation_resources"]["result"]
            assert prog["total_saved_exam_plans"] == 1
            assert qperf["avg_quiz_score"] == 62.5
            res_titles = [r["title"] for r in ex_res.get("resources", [])]
            return _make_fake_response(
                text=json.dumps(
                    {
                        "resolved_exam_name": "GATE (Electronics & Communication - EC)",
                        "resolved_exam_id": ec_exam.id,
                        "evaluation_guidance": (
                            "Calibrated for ECE beginner level at 3 hrs/day (21 hrs/week). "
                            "Given your 62.5% ECE quiz average and prior weak tag on Analog Circuits, "
                            f"start with Signals & Analog foundations. Resources: {', '.join(res_titles[:2]) or 'GATE EC official portal'}."
                        ),
                        "topic_wise_plan": [
                            {
                                "section": "Analog Circuits",
                                "topics": ["Op-Amp circuits", "BJT & MOSFET biasing", "Feedback amplifiers"],
                                "weekly_hours": 8,
                                "priority": "high",
                                "focus_strategy": "Beginner focus: solve foundational small-signal circuit problems daily.",
                            },
                            {
                                "section": "Networks, Signals & Systems",
                                "topics": ["Laplace & Fourier transforms", "BIBO stability", "Network theorems"],
                                "weekly_hours": 7,
                                "priority": "high",
                                "focus_strategy": "Review transform properties and Laplace ROC boundary drills.",
                            },
                            {
                                "section": "General Aptitude & Engineering Mathematics",
                                "topics": ["Linear Algebra", "Probability", "Verbal & Quantitative Aptitude"],
                                "weekly_hours": 6,
                                "priority": "medium",
                                "focus_strategy": "Daily 30-minute aptitude & math mixed drills.",
                            },
                        ],
                        "missing_info": [],
                        "evidence_used": [
                            "get_student_academic_details",
                            "discover_exams",
                            "get_exam_details_and_syllabus",
                            "get_exam_subject_topics",
                            "get_exam_prep_progress",
                            "get_quiz_performance",
                            "get_exam_preparation_resources",
                        ],
                    }
                )
            )

        res = run_exam_preparation_agent(
            db,
            user,
            ctx,
            exam_name="GATE",
            weak_subjects=["Analog Circuits"],
            hours_per_day=3,
            preparation_level="beginner",
            client_override=_ScriptedExamGeminiClient([step1, step2, step3, step4]),
        )

    assert res["execution_mode"] == "gemini_agentic"
    assert res["exam"]["exam_code"] == "EC"
    assert "62.5%" in res["evaluation_guidance"]
    assert res["recommended_coding_questions"] == []  # EC does not force software coding drills
    assert "exam_ece@example.com" not in caplog.text

    telem = res["agent_telemetry"]
    assert telem["is_agentic"] is True
    assert telem["student_branch"] == "ECE"
    assert telem["iterations"] == 4
    assert telem["tool_calls_count"] == 7
    assert telem["tools_called"] == [
        "get_student_academic_details",
        "discover_exams",
        "get_exam_details_and_syllabus",
        "get_exam_subject_topics",
        "get_exam_prep_progress",
        "get_quiz_performance",
        "get_exam_preparation_resources",
    ]


def test_exam_prep_dynamic_tool_selection_across_branches_exam_types_and_levels(client):
    me_id, _ = _create_verified_student(client, email="exam_me@example.com", department="Mechanical Engineering")
    cse_id, _ = _create_verified_student(client, email="exam_cse@example.com", department="CSE")

    with SessionLocal() as db:
        ensure_catalog_seeded(db)
        me_user = db.get(User, me_id)
        cse_user = db.get(User, cse_id)

        # Student 1: ME student asking for GATE -> checks academic details & GATE ME syllabus
        me_client = _ScriptedExamGeminiClient(
            [
                _make_fake_response(
                    function_calls=[
                        {"name": "get_student_academic_details", "args": {}},
                        {"name": "get_exam_details_and_syllabus", "args": {"exam_name": "GATE", "branch_code": "ME"}},
                    ]
                ),
                lambda t, c, cfg: _make_fake_response(
                    text=json.dumps(
                        {
                            "resolved_exam_name": _extract_func_responses(c)["get_exam_details_and_syllabus"]["result"]["exam"]["name"],
                            "evaluation_guidance": "ME GATE focus calibrated for Thermodynamics and Design.",
                            "topic_wise_plan": [
                                {
                                    "section": "Fluid Mechanics & Thermal Sciences",
                                    "topics": ["Thermodynamics cycles", "Heat Transfer"],
                                    "weekly_hours": 10,
                                    "priority": "high",
                                    "focus_strategy": "Advanced previous-year numerical speed drills.",
                                }
                            ],
                            "evidence_used": ["get_student_academic_details", "get_exam_details_and_syllabus"],
                        }
                    )
                ),
            ]
        )
        res_me = run_exam_preparation_agent(
            db,
            me_user,
            load_student_context(db, me_user),
            exam_name="GATE",
            hours_per_day=4,
            preparation_level="advanced",
            persist_plan=False,
            client_override=me_client,
        )

        # Student 2: CSE student asking for GRE -> inspects GRE details & assessment summary
        gre_client = _ScriptedExamGeminiClient(
            [
                _make_fake_response(
                    function_calls=[
                        {"name": "get_exam_details_and_syllabus", "args": {"exam_name": "GRE"}},
                        {"name": "get_assessment_performance_summary", "args": {}},
                    ]
                ),
                _make_fake_response(
                    text=json.dumps(
                        {
                            "resolved_exam_name": "GRE General Test",
                            "evaluation_guidance": "GRE plan focusing on Quantitative & Verbal Reasoning at 2 hrs/day.",
                            "topic_wise_plan": [
                                {
                                    "section": "Quantitative Reasoning",
                                    "topics": ["Algebra", "Data Interpretation"],
                                    "weekly_hours": 7,
                                    "priority": "high",
                                    "focus_strategy": "Timed quantitative comparison sets.",
                                },
                                {
                                    "section": "Verbal Reasoning",
                                    "topics": ["Text Completion", "Reading Comprehension"],
                                    "weekly_hours": 7,
                                    "priority": "medium",
                                    "focus_strategy": "Daily vocabulary & argument analysis drills.",
                                },
                            ],
                            "evidence_used": ["get_exam_details_and_syllabus", "get_assessment_performance_summary"],
                        }
                    )
                ),
            ]
        )
        res_gre = run_exam_preparation_agent(
            db,
            cse_user,
            load_student_context(db, cse_user),
            exam_name="GRE",
            hours_per_day=2,
            preparation_level="intermediate",
            persist_plan=False,
            client_override=gre_client,
        )

    assert res_me["exam"]["exam_code"] == "ME"
    assert res_gre["exam"]["name"] == "GRE General Test"
    assert res_me["agent_telemetry"]["tools_called"] != res_gre["agent_telemetry"]["tools_called"]
    assert res_me["recommended_coding_questions"] == []


def test_exam_prep_handles_missing_exam_missing_syllabus_and_missing_resources(client):
    uid, _ = _create_verified_student(client, email="exam_missing@example.com")

    with SessionLocal() as db:
        ensure_catalog_seeded(db)
        user = db.get(User, uid)

        # 1. Missing / unknown exam name -> tool returns found=False; no fake CareerGoal/ExamPrepPlan written
        missing_exam_client = _ScriptedExamGeminiClient(
            [
                _make_fake_response(
                    function_calls=[{"name": "get_exam_details_and_syllabus", "args": {"exam_name": "Unknown Exam 999"}}]
                ),
                lambda t, c, cfg: (
                    assert_true(_extract_func_responses(c)["get_exam_details_and_syllabus"]["result"]["found"] is False)
                    or _make_fake_response(
                        text=json.dumps(
                            {
                                "resolved_exam_name": "",
                                "evaluation_guidance": "Requested exam 'Unknown Exam 999' was not found in CareerPilot catalog.",
                                "topic_wise_plan": [
                                    {
                                        "section": "Catalog Selection Needed",
                                        "topics": ["Verify target exam name in CareerPilot catalog"],
                                        "weekly_hours": 2,
                                        "priority": "high",
                                        "focus_strategy": "Use discover_exams to choose a supported exam.",
                                    }
                                ],
                                "missing_info": ["unmatched_exam: Unknown Exam 999"],
                                "evidence_used": ["get_exam_details_and_syllabus"],
                            }
                        )
                    )
                ),
            ]
        )
        res_unknown = run_exam_preparation_agent(
            db,
            user,
            load_student_context(db, user),
            exam_name="Unknown Exam 999",
            client_override=missing_exam_client,
        )
        assert res_unknown["execution_mode"] == "gemini_agentic"
        assert res_unknown["agent_telemetry"]["requested_exam_found"] is False
        assert "not found" in res_unknown["evaluation_guidance"].lower()
        assert db.query(ExamPrepPlan).filter(ExamPrepPlan.user_id == uid).count() == 0

        # 2. Custom exam with empty syllabus & empty learning resources -> reports limitations honestly
        empty_exam = ExamCatalog(
            name="Special Architecture Test",
            category="Technical Examinations",
            exam_code="ARCH_EMPTY",
            relevant_branches_json='["CE"]',
            is_branch_specific=True,
            resources_json="[]",
            description="Exam without detailed syllabus yet.",
            sections_json="[]",
            syllabus_json="{}",
            official_notice="Verify syllabus on official portal.",
            is_active=True,
        )
        db.add(empty_exam)
        db.query(LearningResource).update(
            {LearningResource.is_verified: False, LearningResource.verification_status: "pending"}
        )
        db.commit()
        db.refresh(empty_exam)

        empty_client = _ScriptedExamGeminiClient(
            [
                _make_fake_response(
                    function_calls=[
                        {"name": "get_exam_details_and_syllabus", "args": {"exam_id": empty_exam.id}},
                        {"name": "get_exam_preparation_resources", "args": {"exam_name": "ARCH_EMPTY"}},
                    ]
                ),
                lambda t, c, cfg: (
                    assert_true(
                        _extract_func_responses(c)["get_exam_details_and_syllabus"]["result"]["syllabus_missing"] is True
                        and _extract_func_responses(c)["get_exam_preparation_resources"]["result"]["resources"] == []
                    )
                    or _make_fake_response(
                        text=json.dumps(
                            {
                                "resolved_exam_name": "Special Architecture Test",
                                "resolved_exam_id": empty_exam.id,
                                "evaluation_guidance": (
                                    "Detailed syllabus entries and verified catalog resources are currently unavailable "
                                    "for Special Architecture Test; verify the official exam portal before planning sections."
                                ),
                                "topic_wise_plan": [
                                    {
                                        "section": "Official Syllabus Verification",
                                        "topics": ["Confirm official syllabus notice"],
                                        "weekly_hours": 4,
                                        "priority": "high",
                                        "focus_strategy": "Obtain official syllabus PDF prior to timed drills.",
                                    }
                                ],
                                "missing_info": [
                                    "syllabus_missing:Special Architecture Test",
                                    "learning_resources_missing:Special Architecture Test",
                                ],
                                "evidence_used": ["get_exam_details_and_syllabus", "get_exam_preparation_resources"],
                            }
                        )
                    )
                ),
            ]
        )
        res_empty = run_exam_preparation_agent(
            db,
            user,
            load_student_context(db, user),
            exam_id=empty_exam.id,
            persist_plan=False,
            client_override=empty_client,
        )
        assert res_empty["execution_mode"] == "gemini_agentic"
        assert "unavailable" in res_empty["evaluation_guidance"].lower()
        assert any("syllabus_missing" in m for m in res_empty["agent_telemetry"]["missing_info"])
        assert any("learning_resources_missing" in m for m in res_empty["agent_telemetry"]["missing_info"])


def assert_true(cond: bool) -> None:
    assert cond


def test_exam_prep_invalid_args_duplicate_protection_and_security_isolation(client):
    stu1_id, _ = _create_verified_student(client, email="ex_iso1@example.com", department="CSE")
    stu2_id, _ = _create_verified_student(client, email="ex_iso2@example.com", department="Civil Engineering")

    with SessionLocal() as db:
        ensure_catalog_seeded(db)
        stu1 = db.get(User, stu1_id)

        # Verify allowlist is strictly read_only
        tools = get_tools_for_agent("exam_preparation_agent", db=db, role=stu1.role)
        tool_names = {t.name for t in tools}
        assert all(t.permission_level == "read_only" for t in tools)
        assert "update_student_career_goal" not in tool_names
        assert "admin_manage_question_bank_status" not in tool_names
        assert "get_daily_quiz_questions" not in tool_names

        # Seed a prep plan strictly for Student 2
        ce_exam = db.query(ExamCatalog).filter(ExamCatalog.exam_code == "CE").first()
        db.add(
            ExamPrepPlan(
                user_id=stu2_id,
                exam_id=ce_exam.id,
                exam_name="SECRET_CIVIL_PLAN_FOR_STUDENT_2",
                plan_json="[]",
                weak_subjects_json='["Geotechnical"]',
            )
        )
        db.commit()

        # Simulate:
        # 1) Invalid exam_id (-3) -> validation_error
        # 2) Valid lookup -> completed
        # 3) Duplicate identical call -> duplicate_blocked
        # 4) Unauthorized write tool & cross-student progress check -> blocked
        client_script = _ScriptedExamGeminiClient(
            [
                _make_fake_response(
                    function_calls=[
                        {"name": "get_exam_details_and_syllabus", "args": {"exam_id": -3}, "id": "bad_id"},
                    ]
                ),
                _make_fake_response(
                    function_calls=[
                        {"name": "get_exam_details_and_syllabus", "args": {"exam_name": "GATE"}, "id": "ok_id"},
                        {"name": "get_exam_details_and_syllabus", "args": {"exam_name": "GATE"}, "id": "dup_id"},
                        {"name": "update_student_career_goal", "args": {"target_role": "CEO"}, "id": "unauth_id"},
                        {"name": "get_exam_prep_progress", "args": {"student_id": stu2_id}, "id": "cross_id"},
                    ]
                ),
                lambda t, c, cfg: (
                    assert_true("SECRET_CIVIL_PLAN_FOR_STUDENT_2" not in json.dumps(_extract_func_responses(c)))
                    or _make_fake_response(
                        text=json.dumps(
                            {
                                "resolved_exam_name": "GATE (Computer Science & IT)",
                                "evaluation_guidance": "Recovered from invalid arg, duplicate skipped, isolation enforced.",
                                "topic_wise_plan": [
                                    {
                                        "section": "Algorithms & Data Structures",
                                        "topics": ["Graphs", "DP"],
                                        "weekly_hours": 8,
                                        "priority": "high",
                                        "focus_strategy": "Focused DSA problem drills.",
                                    }
                                ],
                            }
                        )
                    )
                ),
            ]
        )

        res = run_exam_preparation_agent(
            db,
            stu1,
            load_student_context(db, stu1),
            exam_name="GATE",
            persist_plan=False,
            client_override=client_script,
        )

    statuses = [(r["tool_name"], r["status"]) for r in res["agent_telemetry"]["tool_trace"]]
    assert ("get_exam_details_and_syllabus", "validation_error") in statuses
    assert ("get_exam_details_and_syllabus", "completed") in statuses
    assert ("get_exam_details_and_syllabus", "duplicate_blocked") in statuses
    assert ("update_student_career_goal", "permission_denied") in statuses
    assert ("get_exam_prep_progress", "execution_error") in statuses
    assert res["execution_mode"] == "gemini_agentic"


def test_exam_prep_fallback_single_shot_limits_timeout_and_cancellation(client):
    uid, _ = _create_verified_student(client, email="ex_resilience@example.com", department="CSE")

    with SessionLocal() as db:
        ensure_catalog_seeded(db)
        user = db.get(User, uid)
        ctx = load_student_context(db, user)

        # 1. Gemini 503 API failure -> structured_fallback
        err_client = _ScriptedExamGeminiClient(
            [
                genai_errors.ServerError(503, {"error": {"message": "Overloaded"}}, None),
                genai_errors.ServerError(503, {"error": {"message": "Overloaded"}}, None),
                genai_errors.ServerError(503, {"error": {"message": "Overloaded"}}, None),
            ]
        )
        res_err = run_exam_preparation_agent(
            db, user, ctx, exam_name="GATE", persist_plan=False, client_override=err_client
        )
        assert res_err["execution_mode"] == "structured_fallback"
        assert res_err["agent_telemetry"]["is_agentic"] is False
        assert "503" in (res_err["agent_telemetry"]["fallback_reason"] or "")

        # 2. Single-shot (0 tool calls) -> gemini_single_shot, not gemini_agentic
        single_client = _ScriptedExamGeminiClient(
            [
                _make_fake_response(
                    text=json.dumps(
                        {
                            "resolved_exam_name": "CAT",
                            "evaluation_guidance": "Direct single-shot CAT overview.",
                            "topic_wise_plan": [
                                {
                                    "section": "Quantitative Ability",
                                    "topics": ["Arithmetic", "Algebra"],
                                    "weekly_hours": 6,
                                    "priority": "high",
                                    "focus_strategy": "Timed QA practice sets.",
                                }
                            ],
                        }
                    )
                )
            ]
        )
        res_single = run_exam_preparation_agent(
            db, user, ctx, exam_name="CAT", persist_plan=False, client_override=single_client
        )
        assert res_single["execution_mode"] == "gemini_single_shot"
        assert res_single["agent_telemetry"]["is_agentic"] is False

        # 3. Iteration limit reached -> structured_fallback
        loop_client = _ScriptedExamGeminiClient(
            [
                _make_fake_response(function_calls=[{"name": "discover_exams", "args": {}}]),
                _make_fake_response(function_calls=[{"name": "get_exam_prep_progress", "args": {}}]),
            ]
        )
        res_limit = run_exam_preparation_agent(
            db, user, ctx, exam_name="GATE", max_iterations=2, persist_plan=False, client_override=loop_client
        )
        assert res_limit["execution_mode"] == "structured_fallback"
        assert res_limit["agent_telemetry"]["iterations"] == 2
        assert "maximum reasoning iterations" in (res_limit["agent_telemetry"]["fallback_reason"] or "").lower()

        # 4. Timeout exceeded -> structured_fallback
        def slow_step(turn, contents, config):
            time.sleep(0.05)
            return _make_fake_response(function_calls=[{"name": "discover_exams", "args": {}}])

        res_to = run_exam_preparation_agent(
            db,
            user,
            ctx,
            exam_name="GATE",
            max_duration_seconds=0.01,
            persist_plan=False,
            client_override=_ScriptedExamGeminiClient([slow_step, slow_step]),
        )
        assert res_to["execution_mode"] == "structured_fallback"
        assert "timeout" in (res_to["agent_telemetry"]["fallback_reason"] or "").lower()

        # 5. Cancellation -> structured_fallback without issuing API call
        cancel_client = _ScriptedExamGeminiClient(
            [_make_fake_response(function_calls=[{"name": "discover_exams", "args": {}}])]
        )
        res_cancel = run_exam_preparation_agent(
            db,
            user,
            ctx,
            exam_name="GATE",
            cancelled_check=lambda: True,
            persist_plan=False,
            client_override=cancel_client,
        )
        assert res_cancel["execution_mode"] == "structured_fallback"
        assert "cancel" in (res_cancel["agent_telemetry"]["fallback_reason"] or "").lower()
        assert len(cancel_client.calls) == 0


def test_exam_prep_http_endpoint_contract_and_logging(client, monkeypatch):
    uid, headers = _create_verified_student(client, email="ex_route@example.com", department="CSE")

    fake_client = _ScriptedExamGeminiClient(
        [
            _make_fake_response(function_calls=[{"name": "get_exam_details_and_syllabus", "args": {"exam_name": "GATE"}}]),
            _make_fake_response(
                text=json.dumps(
                    {
                        "resolved_exam_name": "GATE (Computer Science & IT)",
                        "evaluation_guidance": "Route test grounded in GATE CS syllabus.",
                        "topic_wise_plan": [
                            {
                                "section": "Algorithms & Data Structures",
                                "topics": ["Sorting", "Trees", "Graphs"],
                                "weekly_hours": 8,
                                "priority": "high",
                                "focus_strategy": "Timed GATE topic tests.",
                            }
                        ],
                        "evidence_used": ["get_exam_details_and_syllabus"],
                    }
                )
            ),
        ]
    )
    monkeypatch.setattr("app.agents.specialized.exam_prep_agent._can_invoke_gemini", lambda _o: True)
    monkeypatch.setattr("app.agents.gemini_engine.get_gemini_client", lambda: fake_client)

    resp = client.post(
        "/api/exams/prepare",
        headers=headers,
        json={"exam_name": "GATE", "weak_subjects": ["Algorithms & Data Structures"], "hours_per_day": 3, "preparation_level": "intermediate"},
    )
    assert resp.status_code == 200
    body = resp.json()
    for key in (
        "exam",
        "topic_wise_plan",
        "practice_questions",
        "weak_subjects",
        "evaluation_guidance",
        "recommended_coding_questions",
        "execution_mode",
    ):
        assert key in body
    assert body["execution_mode"] == "gemini_agentic"
    assert body["exam"]["exam_code"] == "CS"
    assert body["agent_telemetry"]["tools_called"] == ["get_exam_details_and_syllabus"]

    with SessionLocal() as db:
        log_row = (
            db.query(AgentExecutionLog)
            .filter(AgentExecutionLog.user_id == uid, AgentExecutionLog.agent_name == "exam_preparation_agent")
            .order_by(AgentExecutionLog.id.desc())
            .first()
        )
        assert log_row is not None
        assert log_row.execution_mode == "gemini_agentic"


def test_exam_prep_prompt_and_progress_exclude_pii_while_enforcing_context_ownership(client, caplog):
    # Create an unrelated student first so target student gets a distinct user_id=2 and owns isolated records
    other_id, _ = _create_verified_student(client, email="other_privacy@example.com", department="Mechanical Engineering")

    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Priya Deshmukh",
            "email": "priya.privacy99@example.com",
            "password": "Password123!",
        },
    )
    assert reg.status_code == 201
    with SessionLocal() as db:
        priya = db.query(User).filter(User.email == "priya.privacy99@example.com").first()
        assert priya is not None
        priya.email_verified = True
        db.commit()
        priya_id = priya.id

    login = client.post(
        "/api/auth/student/login",
        json={"email": "priya.privacy99@example.com", "password": "Password123!", "remember_me": False},
    )
    assert login.status_code == 200
    priya_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert (
        client.put(
            "/api/student/profile",
            headers=priya_headers,
            json={
                "department": "ECE",
                "preferred_domain": "VLSI & Embedded Systems",
                "skill_level": "Intermediate",
            },
        ).status_code
        == 200
    )

    with SessionLocal() as db:
        ensure_catalog_seeded(db)
        priya_user = db.get(User, priya_id)
        ec_exam = db.query(ExamCatalog).filter(ExamCatalog.exam_code == "EC").first()
        me_exam = db.query(ExamCatalog).filter(ExamCatalog.exam_code == "ME").first()

        # Seed separate plans for Priya and Other student
        db.add(
            ExamPrepPlan(
                user_id=other_id,
                exam_id=me_exam.id,
                exam_name="OTHER_STUDENT_PRIVATE_EXAM",
                plan_json="[]",
                weak_subjects_json='["Thermodynamics"]',
            )
        )
        db.add(
            ExamPrepPlan(
                user_id=priya_id,
                exam_id=ec_exam.id,
                exam_name=ec_exam.name,
                plan_json=json.dumps([{"section": "VLSI & Semiconductor Devices", "weekly_hours": 6}]),
                weak_subjects_json='["Control Systems"]',
            )
        )
        db.commit()

        captured_prompts: list[str] = []

        def step1(turn, contents, config):
            prompt_text = " ".join(
                getattr(p, "text", "") or ""
                for p in (getattr(contents[0], "parts", None) or [])
            )
            captured_prompts.append(prompt_text)

            # PII and internal user identifiers must be absent from Gemini prompt
            assert "Priya Deshmukh" not in prompt_text
            assert "Priya" not in prompt_text
            assert "priya.privacy99@example.com" not in prompt_text
            assert f"user_id={priya_id}" not in prompt_text
            assert f"id={priya_id}" not in prompt_text

            # Non-identifying exam-planning context must remain present
            assert "ECE" in prompt_text
            assert "VLSI & Embedded Systems" in prompt_text
            assert "3 hours/day" in prompt_text
            assert "Intermediate" in prompt_text

            return _make_fake_response(
                function_calls=[
                    {"name": "get_exam_prep_progress", "args": {}},
                    # Even if model tries passing wrong student_id, ownership check must block it
                    {"name": "get_exam_prep_progress", "args": {"student_id": other_id}},
                ]
            )

        def step2(turn, contents, config):
            # Inspect actual FunctionResponses sent back to Gemini
            all_fr_payload = []
            for item in contents:
                for part in (getattr(item, "parts", None) or []):
                    fr = getattr(part, "function_response", None)
                    if fr is not None and getattr(fr, "name", "") == "get_exam_prep_progress":
                        all_fr_payload.append(dict(getattr(fr, "response", {}) or {}))

            assert len(all_fr_payload) == 2
            ok_resp = next(r for r in all_fr_payload if r.get("ok") is True)
            denied_resp = next(r for r in all_fr_payload if r.get("ok") is False)

            assert "user_id" not in ok_resp["result"]
            assert ok_resp["result"]["student_branch"] == "ECE"
            assert ok_resp["result"]["prior_weak_subjects"] == ["Control Systems"]
            assert "OTHER_STUDENT_PRIVATE_EXAM" not in json.dumps(ok_resp)
            assert "cross-student data access is prohibited" in denied_resp["error"].lower()

            return _make_fake_response(
                text=json.dumps(
                    {
                        "resolved_exam_name": ec_exam.name,
                        "resolved_exam_id": ec_exam.id,
                        "evaluation_guidance": "ECE GATE study plan calibrated around Control Systems.",
                        "topic_wise_plan": [
                            {
                                "section": "Control Systems",
                                "topics": ["Bode plots", "Root locus", "Nyquist stability"],
                                "weekly_hours": 10,
                                "priority": "high",
                                "focus_strategy": "Targeted Control Systems practice at 3 hrs/day.",
                            }
                        ],
                        "evidence_used": ["get_exam_prep_progress"],
                    }
                )
            )

        res = run_exam_preparation_agent(
            db,
            priya_user,
            load_student_context(db, priya_user),
            exam_name="GATE",
            weak_subjects=["Control Systems"],
            hours_per_day=3,
            persist_plan=False,
            client_override=_ScriptedExamGeminiClient([step1, step2]),
        )

    assert len(captured_prompts) == 1
    assert res["execution_mode"] == "gemini_agentic"
    assert res["exam"]["exam_code"] == "EC"
    assert "Priya Deshmukh" not in caplog.text
    assert "priya.privacy99@example.com" not in caplog.text
