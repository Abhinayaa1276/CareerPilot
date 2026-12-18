"""Comprehensive independent tests for Step 7: Gemini-powered Agentic Skill Development Agent."""
from __future__ import annotations

import json
import logging
from types import SimpleNamespace

from google.genai import errors as genai_errors
import pytest

from app.agents.gemini_engine import GeminiExecutionContext
from app.agents.specialized.skill_development_agent import run_skill_development_agent
from app.agents.student_context import ensure_catalog_seeded, load_student_context
from app.agents.tools.registry import AGENT_TOOL_ALLOWLISTS, get_tools_for_agent
from app.core.database import SessionLocal
from app.models.module2 import AgentExecutionLog, CareerGoal, SkillDevelopmentModule
from app.models.resource import LearningResource
from app.models.skill import Skill, StudentSkill
from app.models.skill_gap import SkillGap
from app.models.user import User


def _extract_func_responses(contents: list) -> dict[str, dict]:
    """Extract {tool_name: unwrapped_response_dict} passed back to Gemini across turns."""
    found: dict[str, dict] = {}
    for item in contents:
        for part in (getattr(item, "parts", None) or []):
            fr = getattr(part, "function_response", None)
            if fr is not None:
                raw = dict(getattr(fr, "response", {}) or {})
                found[getattr(fr, "name", "")] = dict(raw.get("result", raw)) if isinstance(raw.get("result"), dict) else raw
    return found


def _make_fake_response(
    *,
    text: str | None = None,
    function_calls: list[dict] | None = None,
    prompt_tokens: int = 34,
    candidates_tokens: int = 20,
):
    parts = []
    fc_objs = []
    for idx, fc in enumerate(function_calls or []):
        ns = SimpleNamespace(name=fc["name"], args=fc.get("args", {}), id=fc.get("id", f"sd_fc_{idx}"))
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


class _ScriptedSkillDevGeminiClient:
    """Fake google.genai.Client scripting multi-step tool reasoning and verification."""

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
    full_name: str = "Skill Learner",
    email: str,
    department: str | None = None,
    target_job_role: str | None = None,
    technical_skills: str | None = None,
    skill_level: str | None = None,
) -> tuple[int, dict[str, str]]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": full_name, "email": email, "password": "Password123!"},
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
            "target_job_role": target_job_role,
            "technical_skills": technical_skills,
            "skill_level": skill_level,
        }.items()
        if v is not None
    }
    if profile_payload:
        upd = client.put("/api/student/profile", headers=headers, json=profile_payload)
        assert upd.status_code == 200
    return uid, headers


def _sample_gemini_plan(
    *,
    skill_name: str = "Python",
    current_proficiency: int = 2,
    required_proficiency: int = 4,
    verified_titles: list[str] | None = None,
    missing_info: list[str] | None = None,
    evidence: list[str] | None = None,
) -> str:
    return json.dumps(
        {
            "strategy_summary": (
                f"Personalized {skill_name} skill plan elevating proficiency from "
                f"{current_proficiency}/5 toward {required_proficiency}/5 using verified resources."
            ),
            "current_proficiency": current_proficiency,
            "required_proficiency": required_proficiency,
            "priority_skills": [
                {"skill_name": skill_name, "priority": "high", "reason": "Core required competency for target role"}
            ],
            "topics": [
                {
                    "topic_title": f"{skill_name} Foundations & Idioms",
                    "learning_objectives": [
                        f"Apply core idioms and structured control flow in {skill_name}.",
                        "Eliminate anti-patterns during routine problem solving.",
                    ],
                    "practice_exercise": f"Complete 4 boundary-validated coding drills in {skill_name}.",
                    "estimated_hours": 6,
                    "resource_titles": verified_titles or [],
                },
                {
                    "topic_title": f"{skill_name} Data Handling & Modularity",
                    "learning_objectives": [
                        f"Decompose reusable modules and typed interfaces in {skill_name}.",
                        "Validate collection transformations cleanly.",
                    ],
                    "practice_exercise": f"Refactor helper functions with automated unit assertions in {skill_name}.",
                    "estimated_hours": 6,
                    "resource_titles": verified_titles or [],
                },
                {
                    "topic_title": f"{skill_name} Error Handling & Debugging Mastery",
                    "learning_objectives": [
                        "Diagnose edge-case failures deterministically.",
                        "Verify runtime invariants using structured checks.",
                    ],
                    "practice_exercise": f"Write and pass 6 fault-injection drills in {skill_name}.",
                    "estimated_hours": 6,
                    "resource_titles": verified_titles or [],
                },
            ],
            "estimated_duration": "3 weeks (~6 hrs/week)",
            "weekly_schedule": [
                {
                    "week": 1,
                    "focus_topics": [f"{skill_name} Foundations & Idioms"],
                    "planned_hours": 6,
                    "milestone": "Pass foundational syntax drills.",
                },
                {
                    "week": 2,
                    "focus_topics": [f"{skill_name} Data Handling & Modularity"],
                    "planned_hours": 6,
                    "milestone": "Complete modularization and typing checks.",
                },
            ],
            "expected_outcomes": [f"Demonstrate reliable {skill_name} problem solving at level {required_proficiency}/5."],
            "evaluation_criteria": ["Pass all boundary unit drills cleanly."],
            "gaps_addressed": [skill_name],
            "verified_resource_titles": verified_titles or [],
            "missing_info": missing_info or [],
            "evidence_used": evidence
            or [
                "get_skill_learning_context",
                "get_student_skills",
                "identify_skill_gaps",
                "search_skill_learning_resources",
                "evaluate_learning_plan_coverage",
            ],
        }
    )


def test_skill_dev_multi_step_tool_calling_and_result_inspection(client, caplog):
    uid, _ = _create_verified_student(
        client,
        full_name="Aarav Sharma",
        email="sd_cse@example.com",
        department="Computer Science and Engineering",
        target_job_role="Python Developer",
        technical_skills="Python: Beginner, SQL: Beginner",
        skill_level="Beginner",
    )

    def _step2(step_idx, contents, config):
        seen = _extract_func_responses(contents)
        assert "get_skill_learning_context" in seen
        assert seen["get_skill_learning_context"]["normalized_branch"] == "CSE"
        assert "get_student_skills" in seen
        return _make_fake_response(
            function_calls=[
                {"name": "identify_skill_gaps", "args": {"target_role": "Python Developer"}},
                {"name": "search_skill_learning_resources", "args": {"skill_name": "Python", "verified_only": True}},
            ]
        )

    def _step3(step_idx, contents, config):
        seen = _extract_func_responses(contents)
        assert "identify_skill_gaps" in seen and seen["identify_skill_gaps"]["found"] is True
        assert "search_skill_learning_resources" in seen
        assert seen["search_skill_learning_resources"]["verified_only"] is True
        return _make_fake_response(
            function_calls=[
                {
                    "name": "evaluate_learning_plan_coverage",
                    "args": {
                        "skill_name": "Python",
                        "planned_topics": [
                            "Python Foundations & Idioms",
                            "Python Data Handling & Modularity",
                            "Python Error Handling & Debugging Mastery",
                        ],
                        "target_role": "Python Developer",
                        "level": "beginner",
                        "hours_per_week": 6,
                    },
                }
            ]
        )

    def _step4(step_idx, contents, config):
        seen = _extract_func_responses(contents)
        assert "evaluate_learning_plan_coverage" in seen
        assert seen["evaluate_learning_plan_coverage"]["covers_minimum_topics"] is True
        res_items = seen["search_skill_learning_resources"]["resources"]
        titles = [r["title"] for r in res_items[:2]]
        return _make_fake_response(text=_sample_gemini_plan(skill_name="Python", verified_titles=titles))

    fake_client = _ScriptedSkillDevGeminiClient(
        [
            _make_fake_response(
                function_calls=[
                    {"name": "get_skill_learning_context", "args": {}},
                    {"name": "get_student_skills", "args": {}},
                ]
            ),
            _step2,
            _step3,
            _step4,
        ]
    )

    with SessionLocal() as db, caplog.at_level(logging.INFO):
        user = db.get(User, uid)
        student_ctx = load_student_context(db, user)
        result = run_skill_development_agent(
            db,
            user,
            student_ctx,
            skill_name="Python",
            level="beginner",
            hours_per_week=6,
            target_role="Python Developer",
            client_override=fake_client,
        )

    assert len(fake_client.calls) == 4
    assert result["execution_mode"] == "gemini_agentic"
    assert result["agent_telemetry"]["is_agentic"] is True
    assert result["agent_telemetry"]["iterations"] == 4
    assert result["agent_telemetry"]["tool_calls_count"] == 5
    assert result["total_count"] == 3
    assert result["learning_strategy"]["strategy_summary"]
    assert "Aarav Sharma" not in caplog.text
    assert "sd_cse@example.com" not in caplog.text


def test_skill_dev_plan_revision_after_coverage_evaluation(client):
    uid, _ = _create_verified_student(
        client,
        email="sd_revise@example.com",
        department="CSE",
        target_job_role="Python Developer",
        technical_skills="Python: Beginner",
    )

    def _step2(step_idx, contents, config):
        seen = _extract_func_responses(contents)
        cov = seen["evaluate_learning_plan_coverage"]
        # First draft had <3 topics -> coverage evaluator reports revision_needed=True
        assert cov["revision_needed"] is True
        assert any("fewer than 3" in reason for reason in cov["revision_reasons"])
        return _make_fake_response(
            function_calls=[
                {
                    "name": "evaluate_learning_plan_coverage",
                    "args": {
                        "skill_name": "Python",
                        "planned_topics": ["Topic 1", "Topic 2", "Topic 3"],
                        "target_role": "Python Developer",
                        "level": "beginner",
                        "hours_per_week": 6,
                    },
                }
            ]
        )

    def _step3(step_idx, contents, config):
        return _make_fake_response(text=_sample_gemini_plan(skill_name="Python"))

    fake_client = _ScriptedSkillDevGeminiClient(
        [
            _make_fake_response(
                function_calls=[
                    {
                        "name": "evaluate_learning_plan_coverage",
                        "args": {
                            "skill_name": "Python",
                            "planned_topics": ["Only One Topic"],
                            "target_role": "Python Developer",
                            "level": "beginner",
                            "hours_per_week": 6,
                        },
                    }
                ]
            ),
            _step2,
            _step3,
        ]
    )

    with SessionLocal() as db:
        user = db.get(User, uid)
        result = run_skill_development_agent(
            db,
            user,
            load_student_context(db, user),
            skill_name="Python",
            level="beginner",
            target_role="Python Developer",
            client_override=fake_client,
        )

    assert result["execution_mode"] == "gemini_agentic"
    assert result["agent_telemetry"]["tool_calls_count"] == 2
    assert len(result["modules"]) == 3


def test_skill_dev_unverified_and_invented_urls_excluded_and_missing_reported(client):
    uid, _ = _create_verified_student(
        client,
        email="sd_resources@example.com",
        department="ECE",
        technical_skills="Verilog: Beginner",
    )

    # Seed one unverified pending resource and one project-type resource; NO verified resource for QuantumDSP
    with SessionLocal() as db:
        ensure_catalog_seeded(db)
        sk = Skill(name="QuantumDSP", category="Signal Processing", description="Experimental DSP skill")
        db.add(sk)
        db.flush()
        db.add(
            LearningResource(
                skill_id=sk.id,
                title="Unverified Blog Note on QuantumDSP",
                description="Pending review",
                provider="RandomBlog",
                url="https://unverified.example.com/qお",
                resource_type="article",
                difficulty="beginner",
                topic="QuantumDSP",
                related_branch="ECE",
                is_verified=False,
                verification_status="pending",
            )
        )
        db.add(
            LearningResource(
                skill_id=sk.id,
                title="QuantumDSP Mini Project Showcase",
                description="Project item must be excluded",
                provider="Catalog",
                url="https://project.example.com/qdsp",
                resource_type="project",
                difficulty="beginner",
                topic="QuantumDSP",
                related_branch="ECE",
                is_verified=True,
                verification_status="verified",
            )
        )
        db.commit()

    def _step2(step_idx, contents, config):
        seen = _extract_func_responses(contents)
        sr = seen["search_skill_learning_resources"]
        assert sr["verified_count"] == 0
        assert sr["unverified_count"] >= 1
        assert sr["missing_verified_resources"] is True
        # Ensure project-type item and unverified URL were never returned in verified_only=True
        assert sr["resources"] == []
        return _make_fake_response(
            text=_sample_gemini_plan(
                skill_name="QuantumDSP",
                current_proficiency=5,  # Model tries to invent proficiency=5 (actual=0)
                verified_titles=["https://fake-invented-course.example.com"],
                missing_info=["missing_verified_resources:QuantumDSP"],
            )
        )

    fake_client = _ScriptedSkillDevGeminiClient(
        [
            _make_fake_response(
                function_calls=[
                    {
                        "name": "search_skill_learning_resources",
                        "args": {"skill_name": "QuantumDSP", "verified_only": True},
                    }
                ]
            ),
            _step2,
        ]
    )

    with SessionLocal() as db:
        user = db.get(User, uid)
        result = run_skill_development_agent(
            db,
            user,
            load_student_context(db, user),
            skill_name="QuantumDSP",
            level="beginner",
            client_override=fake_client,
        )

    assert result["execution_mode"] == "gemini_agentic"
    assert result["learning_strategy"]["verified_resources"] == []
    assert result["learning_strategy"]["current_proficiency"] == 0  # Authoritative SQLite value preserved
    assert "missing_verified_resources:QuantumDSP" in result["learning_strategy"]["missing_info"]
    assert "no verified catalog resources" in result["learning_strategy"]["strategy_summary"].lower()
    for mod in result["modules"]:
        assert mod["resources"] == []


def test_skill_dev_branch_specificity_ece_vs_cse_and_stored_gaps(client):
    uid_ece, _ = _create_verified_student(
        client,
        email="sd_ece@example.com",
        department="Electronics and Communication Engineering",
        target_job_role="Embedded Systems Engineer",
        technical_skills="Embedded C: Beginner",
    )

    with SessionLocal() as db:
        ensure_catalog_seeded(db)
        c_skill = db.query(Skill).filter(Skill.name.ilike("Embedded C")).first()
        if c_skill is None:
            c_skill = Skill(name="Embedded C", category="Embedded Systems")
            db.add(c_skill)
            db.flush()
        db.add(
            SkillGap(
                user_id=uid_ece,
                career_id=None,
                skill_id=c_skill.id,
                current_level=1,
                target_level=4,
                gap_score=3,
                priority="high",
                recommendation="Focus on volatile registers and ISR safety.",
            )
        )
        db.commit()

    def _step2(step_idx, contents, config):
        seen = _extract_func_responses(contents)
        assert seen["get_skill_learning_context"]["normalized_branch"] == "ECE"
        assert seen["get_stored_skill_gaps"]["found"] is True
        assert seen["get_stored_skill_gaps"]["gaps"][0]["skill_name"] == "Embedded C"
        return _make_fake_response(text=_sample_gemini_plan(skill_name="Embedded C"))

    fake_client = _ScriptedSkillDevGeminiClient(
        [
            _make_fake_response(
                function_calls=[
                    {"name": "get_skill_learning_context", "args": {}},
                    {"name": "get_stored_skill_gaps", "args": {"skill_name": "Embedded C"}},
                ]
            ),
            _step2,
        ]
    )

    with SessionLocal() as db:
        user = db.get(User, uid_ece)
        result = run_skill_development_agent(
            db,
            user,
            load_student_context(db, user),
            skill_name="Embedded C",
            level="beginner",
            client_override=fake_client,
        )

    assert result["agent_telemetry"]["student_branch"] == "ECE"
    assert result["learning_strategy"]["gaps_addressed"]


def test_skill_dev_privacy_zero_pii_in_prompts_and_tool_allowlist(client):
    assert "get_authenticated_student_profile" not in AGENT_TOOL_ALLOWLISTS["skill_development_agent"]

    uid, _ = _create_verified_student(
        client,
        full_name="Private Student Identity",
        email="private.pii@example.com",
        department="Information Technology",
    )

    def _step2(step_idx, contents, config):
        seen = _extract_func_responses(contents)
        serialized = json.dumps(seen)
        assert "Private Student Identity" not in serialized
        assert "private.pii@example.com" not in serialized
        assert "user_id" not in seen["get_skill_learning_context"]
        assert "user_id" not in seen["get_student_academic_details"]
        assert "user_id" not in seen["get_student_skills"]
        assert f"user_id={uid}" not in str(config.system_instruction)
        return _make_fake_response(text=_sample_gemini_plan(skill_name="SQL"))

    fake_client = _ScriptedSkillDevGeminiClient(
        [
            _make_fake_response(
                function_calls=[
                    {"name": "get_skill_learning_context", "args": {}},
                    {"name": "get_student_academic_details", "args": {}},
                    {"name": "get_student_skills", "args": {}},
                ]
            ),
            _step2,
        ]
    )

    with SessionLocal() as db:
        user = db.get(User, uid)
        result = run_skill_development_agent(
            db,
            user,
            load_student_context(db, user),
            skill_name="SQL",
            level="beginner",
            client_override=fake_client,
        )

    assert result["execution_mode"] == "gemini_agentic"
    for call in fake_client.calls:
        for item in call["contents"]:
            text_blob = str(item)
            assert "Private Student Identity" not in text_blob
            assert "private.pii@example.com" not in text_blob


def test_skill_dev_unauthorized_cross_student_and_invalid_args_blocked(client):
    uid1, _ = _create_verified_student(client, email="sd_s1@example.com")
    uid2, _ = _create_verified_student(client, email="sd_s2@example.com")

    with SessionLocal() as db:
        # 1. Tool allowlist never contains admin tools or profile-update mutation tools
        tools = {t.name: t for t in get_tools_for_agent("skill_development_agent", db=db, role="student")}
        assert "admin_manage_question_bank_status" not in tools
        assert "update_student_career_goal" not in tools
        assert "get_authenticated_student_profile" not in tools

        # 2. Cross-student access is rejected cleanly
        ctx1 = GeminiExecutionContext(user_id=uid1, role="student", execution_id="cross-test")
        for tool_name in ("get_skill_learning_context", "get_stored_skill_gaps", "get_student_skills"):
            with pytest.raises(PermissionError):
                tools[tool_name].handler(tools[tool_name].input_schema(student_id=uid2), ctx1)

        # 3. Gemini attempting unauthorized tool / invalid arguments gets recorded as error and falls back or recovers
        bad_client = _ScriptedSkillDevGeminiClient(
            [
                _make_fake_response(
                    function_calls=[
                        {"name": "admin_manage_question_bank_status", "args": {"question_id": 1}},
                        {"name": "evaluate_learning_plan_coverage", "args": {"skill_name": "Python", "hours_per_week": -5}},
                    ]
                ),
                _make_fake_response(text=_sample_gemini_plan(skill_name="Python")),
            ]
        )
        u1 = db.get(User, uid1)
        out = run_skill_development_agent(
            db,
            u1,
            load_student_context(db, u1),
            skill_name="Python",
            level="beginner",
            client_override=bad_client,
        )
        statuses = {item["tool_name"]: item["status"] for item in out["agent_telemetry"]["tool_trace"]}
        assert statuses["admin_manage_question_bank_status"] == "permission_denied"
        assert statuses["evaluate_learning_plan_coverage"] == "validation_error"
        # Zero valid tools executed -> not gemini_agentic!
        assert out["agent_telemetry"]["is_agentic"] is False
        assert out["execution_mode"] == "gemini_single_shot"


def test_skill_dev_missing_profile_study_hours_and_input_validation(client):
    uid, _ = _create_verified_student(client, email="sd_empty@example.com")

    with SessionLocal() as db:
        user = db.get(User, uid)
        with pytest.raises(ValueError):
            run_skill_development_agent(db, user, load_student_context(db, user), skill_name="   ", use_llm=False)
        with pytest.raises(ValueError):
            run_skill_development_agent(
                db, user, load_student_context(db, user), skill_name="Python", level="invalid_level", use_llm=False
            )

        res = run_skill_development_agent(
            db,
            user,
            load_student_context(db, user),
            skill_name="Python",
            level="beginner",
            hours_per_week=2,
            use_llm=False,
        )
    assert res["execution_mode"] == "structured_fallback"
    assert set(["department", "target_job_role", "recorded_skills"]).issubset(
        set(res["learning_strategy"]["missing_info"])
    )
    assert "2 hrs/week" in res["learning_strategy"]["estimated_duration"]


def test_skill_dev_api_failure_limits_cancellation_and_telemetry(client):
    uid, _ = _create_verified_student(client, email="sd_limits@example.com", department="CSE")

    with SessionLocal() as db:
        user = db.get(User, uid)
        ctx = load_student_context(db, user)

        # 1. API failure -> structured_fallback (provide enough errors for engine retries)
        err_client = _ScriptedSkillDevGeminiClient(
            [genai_errors.APIError(503, {"error": {"message": "busy"}}) for _ in range(5)]
        )
        r_err = run_skill_development_agent(
            db, user, ctx, skill_name="Python", level="beginner", persist_modules=False, client_override=err_client
        )
        assert r_err["execution_mode"] == "structured_fallback"
        assert r_err["agent_telemetry"]["is_agentic"] is False
        assert r_err["agent_telemetry"]["fallback_reason"]

        # 2. Max iterations exceeded -> structured_fallback
        loop_client = _ScriptedSkillDevGeminiClient(
            [
                _make_fake_response(function_calls=[{"name": "get_skill_learning_context", "args": {}}]),
                _make_fake_response(function_calls=[{"name": "get_student_skills", "args": {}}]),
            ]
        )
        r_lim = run_skill_development_agent(
            db,
            user,
            ctx,
            skill_name="Python",
            level="beginner",
            persist_modules=False,
            max_iterations=1,
            client_override=loop_client,
        )
        assert r_lim["execution_mode"] == "structured_fallback"
        assert r_lim["agent_telemetry"]["is_agentic"] is False
        assert "maximum reasoning iterations" in r_lim["agent_telemetry"]["fallback_reason"].lower()

        # 3. Cancelled check -> structured_fallback
        r_cancel = run_skill_development_agent(
            db,
            user,
            ctx,
            skill_name="Python",
            level="beginner",
            persist_modules=False,
            cancelled_check=lambda: True,
            client_override=_ScriptedSkillDevGeminiClient([_make_fake_response(text=_sample_gemini_plan())]),
        )
        assert r_cancel["execution_mode"] == "structured_fallback"
        assert r_cancel["agent_telemetry"]["is_agentic"] is False
        assert "cancelled" in r_cancel["agent_telemetry"]["fallback_reason"].lower()

        # Verify persist_modules=False wrote 0 rows
        assert db.query(SkillDevelopmentModule).filter(SkillDevelopmentModule.user_id == uid).count() == 0

        # 4. Single-shot (0 tools) -> gemini_single_shot
        single_client = _ScriptedSkillDevGeminiClient([_make_fake_response(text=_sample_gemini_plan(skill_name="Python"))])
        r_single = run_skill_development_agent(
            db, user, ctx, skill_name="Python", level="beginner", persist_modules=False, client_override=single_client
        )
        assert r_single["execution_mode"] == "gemini_single_shot"
        assert r_single["agent_telemetry"]["is_agentic"] is False


def test_skill_dev_api_compatibility_and_no_duplicate_persistence(client, monkeypatch):
    uid, headers = _create_verified_student(
        client,
        email="sd_api@example.com",
        department="CSE",
        target_job_role="Python Developer",
        technical_skills="Python: Beginner",
    )

    fake_client = _ScriptedSkillDevGeminiClient(
        [
            _make_fake_response(function_calls=[{"name": "get_skill_learning_context", "args": {}}]),
            _make_fake_response(text=_sample_gemini_plan(skill_name="Python")),
        ]
    )
    monkeypatch.setattr("app.agents.specialized.skill_development_agent._can_invoke_gemini", lambda override: True)
    monkeypatch.setattr(
        "app.agents.specialized.skill_development_agent.run_gemini_function_calling",
        lambda **kwargs: __import__("app.agents.gemini_engine", fromlist=["run_gemini_function_calling"]).run_gemini_function_calling(
            **{**kwargs, "client_override": fake_client}
        ),
    )

    res1 = client.post(
        "/api/skills/develop",
        headers=headers,
        json={"skill_name": "Python", "level": "beginner", "hours_per_week": 8},
    )
    assert res1.status_code == 200
    body1 = res1.json()
    assert body1["skill_name"] == "Python"
    assert body1["execution_mode"] == "gemini_agentic"
    assert body1["total_count"] == 3
    assert body1["learning_strategy"]["strategy_summary"]

    # Second call with same skill+level uses structured fallback or Gemini WITHOUT duplicating module/goal rows
    monkeypatch.setattr("app.agents.specialized.skill_development_agent._can_invoke_gemini", lambda override: False)
    res2 = client.post(
        "/api/skills/develop",
        headers=headers,
        json={"skill_name": "Python", "level": "beginner"},
    )
    assert res2.status_code == 200
    body2 = res2.json()
    assert body2["total_count"] == 3

    with SessionLocal() as db:
        mod_count = (
            db.query(SkillDevelopmentModule)
            .filter(SkillDevelopmentModule.user_id == uid, SkillDevelopmentModule.skill_name == "Python")
            .count()
        )
        goal_count = (
            db.query(CareerGoal)
            .filter(CareerGoal.user_id == uid, CareerGoal.goal_type == "skill_development")
            .count()
        )
        log_row = (
            db.query(AgentExecutionLog)
            .filter(AgentExecutionLog.user_id == uid, AgentExecutionLog.agent_name == "skill_development_agent")
            .order_by(AgentExecutionLog.id.desc())
            .first()
        )
        assert mod_count == 3
        assert goal_count == 1
        assert log_row is not None
        assert log_row.status == "completed"
