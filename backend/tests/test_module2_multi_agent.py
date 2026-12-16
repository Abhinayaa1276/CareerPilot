"""Comprehensive Module 2 verification tests for LangGraph orchestration, all 8 agents, and API endpoints."""
from __future__ import annotations

from app.core.database import SessionLocal
from app.models.assessment import AssessmentQuestion
from app.models.module2 import AgentExecutionLog, QuizQuestion
from app.models.user import User


def _create_verified_student_headers(client, email: str = "module2@example.com") -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Kiran Rao", "email": email, "password": "Password123!"},
    )
    assert reg.status_code == 201
    with SessionLocal() as db:
        u = db.query(User).filter(User.email == email).first()
        u.email_verified = True
        db.commit()

    login = client.post(
        "/api/auth/student/login",
        json={"email": email, "password": "Password123!", "remember_me": True},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _disable_live_llm(monkeypatch):
    monkeypatch.setattr("app.agents.llm_client.is_llm_configured", lambda: False)


def test_module2_requires_authentication(client):
    assert client.get("/api/jobs").status_code == 401
    assert client.post("/api/agents/orchestrate", json={"query": "Help me"}).status_code == 401


def test_job_prep_and_exam_prep_agents(client, monkeypatch):
    _disable_live_llm(monkeypatch)
    headers = _create_verified_student_headers(client, "jobs@example.com")

    jobs_res = client.get("/api/jobs", headers=headers)
    assert jobs_res.status_code == 200
    jobs = jobs_res.json()
    assert len(jobs) == 15
    titles = {j["title"] for j in jobs}
    assert {"Java Developer", "Python Developer", "Data Scientist", "AI/ML Engineer", "DevOps Engineer"} <= titles

    java_role = next(j for j in jobs if j["title"] == "Java Developer")
    detail_res = client.get(f"/api/jobs/{java_role['id']}", headers=headers)
    assert detail_res.status_code == 200
    assert "Spring Boot" in [r["skill"] for r in detail_res.json()["required_skills"]]

    prep_res = client.post(
        "/api/jobs/prepare",
        headers=headers,
        json={"job_role_id": java_role["id"], "custom_focus": "Spring Boot APIs"},
    )
    assert prep_res.status_code == 200
    prep = prep_res.json()
    assert prep["job_role"]["title"] == "Java Developer"
    assert len(prep["preparation_plan"]) >= 5

    exams_res = client.get("/api/exams", headers=headers)
    assert exams_res.status_code == 200
    exams = exams_res.json()
    exam_names = {e["name"] for e in exams}
    assert "Campus Placement Preparation" in exam_names
    assert "GATE (Computer Science & IT)" in exam_names
    assert "GRE General Test" in exam_names
    assert "CAT" in exam_names

    exam_prep = client.post(
        "/api/exams/prepare",
        headers=headers,
        json={"exam_name": "GATE", "weak_subjects": ["Algorithms & Data Structures"], "hours_per_day": 3},
    )
    assert exam_prep.status_code == 200
    ep = exam_prep.json()
    assert "GATE" in ep["exam"]["name"]
    assert "verify" in ep["exam"]["official_notice"].lower()
    assert len(ep["topic_wise_plan"]) >= 3
    assert len(ep["practice_questions"]) >= 1


def test_skill_analysis_and_skill_development_agents(client, monkeypatch):
    _disable_live_llm(monkeypatch)
    headers = _create_verified_student_headers(client, "skills@example.com")

    # Set student profile with Java: Intermediate, SQL: Beginner, HTML: Intermediate, CSS: Intermediate
    upd = client.put(
        "/api/student/profile",
        headers=headers,
        json={
            "target_job_role": "Java Developer",
            "technical_skills": "Java: Intermediate, SQL: Beginner, HTML: Intermediate, CSS: Intermediate",
        },
    )
    assert upd.status_code == 200

    analyze = client.post(
        "/api/skills/analyze",
        headers=headers,
        json={"target_role": "Java Developer"},
    )
    assert analyze.status_code == 200
    report = analyze.json()
    assert report["target_role"] == "Java Developer"
    assert "JDBC" in report["missing_skills"]
    assert "Spring Boot" in report["missing_skills"]
    assert "Advanced Java" in report["missing_skills"]
    assert "Data Structures and Algorithms" in report["missing_skills"]
    assert 0 <= report["readiness_percent"] <= 100

    dev = client.post(
        "/api/skills/develop",
        headers=headers,
        json={"skill_name": "Python", "level": "beginner"},
    )
    assert dev.status_code == 200
    dev_data = dev.json()
    assert dev_data["skill_name"] == "Python"
    assert dev_data["total_count"] >= 3
    assert dev_data["completed_count"] == 0
    first_mod_id = dev_data["modules"][0]["id"]

    toggle = client.patch(
        f"/api/skills/modules/{first_mod_id}",
        headers=headers,
        params={"completed": True},
    )
    assert toggle.status_code == 200
    assert toggle.json()["completed"] is True


def test_roadmaps_assessments_quizzes_and_progress(client, monkeypatch):
    _disable_live_llm(monkeypatch)
    headers = _create_verified_student_headers(client, "learn@example.com")

    # Job Preparation Roadmap (8 phases)
    job_rm = client.post(
        "/api/roadmaps/generate",
        headers=headers,
        json={"roadmap_type": "job_preparation", "target": "Java Developer", "duration_weeks": 8},
    )
    assert job_rm.status_code == 201
    job_rm_data = job_rm.json()
    assert len(job_rm_data["phases"]) == 8
    first_task_id = job_rm_data["phases"][0]["tasks"][0]["id"]

    # Skill Development Roadmap (6 weeks)
    skill_rm = client.post(
        "/api/roadmaps/generate",
        headers=headers,
        json={"roadmap_type": "skill_development", "target": "Python", "duration_weeks": 6},
    )
    assert skill_rm.status_code == 201
    assert len(skill_rm.json()["phases"]) == 6

    # Complete task and verify percentage updates deterministically
    upd_task = client.put(
        f"/api/roadmaps/tasks/{first_task_id}",
        headers=headers,
        json={"completed": True},
    )
    assert upd_task.status_code == 200
    assert upd_task.json()["completion_percent"] > 0

    # Daily Assessment: ensure answers are never exposed prior to submission
    gen_assess = client.post(
        "/api/assessments/generate",
        headers=headers,
        json={"category": "daily", "topic": "Java", "difficulty": "intermediate", "question_count": 4},
    )
    assert gen_assess.status_code == 201
    pkg = gen_assess.json()
    assert len(pkg["questions"]) == 4
    assert "correct_answer" not in pkg["questions"][0]

    with SessionLocal() as db:
        q_answers = {
            q.id: q.correct_answer
            for q in db.query(AssessmentQuestion).filter(AssessmentQuestion.assessment_id == pkg["id"]).all()
        }

    submit_payload = {
        "assessment_id": pkg["id"],
        "time_taken_seconds": 120,
        "answers": [
            {"question_id": q["id"], "answer": q_answers[q["id"]] if idx < 3 else "wrong-answer"}
            for idx, q in enumerate(pkg["questions"])
        ],
    }
    sub_res = client.post("/api/assessments/submit", headers=headers, json=submit_payload)
    assert sub_res.status_code == 200
    sub_data = sub_res.json()
    assert sub_data["score"] == 3
    assert sub_data["total_questions"] == 4
    assert sub_data["percentage"] == 75.0

    # Daily Quiz + anti-repetition + deterministic grading
    daily_quiz = client.get("/api/quizzes/daily", headers=headers)
    assert daily_quiz.status_code == 200
    dq_data = daily_quiz.json()
    assert len(dq_data["questions"]) == 8

    second_quiz = client.post(
        "/api/quizzes/generate",
        headers=headers,
        json={"topic": "Java Loops", "difficulty": "medium", "quiz_type": "topic"},
    )
    assert second_quiz.status_code == 201
    sq_data = second_quiz.json()
    assert len(sq_data["questions"]) == 8

    with SessionLocal() as db:
        quiz_ans = {
            q.id: q.correct_answer
            for q in db.query(QuizQuestion).filter(QuizQuestion.quiz_id == sq_data["id"]).all()
        }

    q_sub = client.post(
        "/api/quizzes/submit",
        headers=headers,
        json={
            "quiz_id": sq_data["id"],
            "answers": [{"question_id": q["id"], "answer": quiz_ans[q["id"]]} for q in sq_data["questions"]],
        },
    )
    assert q_sub.status_code == 200
    assert q_sub.json()["score"] == 8
    assert q_sub.json()["percentage"] == 100.0

    # Progress Tracking analytics reflect real DB records
    analytics = client.get("/api/progress/analytics", headers=headers)
    assert analytics.status_code == 200
    an_data = analytics.json()
    assert an_data["summary"]["assessments_completed"] == 1
    assert an_data["summary"]["quizzes_completed"] == 1
    assert an_data["summary"]["roadmap_completion_percent"] > 0


def test_langgraph_orchestrator_selective_routing_and_logs(client, monkeypatch):
    _disable_live_llm(monkeypatch)
    headers = _create_verified_student_headers(client, "orch@example.com")

    # Selective execution: daily_quiz only invokes daily_quiz_agent (NOT all 8 agents)
    quiz_orch = client.post(
        "/api/agents/orchestrate",
        headers=headers,
        json={"query": "Give me a daily quiz on Java Loops", "goal_type": "daily_quiz", "target_skill": "Java Loops"},
    )
    assert quiz_orch.status_code == 200
    qo = quiz_orch.json()
    assert qo["selected_agents"] == ["daily_quiz_agent"]
    assert "daily_quiz_agent" in qo["agent_outputs"]
    assert "roadmap_generation_agent" not in qo["agent_outputs"]

    # Job preparation path coordinates multiple specialized agents
    job_orch = client.post(
        "/api/agents/orchestrate",
        headers=headers,
        json={
            "query": "Prepare me for a Python Developer role with a roadmap",
            "goal_type": "job_preparation",
            "target_role": "Python Developer",
        },
    )
    assert job_orch.status_code == 200
    jo = job_orch.json()
    assert "job_preparation_agent" in jo["selected_agents"]
    assert "skill_analysis_agent" in jo["selected_agents"]
    assert "roadmap_generation_agent" in jo["selected_agents"]
    assert "progress_tracking_agent" in jo["selected_agents"]
    assert len(jo["execution_trace"]) == 4

    status_res = client.get("/api/agents/status", headers=headers)
    assert status_res.status_code == 200
    st = status_res.json()
    assert st["orchestrator_ready"] is True
    assert len(st["registered_agents"]) == 8
    assert len(st["recent_executions"]) >= 5

    with SessionLocal() as db:
        assert db.query(AgentExecutionLog).count() >= 5
