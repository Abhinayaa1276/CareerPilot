"""Tests for the 18 Achievement Badges catalog, real-activity evaluation, and persistence."""
from __future__ import annotations

from app.core.database import SessionLocal
from app.models.coding import CodeSubmission, CodingQuestion
from app.models.module2 import QuizQuestion
from app.models.user import User


def _verified_student(client, email: str = "badges@example.com") -> tuple[int, dict[str, str]]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Meera Nair", "email": email, "password": "Password123!"},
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
    return uid, {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_badges_catalog_count_and_progressive_unlocking(client, monkeypatch):
    assert client.get("/api/badges/mine").status_code == 401
    monkeypatch.setattr("app.agents.llm_client.is_llm_configured", lambda: False)

    user_id, headers = _verified_student(client)

    # Initial state: 18 total badges exist; only careerpilot_pioneer is unlocked
    initial = client.get("/api/badges/mine", headers=headers)
    assert initial.status_code == 200
    d0 = initial.json()
    assert d0["total_count"] == 18
    assert d0["earned_count"] == 1
    assert "careerpilot_pioneer" in d0["newly_unlocked"]
    by_code0 = {b["code"]: b for b in d0["badges"]}
    assert by_code0["careerpilot_pioneer"]["earned"] is True
    assert by_code0["profile_architect"]["earned"] is False

    # Complete profile -> unlocks profile_architect & career_goal_setter
    client.put(
        "/api/student/profile",
        headers=headers,
        json={
            "college_name": "PSG Tech",
            "degree": "B.E.",
            "department": "CSE",
            "target_job_role": "Java Developer",
            "career_goal": "Java Developer",
        },
    )

    # Rate 5 skills with one at level 5 -> unlocks skill_explorer, skill_collector, skill_specialist
    skills = client.get("/api/skills", headers=headers).json()
    for idx, sk in enumerate(skills[:5]):
        prof = 5 if idx == 0 else 3
        assert client.put(f"/api/v1/skills/mine/{sk['id']}", headers=headers, params={"proficiency": prof}).status_code == 200

    # Run Skill Analysis, Roadmap Generation, Daily Quiz (>=80%), and Chatbot
    assert client.post("/api/skills/analyze", headers=headers, json={"target_role": "Java Developer"}).status_code == 200
    assert (
        client.post(
            "/api/roadmaps/generate",
            headers=headers,
            json={"roadmap_type": "job_preparation", "target": "Java Developer"},
        ).status_code
        == 201
    )

    quiz = client.get("/api/quizzes/daily", headers=headers).json()
    with SessionLocal() as db:
        q_answers = {
            q.id: q.correct_answer
            for q in db.query(QuizQuestion).filter(QuizQuestion.quiz_id == quiz["id"]).all()
        }
    assert (
        client.post(
            "/api/quizzes/submit",
            headers=headers,
            json={
                "quiz_id": quiz["id"],
                "answers": [{"question_id": q["id"], "answer": q_answers[q["id"]]} for q in quiz["questions"]],
            },
        ).status_code
        == 200
    )
    assert client.post("/api/chatbot/chat", headers=headers, json={"message": "What is Java?"}).status_code == 200

    # Record a passing coding submission to verify code_solver badge
    coding_qs = client.get("/api/coding/questions", headers=headers).json()
    with SessionLocal() as db:
        from datetime import datetime, timezone

        db.add(
            CodeSubmission(
                user_id=user_id,
                question_id=coding_qs[0]["id"],
                mode="practice",
                language="python",
                source_code="print(12)",
                passed_test_cases=4,
                total_test_cases=4,
                score=10.0,
                max_score=10.0,
                execution_status="passed",
                execution_time_ms=12,
                submitted_at=datetime.now(timezone.utc),
            )
        )
        db.commit()

    after = client.get("/api/badges/mine", headers=headers)
    assert after.status_code == 200
    d1 = after.json()
    by_code1 = {b["code"]: b for b in d1["badges"]}
    for expected_unlocked in (
        "careerpilot_pioneer",
        "profile_architect",
        "career_goal_setter",
        "skill_explorer",
        "skill_collector",
        "skill_specialist",
        "gap_detective",
        "roadmap_architect",
        "quiz_starter",
        "quiz_ace",
        "code_solver",
        "ai_navigator",
    ):
        assert by_code1[expected_unlocked]["earned"] is True, f"Expected {expected_unlocked} to be earned"

    assert d1["earned_count"] >= 12
    # Idempotent re-fetch should not report newly_unlocked duplicates
    again = client.get("/api/badges/mine", headers=headers).json()
    assert again["newly_unlocked"] == []
    assert again["earned_count"] == d1["earned_count"]
