"""Independent unit & security tests for all CareerPilot reusable agent tool modules and registry."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.agents.gemini_engine import GeminiExecutionContext, run_gemini_function_calling
from app.agents.tools import (
    AGENT_TOOL_ALLOWLISTS,
    get_all_tool_specs,
    get_tools_for_agent,
    list_tool_metadata,
)
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.admin_audit import AdminAuditLog
from app.models.assessment import AssessmentQuestion
from app.models.user import User


def _register_and_profile(
    client,
    *,
    email: str,
    department: str,
    target_job_role: str,
    technical_skills: str,
) -> tuple[int, dict[str, str]]:
    reg = client.post(
        "/api/auth/student/register",
        json={
            "full_name": f"Student {email.split('@')[0]}",
            "email": email,
            "phone_number": "9876543210",
            "password": "Password@123",
            "confirm_password": "Password@123",
            "college_name": "CareerPilot Tech",
            "university": "State University",
            "degree": "B.Tech",
            "department": department,
            "academic_year": "4th Year",
            "graduation_year": 2027,
            "cgpa": 8.5,
        },
    )
    assert reg.status_code in (200, 201), reg.text
    login = client.post(
        "/api/auth/student/login",
        json={"email": email, "password": "Password@123", "remember_me": False},
    )
    assert login.status_code == 200, login.text
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    upd = client.put(
        "/api/student/profile",
        headers=headers,
        json={
            "department": department,
            "target_job_role": target_job_role,
            "technical_skills": technical_skills,
        },
    )
    assert upd.status_code == 200, upd.text
    with SessionLocal() as db:
        u = db.query(User).filter(User.email == email).first()
        return u.id, headers


def _create_admin_user() -> int:
    with SessionLocal() as db:
        adm = db.query(User).filter(User.email == "tools_admin@careerpilot.edu").first()
        if not adm:
            adm = User(
                full_name="Tools Admin",
                email="tools_admin@careerpilot.edu",
                password_hash=hash_password("AdminPass@123"),
                role="admin",
                admin_role="assessment_manager",
                is_active=True,
                email_verified=True,
            )
            db.add(adm)
            db.commit()
            db.refresh(adm)
        return adm.id


def _fake_resp(function_calls=None, text=None):
    parts = []
    fc_objs = []
    for idx, fc in enumerate(function_calls or []):
        ns = SimpleNamespace(name=fc["name"], args=fc.get("args", {}), id=fc.get("id", f"fc_{idx}"))
        fc_objs.append(ns)
        parts.append(SimpleNamespace(function_call=ns, text=None))
    if text:
        parts.append(SimpleNamespace(function_call=None, text=text))
    return SimpleNamespace(
        text=text,
        function_calls=fc_objs or None,
        candidates=[SimpleNamespace(content=SimpleNamespace(role="model", parts=parts))],
        usage_metadata=SimpleNamespace(prompt_token_count=10, candidates_token_count=5, total_token_count=15),
    )


class _ScriptClient:
    def __init__(self, steps):
        self._steps = list(steps)
        self.models = self

    def generate_content(self, *, model, contents, config):
        return self._steps.pop(0)


def test_registry_allowlists_and_least_privilege_boundaries(client):
    with SessionLocal() as db:
        catalog = get_all_tool_specs(db)
        assert len(catalog) >= 28
        meta = list_tool_metadata(db)
        assert len(meta) == len(catalog)

        # Ensure dangerous operations are never registered
        forbidden_names = {"execute_sql", "read_file", "run_python_eval", "delete_all_students"}
        assert forbidden_names.isdisjoint(set(catalog.keys()))

        # Ensure every agent allowlist resolves cleanly and excludes admin-only tools for students
        for agent_name in AGENT_TOOL_ALLOWLISTS:
            if agent_name == "admin_governance":
                student_tools = get_tools_for_agent(agent_name, db=db, role="student")
                assert student_tools == []
                admin_tools = get_tools_for_agent(agent_name, db=db, role="admin")
                assert len(admin_tools) == 1
            else:
                tools = get_tools_for_agent(agent_name, db=db, role="student")
                assert len(tools) >= 4
                assert all(t.permission_level != "admin_only" for t in tools)


def test_profile_and_career_skill_tools_isolation_and_approval(client):
    stu1_id, _ = _register_and_profile(
        client,
        email="tools_cse@careerpilot.edu",
        department="CSE",
        target_job_role="Java Developer",
        technical_skills="Java, SQL",
    )
    stu2_id, _ = _register_and_profile(
        client,
        email="tools_ce@careerpilot.edu",
        department="Civil Engineering",
        target_job_role="Site Engineer",
        technical_skills="AutoCAD, Surveying",
    )

    with SessionLocal() as db:
        tools = get_all_tool_specs(db)
        ctx1 = GeminiExecutionContext(user_id=stu1_id, role="student")

        # Valid student profile / academic / goals / skills / preferences reads
        prof = tools["get_authenticated_student_profile"].handler(
            tools["get_authenticated_student_profile"].input_schema(), ctx1
        )
        assert prof["user_id"] == stu1_id
        assert prof["normalized_branch"] == "CSE"
        assert prof["programming_required"] is True

        acad = tools["get_student_academic_details"].handler(
            tools["get_student_academic_details"].input_schema(), ctx1
        )
        assert acad["normalized_branch"] == "CSE"

        goals = tools["get_student_career_goals"].handler(
            tools["get_student_career_goals"].input_schema(), ctx1
        )
        assert goals["profile_target_job_role"] == "Java Developer"

        sk = tools["get_student_skills"].handler(tools["get_student_skills"].input_schema(), ctx1)
        assert any(s["name"].lower() == "java" for s in sk["recorded_skills"])

        pref = tools["get_student_learning_preferences"].handler(
            tools["get_student_learning_preferences"].input_schema(), ctx1
        )
        assert pref["preferred_branch"] == "CSE"

        # Cross-student access is strictly blocked
        with pytest.raises(PermissionError, match="Cross-student"):
            tools["get_authenticated_student_profile"].handler(
                tools["get_authenticated_student_profile"].input_schema(student_id=stu2_id),
                ctx1,
            )

        # Career & skill tools + honest missing-role handling
        gaps = tools["identify_skill_gaps"].handler(
            tools["identify_skill_gaps"].input_schema(target_role="Java Developer"),
            ctx1,
        )
        assert gaps["found"] is True
        assert "Spring Boot" in gaps["missing_skills"]

        unknown = tools["identify_skill_gaps"].handler(
            tools["identify_skill_gaps"].input_schema(target_role="Nonexistent Astronaut Role XYZ"),
            ctx1,
        )
        assert unknown["found"] is False

        req_skills = tools["get_career_required_skills"].handler(
            tools["get_career_required_skills"].input_schema(role_title="Java Developer"),
            ctx1,
        )
        assert req_skills["found"] is True

        sk_det = tools["get_skill_details"].handler(
            tools["get_skill_details"].input_schema(skill_name="Java"),
            ctx1,
        )
        assert sk_det["found"] is True

        cmp_res = tools["compare_student_skills"].handler(
            tools["compare_student_skills"].input_schema(target_role="Python Developer"),
            ctx1,
        )
        assert cmp_res["found"] is True

        career_res = tools["get_relevant_career_resources"].handler(
            tools["get_relevant_career_resources"].input_schema(role_title="Java Developer"),
            ctx1,
        )
        assert all(r["is_verified"] for r in career_res["resources"])

        # Level 2 confirmation required before changing saved career goal
        job_tools = get_tools_for_agent("job_preparation_agent", db=db, role="student")
        paused = run_gemini_function_calling(
            system_instruction="Update goal.",
            user_prompt="Switch me to Python Developer.",
            tools=job_tools,
            context=GeminiExecutionContext(user_id=stu1_id, role="student"),
            client_override=_ScriptClient(
                [_fake_resp(function_calls=[{"name": "update_student_career_goal", "args": {"target_role": "Python Developer"}}])]
            ),
        )
        assert paused.execution_mode == "approval_required"
        assert paused.pending_approval["tool_name"] == "update_student_career_goal"

        # Approved execution updates saved profile role cleanly
        approved = run_gemini_function_calling(
            system_instruction="Update goal.",
            user_prompt="Switch me to Python Developer.",
            tools=job_tools,
            context=GeminiExecutionContext(
                user_id=stu1_id,
                role="student",
                approved_actions={"update_student_career_goal"},
            ),
            client_override=_ScriptClient(
                [
                    _fake_resp(function_calls=[{"name": "update_student_career_goal", "args": {"target_role": "Python Developer"}}]),
                    _fake_resp(text="Career goal updated to Python Developer."),
                ]
            ),
        )
        assert approved.ok is True
        assert approved.execution_mode == "gemini_agentic"


def test_assessment_quiz_and_admin_governance_tools(client):
    ce_id, _ = _register_and_profile(
        client,
        email="tools_ce_assess@careerpilot.edu",
        department="Civil Engineering",
        target_job_role="Site Engineer",
        technical_skills="Concrete Technology, Surveying",
    )
    other_id, _ = _register_and_profile(
        client,
        email="tools_other_assess@careerpilot.edu",
        department="CSE",
        target_job_role="Java Developer",
        technical_skills="Java",
    )
    admin_id = _create_admin_user()

    with SessionLocal() as db:
        tools = get_all_tool_specs(db)
        ce_ctx = GeminiExecutionContext(user_id=ce_id, role="student")
        other_ctx = GeminiExecutionContext(user_id=other_id, role="student")

        # Practical generation respects non-programming branch & hides answers
        pkg = tools["generate_practical_assessment"].handler(
            tools["generate_practical_assessment"].input_schema(difficulty="intermediate", question_count=3),
            ce_ctx,
        )
        assert pkg["programming_required"] is False
        assert pkg["recommended_coding_questions"] == []
        assert len(pkg["questions"]) == 3
        for q in pkg["questions"]:
            assert "correct_answer" not in q
            assert "expected_numeric" not in q
            assert "rubric_json" not in q

        # Evaluate submission via tool
        ans_payload = [
            {"question_id": q["id"], "answer": "50.0" if q["answer_format"] == "numerical" else "Use compaction vibration and grouting."}
            for q in pkg["questions"]
        ]
        ev = tools["evaluate_assessment_submission"].handler(
            tools["evaluate_assessment_submission"].input_schema(
                assessment_id=pkg["assessment_id"],
                answers=ans_payload,
                time_taken_seconds=45,
            ),
            ce_ctx,
        )
        assert ev["total_questions"] == 3

        # Attempt ownership isolation
        atts = tools["get_previous_assessment_attempts"].handler(
            tools["get_previous_assessment_attempts"].input_schema(),
            ce_ctx,
        )
        assert len(atts["attempts"]) >= 1
        ce_attempt_id = atts["attempts"][0]["id"]

        with pytest.raises(PermissionError, match="another student"):
            tools["get_previous_assessment_attempts"].handler(
                tools["get_previous_assessment_attempts"].input_schema(attempt_id=ce_attempt_id),
                other_ctx,
            )
        with pytest.raises(LookupError):
            tools["get_previous_assessment_attempts"].handler(
                tools["get_previous_assessment_attempts"].input_schema(attempt_id=999999),
                ce_ctx,
            )

        # Daily quiz tool hides answers
        quiz_pkg = tools["get_daily_quiz_questions"].handler(
            tools["get_daily_quiz_questions"].input_schema(category="common", subject="Quantitative Aptitude", question_count=4),
            ce_ctx,
        )
        assert len(quiz_pkg["questions"]) == 4
        assert all("correct_answer" not in q for q in quiz_pkg["questions"])

        # Admin-only question-bank governance tool: blocked for students, allowed for admin
        bank_q = db.query(AssessmentQuestion).filter(AssessmentQuestion.is_bank_item.is_(True)).first()
        assert bank_q is not None

        with pytest.raises(PermissionError):
            tools["admin_manage_question_bank_status"].handler(
                tools["admin_manage_question_bank_status"].input_schema(
                    question_id=bank_q.id, verification_status="pending_review", is_active=False
                ),
                ce_ctx,
            )

        # Even if passed directly into engine with student role, engine blocks admin_only tool cleanly
        denied_run = run_gemini_function_calling(
            system_instruction="Gov",
            user_prompt="Unpublish",
            tools=[tools["admin_manage_question_bank_status"]],
            context=ce_ctx,
            client_override=_ScriptClient(
                [
                    _fake_resp(
                        function_calls=[
                            {"name": "admin_manage_question_bank_status", "args": {"question_id": bank_q.id, "verification_status": "verified", "is_active": False}}
                        ]
                    ),
                    _fake_resp(text="Denied."),
                ]
            ),
        )
        assert denied_run.tool_trace[0].status == "permission_denied"

        adm_ctx = GeminiExecutionContext(user_id=admin_id, role="admin", admin_role="assessment_manager")
        adm_res = tools["admin_manage_question_bank_status"].handler(
            tools["admin_manage_question_bank_status"].input_schema(
                question_id=bank_q.id, verification_status="verified", is_active=True
            ),
            adm_ctx,
        )
        assert adm_res["verification_status"] == "verified"
        audit_row = (
            db.query(AdminAuditLog)
            .filter(AdminAuditLog.actor_id == admin_id, AdminAuditLog.action == "verify_practical_question_tool")
            .first()
        )
        assert audit_row is not None


def test_roadmap_progress_and_resource_tools_and_ownership(client):
    eee_id, _ = _register_and_profile(
        client,
        email="tools_eee_rm@careerpilot.edu",
        department="EEE",
        target_job_role="Electrical Design Engineer",
        technical_skills="Power Systems, Circuit Analysis",
    )
    other_id, _ = _register_and_profile(
        client,
        email="tools_other_rm@careerpilot.edu",
        department="ME",
        target_job_role="Mechanical Design Engineer",
        technical_skills="SolidWorks",
    )

    with SessionLocal() as db:
        tools = get_all_tool_specs(db)
        eee_ctx = GeminiExecutionContext(user_id=eee_id, role="student")
        other_ctx = GeminiExecutionContext(user_id=other_id, role="student")

        # Existing roadmap read + cross-student roadmap block
        rms = tools["get_existing_roadmap"].handler(tools["get_existing_roadmap"].input_schema(), eee_ctx)
        assert rms["found"] is True
        eee_rm_id = rms["roadmaps"][0]["id"]

        with pytest.raises(PermissionError, match="another student"):
            tools["get_existing_roadmap"].handler(
                tools["get_existing_roadmap"].input_schema(roadmap_id=eee_rm_id),
                other_ctx,
            )
        with pytest.raises(LookupError):
            tools["get_existing_roadmap"].handler(
                tools["get_existing_roadmap"].input_schema(roadmap_id=999999),
                eee_ctx,
            )

        prog_rm = tools["get_roadmap_progress"].handler(tools["get_roadmap_progress"].input_schema(), eee_ctx)
        assert prog_rm["found"] is True

        adj = tools["suggest_roadmap_adjustments"].handler(
            tools["suggest_roadmap_adjustments"].input_schema(), eee_ctx
        )
        assert adj["has_roadmap"] is True and len(adj["suggestions"]) >= 1

        # Level 2 approval gate on generate_learning_roadmap
        rm_tools = get_tools_for_agent("roadmap_generation_agent", db=db, role="student")
        paused_rm = run_gemini_function_calling(
            system_instruction="Roadmap",
            user_prompt="Create a Python roadmap.",
            tools=rm_tools,
            context=eee_ctx,
            client_override=_ScriptClient(
                [_fake_resp(function_calls=[{"name": "generate_learning_roadmap", "args": {"roadmap_type": "skill_development", "target": "Python"}}])]
            ),
        )
        assert paused_rm.execution_mode == "approval_required"
        assert paused_rm.pending_approval["tool_name"] == "generate_learning_roadmap"

        # Progress tools
        p_all = tools["get_student_progress"].handler(tools["get_student_progress"].input_schema(), eee_ctx)
        assert p_all["summary"]["user_id"] == eee_id
        assert tools["get_skill_development_history"].handler(tools["get_skill_development_history"].input_schema(), eee_ctx)["total_modules"] >= 0
        assert "quiz_analytics" in tools["get_quiz_performance"].handler(tools["get_quiz_performance"].input_schema(), eee_ctx)
        assert "practical_analytics" in tools["get_assessment_performance_summary"].handler(tools["get_assessment_performance_summary"].input_schema(), eee_ctx)
        assert "overall_progress_percent" in tools["calculate_learning_progress"].handler(tools["calculate_learning_progress"].input_schema(), eee_ctx)["summary"]

        # Resource tools (only verified DB resources, EEE branch GATE exam EE)
        search_res = tools["search_learning_resources"].handler(
            tools["search_learning_resources"].input_schema(branch_code="EEE"),
            eee_ctx,
        )
        assert all(r["is_verified"] for r in search_res["resources"])

        exam_res = tools["get_exam_preparation_resources"].handler(
            tools["get_exam_preparation_resources"].input_schema(exam_name="GATE"),
            eee_ctx,
        )
        assert exam_res["student_branch"] == "EEE"
        assert exam_res["recommended_gate_paper"]["exam_code"] == "EE"

        branch_res = tools["get_branch_specific_resources"].handler(
            tools["get_branch_specific_resources"].input_schema(branch_code="EEE"),
            eee_ctx,
        )
        assert branch_res["student_branch"] == "EEE"
