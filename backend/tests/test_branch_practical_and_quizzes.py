"""Comprehensive tests for Branch-Wise Practical Assessments and Daily Quizzes (Phases 2-12)."""
from __future__ import annotations

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.assessment import AssessmentQuestion
from app.models.module2 import QuizQuestion
from app.models.user import User


def _create_student_and_headers(
    client,
    *,
    email: str,
    department: str | None = None,
    target_job_role: str | None = None,
    career_goal: str | None = None,
    preferred_domain: str | None = None,
    technical_skills: str | None = None,
) -> dict[str, str]:
    if not department:
        # Basic account registration without academic branch or career goal (incomplete profile)
        reg = client.post(
            "/api/v1/auth/register",
            json={
                "full_name": f"Student {email.split('@')[0]}",
                "email": email,
                "password": "Password@123",
            },
        )
        assert reg.status_code in (200, 201), reg.text
        login = client.post(
            "/api/auth/student/login",
            json={"email": email, "password": "Password@123", "remember_me": False},
        )
        assert login.status_code == 200, login.text
        return {"Authorization": f"Bearer {login.json()['access_token']}"}

    reg = client.post(
        "/api/auth/student/register",
        json={
            "full_name": f"Student {email.split('@')[0]}",
            "email": email,
            "phone_number": "9876543210",
            "password": "Password@123",
            "confirm_password": "Password@123",
            "college_name": "CareerPilot Engineering College",
            "university": "Tech University",
            "degree": "B.Tech",
            "department": department,
            "academic_year": "4th Year",
            "graduation_year": 2027,
            "cgpa": 8.4,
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
            "department": department or "",
            "target_job_role": target_job_role or "",
            "career_goal": career_goal or "",
            "preferred_domain": preferred_domain or "",
            "technical_skills": technical_skills or "",
        },
    )
    assert upd.status_code == 200, upd.text
    return headers


def _create_admin_headers(client, email: str = "branch_admin@careerpilot.edu") -> dict[str, str]:
    with SessionLocal() as db:
        if not db.query(User).filter(User.email == email).first():
            db.add(
                User(
                    full_name="Branch Admin",
                    email=email,
                    password_hash=hash_password("AdminPass@123"),
                    role="admin",
                    admin_role="super_admin",
                    is_active=True,
                    email_verified=True,
                )
            )
            db.commit()
    login = client.post(
        "/api/auth/admin/login",
        json={"email": email, "password": "AdminPass@123"},
    )
    assert login.status_code == 200, login.text
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_scenarios_1_to_10_branch_and_cross_branch_practical_personalization(client):
    # 1. Civil Engineering student targeting Site Engineer -> NO programming questions, CE practicals only
    ce_site = _create_student_and_headers(
        client,
        email="ce_site@careerpilot.edu",
        department="Civil Engineering",
        target_job_role="Site Engineer",
        career_goal="Civil Site Supervision",
        technical_skills="Concrete Technology, Surveying",
    )
    ctx_ce = client.get("/api/assessments/context", headers=ce_site).json()["profile"]
    assert ctx_ce["effective_branch"] == "CE"
    assert ctx_ce["programming_required"] is False
    assert ctx_ce["cross_branch_career"] is False

    pkg_ce = client.post(
        "/api/assessments/generate",
        headers=ce_site,
        json={"category": "practical", "difficulty": "intermediate", "question_count": 4},
    ).json()
    assert pkg_ce["programming_required"] is False
    assert pkg_ce["recommended_coding_questions"] == []
    assert all(q["branch_code"] == "CE" for q in pkg_ce["questions"])
    assert all(q["answer_format"] in {"numerical", "written"} for q in pkg_ce["questions"])
    assert all("expected_numeric" not in q and "correct_answer" not in q for q in pkg_ce["questions"])

    # Submit a Civil numerical answer within tolerance & a written answer
    with SessionLocal() as db:
        q_lookup = {q.id: q for q in db.query(AssessmentQuestion).filter(AssessmentQuestion.assessment_id == pkg_ce["id"]).all()}
    ce_answers = []
    for q in pkg_ce["questions"]:
        dbq = q_lookup[q["id"]]
        if q["answer_format"] == "numerical":
            # Submit within configured tolerance (+ 0.005)
            ce_answers.append({"question_id": q["id"], "answer": str(round(dbq.expected_numeric + 0.005, 4))})
        else:
            ce_answers.append({
                "question_id": q["id"],
                "answer": "Inadequate vibration compaction and high water-cement ratio cause segregation and porous cover; use grouting remediation.",
            })
    ce_sub = client.post(
        "/api/assessments/submit",
        headers=ce_site,
        json={"assessment_id": pkg_ce["id"], "time_taken_seconds": 95, "answers": ce_answers},
    )
    assert ce_sub.status_code == 200, ce_sub.text
    assert ce_sub.json()["obtained_marks"] > 0

    # 2. Civil Engineering student targeting Software Developer -> Cross-branch programming enabled
    ce_swe = _create_student_and_headers(
        client,
        email="ce_swe@careerpilot.edu",
        department="CE",
        target_job_role="Software Developer",
        career_goal="Full Stack Software Engineering",
        technical_skills="Python, Java, SQL",
    )
    pkg_ce_swe = client.post(
        "/api/assessments/generate",
        headers=ce_swe,
        json={"category": "practical", "difficulty": "intermediate", "question_count": 4},
    ).json()
    assert pkg_ce_swe["programming_required"] is True
    assert len(pkg_ce_swe["recommended_coding_questions"]) > 0
    assert pkg_ce_swe["branch_code"] == "CSE"

    # 3. EEE student targeting Electrical Design Engineer -> EEE domain, NO programming
    eee_design = _create_student_and_headers(
        client,
        email="eee_design@careerpilot.edu",
        department="EEE",
        target_job_role="Electrical Design Engineer",
    )
    pkg_eee = client.post(
        "/api/assessments/generate",
        headers=eee_design,
        json={"category": "practical", "question_count": 4},
    ).json()
    assert pkg_eee["programming_required"] is False
    assert pkg_eee["recommended_coding_questions"] == []
    assert all(q["branch_code"] == "EEE" for q in pkg_eee["questions"])

    # 4. EEE student targeting Embedded Systems Engineer -> Embedded programming enabled
    eee_emb = _create_student_and_headers(
        client,
        email="eee_emb@careerpilot.edu",
        department="EEE",
        target_job_role="Embedded Systems Engineer",
    )
    pkg_emb = client.post(
        "/api/assessments/generate",
        headers=eee_emb,
        json={"category": "practical", "question_count": 3},
    ).json()
    assert pkg_emb["programming_required"] is True
    assert len(pkg_emb["recommended_coding_questions"]) > 0

    # 5. ECE student targeting Electronics Engineer
    ece_eng = _create_student_and_headers(
        client,
        email="ece_eng@careerpilot.edu",
        department="ECE",
        target_job_role="Hardware Design Engineer",
    )
    pkg_ece = client.post(
        "/api/assessments/generate",
        headers=ece_eng,
        json={"category": "practical", "question_count": 3},
    ).json()
    assert any(q["branch_code"] == "ECE" for q in pkg_ece["questions"])

    # 6. Mechanical student targeting Mechanical Design Engineer -> ME domain, NO programming
    me_eng = _create_student_and_headers(
        client,
        email="me_design@careerpilot.edu",
        department="Mechanical Engineering",
        target_job_role="Mechanical Design Engineer",
    )
    pkg_me = client.post(
        "/api/assessments/generate",
        headers=me_eng,
        json={"category": "practical", "question_count": 4},
    ).json()
    assert pkg_me["programming_required"] is False
    assert all(q["branch_code"] == "ME" for q in pkg_me["questions"])

    # 7. CSE student targeting Java Developer -> programming + CSE
    cse_java = _create_student_and_headers(
        client,
        email="cse_java@careerpilot.edu",
        department="CSE",
        target_job_role="Java Developer",
    )
    pkg_cse = client.post(
        "/api/assessments/generate",
        headers=cse_java,
        json={"category": "practical", "question_count": 4},
    ).json()
    assert pkg_cse["programming_required"] is True
    assert len(pkg_cse["recommended_coding_questions"]) > 0

    # 8. IT student targeting Data Analyst -> cross-branch/computing data + programming enabled
    it_da = _create_student_and_headers(
        client,
        email="it_da@careerpilot.edu",
        department="IT",
        target_job_role="Data Analyst",
    )
    ctx_it_da = client.get("/api/assessments/context", headers=it_da).json()["profile"]
    assert ctx_it_da["programming_required"] is True

    # 9. Incomplete Profile -> prompt completion, offer General Foundation, NO forced programming
    inc = _create_student_and_headers(client, email="incomplete@careerpilot.edu")
    pkg_inc = client.post(
        "/api/assessments/generate",
        headers=inc,
        json={"category": "practical", "question_count": 3},
    ).json()
    assert pkg_inc["profile_incomplete"] is True
    assert pkg_inc["profile_completion_prompt"]
    assert pkg_inc["programming_required"] is False
    assert pkg_inc["recommended_coding_questions"] == []

    # 10. Mechanical Engineering student targeting Data Analyst -> cross-branch analytics & programming enabled
    me_da = _create_student_and_headers(
        client,
        email="me_da@careerpilot.edu",
        department="Mechanical Engineering",
        target_job_role="Data Analyst",
        career_goal="Business Intelligence & Data Analytics",
        technical_skills="Python, SQL, Excel",
    )
    ctx_me_da = client.get("/api/assessments/context", headers=me_da).json()["profile"]
    assert ctx_me_da["academic_branch"] == "ME"
    assert ctx_me_da["cross_branch_career"] is True
    assert ctx_me_da["programming_required"] is True
    pkg_me_da = client.post(
        "/api/assessments/generate",
        headers=me_da,
        json={"category": "practical", "difficulty": "intermediate", "question_count": 3},
    ).json()
    assert pkg_me_da["programming_required"] is True
    assert len(pkg_me_da["recommended_coding_questions"]) > 0


def test_branch_vs_common_daily_quizzes_and_separate_progress_tracking(client):
    me_headers = _create_student_and_headers(
        client,
        email="me_quiz@careerpilot.edu",
        department="Mechanical Engineering",
        target_job_role="Mechanical Design Engineer",
    )

    # Branch-specific ME quiz
    q_branch = client.post(
        "/api/quizzes/generate",
        headers=me_headers,
        json={"category": "branch", "branch_code": "ME", "subject": "Thermodynamics", "difficulty": "easy", "question_count": 5},
    )
    assert q_branch.status_code == 201, q_branch.text
    qb_data = q_branch.json()
    assert qb_data["category"] == "branch"
    assert qb_data["branch_code"] == "ME"
    assert len(qb_data["questions"]) == 5
    assert all("correct_answer" not in q for q in qb_data["questions"])

    # Common aptitude/verbal quiz available to any branch
    q_common = client.post(
        "/api/quizzes/generate",
        headers=me_headers,
        json={"category": "common", "subject": "Quantitative Aptitude", "difficulty": "medium", "question_count": 5},
    )
    assert q_common.status_code == 201, q_common.text
    qc_data = q_common.json()
    assert qc_data["category"] == "common"
    assert qc_data["branch_code"] == "COMMON"
    assert len(qc_data["questions"]) == 5

    # Submit both quizzes and verify separated progress tracking analytics
    with SessionLocal() as db:
        ans_map = {
            q.id: q.correct_answer
            for q in db.query(QuizQuestion).filter(QuizQuestion.quiz_id == qc_data["id"]).all()
        }
    sub_res = client.post(
        "/api/quizzes/submit",
        headers=me_headers,
        json={
            "quiz_id": qc_data["id"],
            "answers": [
                {"question_id": q["id"], "answer": ans_map[q["id"]] if i < 4 else "Wrong Option"}
                for i, q in enumerate(qc_data["questions"])
            ],
        },
    )
    assert sub_res.status_code == 200, sub_res.text
    sd = sub_res.json()
    assert sd["correct_count"] == 4
    assert sd["incorrect_count"] == 1
    assert sd["percentage"] == 80.0

    prog = client.get("/api/progress/analytics", headers=me_headers)
    assert prog.status_code == 200, prog.text
    summary = prog.json()["summary"]
    assert summary["quiz_analytics"]["total_quizzes"] == 1
    assert summary["quiz_analytics"]["correct_answers"] == 4
    assert summary["quiz_analytics"]["incorrect_answers"] == 1
    assert summary["practical_analytics"]["coding_attempts"] == 0
    assert summary["practical_analytics"]["numerical_count"] == 0


def test_admin_practical_bank_ai_review_and_written_answer_review(client):
    admin_headers = _create_admin_headers(client)
    ce_headers = _create_student_and_headers(
        client,
        email="ce_review@careerpilot.edu",
        department="CE",
        target_job_role="Site Engineer",
    )

    # Admin creates custom numerical practical question
    created_q = client.post(
        "/api/admin/practical-questions",
        headers=admin_headers,
        json={
            "branch_code": "CE",
            "subject": "Estimation and Costing",
            "topic": "Brickwork Estimation",
            "difficulty": "beginner",
            "answer_format": "numerical",
            "programming_required": False,
            "question": "Calculate the number of modular bricks (500 bricks/m^3) needed for a 4.0 m^3 wall.",
            "expected_numeric": 2000.0,
            "tolerance": 5.0,
            "unit": "bricks",
            "explanation": "4.0 * 500 = 2000 bricks.",
            "related_roles": ["Site Engineer", "Quantity Surveyor"],
            "marks": 5.0,
        },
    )
    assert created_q.status_code == 201, created_q.text
    assert created_q.json()["verification_status"] == "verified"

    # Admin AI-generates pending_review drafts then verifies one
    ai_gen = client.post(
        "/api/admin/practical-questions/generate-ai",
        headers=admin_headers,
        json={
            "kind": "practical",
            "branch_code": "CE",
            "subject": "Structural Analysis",
            "topic": "Shear Force",
            "difficulty": "intermediate",
            "answer_format": "numerical",
            "count": 1,
            "programming_required": False,
        },
    )
    assert ai_gen.status_code == 201, ai_gen.text
    draft_id = ai_gen.json()["items"][0]["id"]
    assert ai_gen.json()["items"][0]["verification_status"] == "pending_review"

    verify_res = client.patch(
        f"/api/admin/practical-questions/{draft_id}/verify",
        headers=admin_headers,
        json={"verification_status": "verified", "is_active": True},
    )
    assert verify_res.status_code == 200
    assert verify_res.json()["verification_status"] == "verified"

    # Student submits a written practical answer that misses rubric concepts -> needs_review, admin overrides marks
    pkg = client.post(
        "/api/assessments/generate",
        headers=ce_headers,
        json={"category": "practical", "answer_format": "written", "question_count": 3},
    ).json()
    written_q = pkg["questions"][0]
    sub = client.post(
        "/api/assessments/submit",
        headers=ce_headers,
        json={
            "assessment_id": pkg["id"],
            "time_taken_seconds": 60,
            "answers": [
                {
                    "question_id": written_q["id"],
                    "answer": "Further physical field verification by the senior supervisor is needed prior to resuming site execution activities.",
                }
            ],
        },
    )
    assert sub.status_code == 200, sub.text
    assert sub.json()["needs_review"] is True, (written_q, sub.json())

    results_list = client.get("/api/admin/assessments/results", headers=admin_headers).json()
    pending = results_list["pending_review_answers"]
    assert len(pending) >= 1
    ans_id = pending[0]["answer_id"]

    rev = client.patch(
        f"/api/admin/assessment-answers/{ans_id}/review",
        headers=admin_headers,
        json={"marks_awarded": 4.0, "is_correct": True, "feedback": "Good site inspection judgment."},
    )
    assert rev.status_code == 200, rev.text
    assert rev.json()["evaluation_status"] == "admin_reviewed"
    assert rev.json()["marks_awarded"] == 4.0

    # Isolation: another student cannot submit to CE student's quiz or assessment
    other = _create_student_and_headers(client, email="other@careerpilot.edu", department="CSE", target_job_role="Java Developer")
    other_quiz = client.get("/api/quizzes/daily", headers=ce_headers).json()
    iso = client.post(
        "/api/quizzes/submit",
        headers=other,
        json={"quiz_id": other_quiz["id"], "answers": [{"question_id": other_quiz["questions"][0]["id"], "answer": "x"}]},
    )
    assert iso.status_code == 400


def test_mcp_tool_registry_and_autonomous_tool_agent_loop(client, monkeypatch):
    headers = _create_student_and_headers(
        client,
        email="mcp_student@careerpilot.edu",
        department="ECE",
        target_job_role="Embedded Systems Engineer",
        technical_skills="C, Microcontrollers",
    )

    # 1. Inspect MCP tool catalog
    tools_res = client.get("/api/agents/mcp/tools", headers=headers)
    assert tools_res.status_code == 200
    tool_names = {t["name"] for t in tools_res.json()["tools"]}
    assert "analyze_skill_gaps" in tool_names
    assert "create_practical_assessment" in tool_names
    assert "get_learning_progress_analytics" in tool_names

    # 2. Execute MCP tool scoped to student
    call_res = client.post(
        "/api/agents/mcp/call",
        headers=headers,
        json={"tool_name": "analyze_skill_gaps", "arguments": {"target_role": "Embedded Systems Engineer"}},
    )
    assert call_res.status_code == 200, call_res.text
    assert call_res.json()["result"]["target_role"] == "Embedded Systems Engineer"

    # 3. Verify autonomous LLM tool-calling loop with simulated tool-calling model
    from langchain_core.messages import AIMessage

    class _FakeBoundLLM:
        def __init__(self):
            self.step = 0

        def invoke(self, messages, config=None):
            self.step += 1
            if self.step == 1:
                return AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": "get_learning_progress_analytics",
                            "args": {},
                            "id": "call_mcp_1",
                            "type": "tool_call",
                        }
                    ],
                )
            return AIMessage(content="Checked your real CareerPilot progress metrics via MCP tool.")

    class _FakeChatModel:
        def bind_tools(self, tools):
            return _FakeBoundLLM()

    monkeypatch.setattr("app.agents.mcp_tools.is_llm_configured", lambda: True)
    monkeypatch.setattr("app.agents.llm_client.is_llm_configured", lambda: True)
    monkeypatch.setattr("app.agents.mcp_tools._build_chat_model", lambda temperature=0.3: _FakeChatModel())

    chat_res = client.post(
        "/api/chatbot/chat",
        headers=headers,
        json={"message": "Check my real progress metrics and recommend next action.", "mode": "auto"},
    )
    assert chat_res.status_code == 200, chat_res.text
    body = chat_res.json()
    assert body["assistant_message"]["execution_mode"] == "mcp_tool_agent"
    assert "MCP tool" in body["assistant_message"]["message"]


def test_alembic_schema_matches_orm_models(tmp_path):
    """Ensure Alembic upgrade head produces every column expected by SQLAlchemy ORM models."""
    from pathlib import Path
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, inspect
    from app.core.database import Base
    import app.models  # noqa: F401

    mig_db = tmp_path / "alembic_parity.db"
    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{mig_db.as_posix()}")

    # Override env.py settings.DATABASE_URL transiently via URL setting
    from app.core.config import settings
    orig_url = settings.DATABASE_URL
    settings.DATABASE_URL = f"sqlite:///{mig_db.as_posix()}"
    try:
        command.upgrade(cfg, "head")
    finally:
        settings.DATABASE_URL = orig_url

    eng = create_engine(f"sqlite:///{mig_db.as_posix()}")
    insp = inspect(eng)
    db_tables = set(insp.get_table_names())
    orm_tables = set(Base.metadata.tables.keys())
    assert sorted(orm_tables - db_tables) == []

    missing_cols = []
    for t in sorted(orm_tables & db_tables):
        db_col_names = {c["name"] for c in insp.get_columns(t)}
        orm_col_names = {c.name for c in Base.metadata.tables[t].columns}
        diff = sorted(orm_col_names - db_col_names)
        if diff:
            missing_cols.append((t, diff))
    assert missing_cols == []

