"""Regression and verification tests for performance optimizations (Zero-Regression)."""
from __future__ import annotations

from datetime import date

from sqlalchemy import text

from app.core.database import SessionLocal, engine
from app.core.security import hash_password
from app.models.module2 import LearningRoadmap, RoadmapPhase, RoadmapTask
from app.models.user import User


def _register_and_login_student(client, email: str = "perf_student@careerpilot.edu") -> dict[str, str]:
    reg = client.post(
        "/api/auth/student/register",
        json={
            "full_name": "Perf Student",
            "email": email,
            "phone_number": "9876543210",
            "password": "Password@123",
            "confirm_password": "Password@123",
            "college_name": "CareerPilot Institute",
            "university": "Tech University",
            "degree": "B.Tech",
            "department": "CSE",
            "academic_year": "4th Year",
            "graduation_year": 2026,
            "cgpa": 8.6,
        },
    )
    assert reg.status_code in (200, 201), reg.text
    login = client.post(
        "/api/auth/student/login",
        json={"email": email, "password": "Password@123", "remember_me": False},
    )
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_sqlite_wal_and_gzip_compression_enabled(client):
    with engine.connect() as conn:
        mode = conn.execute(text("PRAGMA journal_mode")).scalar()
        sync_mode = conn.execute(text("PRAGMA synchronous")).scalar()
    assert str(mode).lower() == "wal"
    # NORMAL synchronous mode is integer 1 in SQLite
    assert int(sync_mode) in (1, 2)

    headers = _register_and_login_student(client)
    res = client.get(
        "/api/jobs?include_all=true",
        headers={**headers, "Accept-Encoding": "gzip"},
    )
    assert res.status_code == 200
    assert res.headers.get("content-encoding") == "gzip"
    assert len(res.json()) > 0


def test_roadmaps_and_recommendations_fast_non_llm_path_preserves_behavior(client):
    headers = _register_and_login_student(client, email="perf_rm@careerpilot.edu")

    # Setting technical skills + target job role should sync skills & auto-create roadmap cleanly
    put_res = client.put(
        "/api/student/profile",
        headers=headers,
        json={
            "department": "CSE",
            "target_job_role": "Java Developer",
            "career_goal": "Java Developer",
            "technical_skills": "Java: Intermediate, SQL: Basic",
        },
    )
    assert put_res.status_code == 200, put_res.text

    # Listing roadmaps eager-loads phases & tasks without duplicating roadmaps or blocking on LLM
    rm_res = client.get("/api/roadmaps", headers=headers)
    assert rm_res.status_code == 200, rm_res.text
    roadmaps = rm_res.json()
    assert len(roadmaps) >= 1
    first_rm = roadmaps[0]
    assert "Java Developer" in first_rm["target_job_or_skill"]
    assert len(first_rm["phases"]) > 0
    assert len(first_rm["phases"][0]["tasks"]) > 0

    # Personalized recommendations run without blocking on LLM HTTP I/O
    rec_res = client.get("/api/careers/recommendations", headers=headers)
    assert rec_res.status_code == 200, rec_res.text
    rec_data = rec_res.json()
    assert rec_data["student_summary"]["target_job_role"] == "Java Developer"
    assert len(rec_data["recommended_job_roles"]) > 0
    assert "career_readiness" in rec_data


def test_admin_grouped_roadmap_analytics_counts_accurately(client):
    with SessionLocal() as db:
        admin = User(
            full_name="Perf Admin",
            email="perf_admin@careerpilot.edu",
            password_hash=hash_password("AdminPass@123"),
            role="admin",
            admin_role="super_admin",
            is_active=True,
            email_verified=True,
        )
        student = User(
            full_name="Perf Analytics Student",
            email="perf_ana_stud@careerpilot.edu",
            password_hash=hash_password("StudPass@123"),
            role="student",
            is_active=True,
            email_verified=True,
        )
        db.add_all([admin, student])
        db.flush()

        rm = LearningRoadmap(
            user_id=student.id,
            roadmap_type="job_preparation",
            target_job_or_skill="Python Developer",
            title="Python Roadmap",
            learning_phase="Phase 1",
            daily_tasks_summary="Practice Python basics",
            learning_topics_summary="Syntax, Functions",
            estimated_duration="4 weeks",
            completion_status="in_progress",
            start_date=date.today(),
            target_completion_date=date.today(),
        )
        db.add(rm)
        db.flush()
        phase = RoadmapPhase(
            roadmap_id=rm.id,
            phase_number=1,
            phase_name="Basics",
            learning_topics_json='["Syntax"]',
            estimated_duration="1 week",
        )
        db.add(phase)
        db.flush()
        db.add_all(
            [
                RoadmapTask(
                    roadmap_id=rm.id,
                    phase_id=phase.id,
                    user_id=student.id,
                    sequence=1,
                    title="Task 1",
                    learning_topic="Syntax",
                    daily_task_description="Complete Python syntax drills",
                    estimated_duration="1 hour",
                    completed=True,
                    completion_status="completed",
                ),
                RoadmapTask(
                    roadmap_id=rm.id,
                    phase_id=phase.id,
                    user_id=student.id,
                    sequence=2,
                    title="Task 2",
                    learning_topic="Functions",
                    daily_task_description="Write 5 helper functions",
                    estimated_duration="1 hour",
                    completed=True,
                    completion_status="completed",
                ),
            ]
        )
        db.commit()

    login = client.post(
        "/api/auth/admin/login",
        json={"email": "perf_admin@careerpilot.edu", "password": "AdminPass@123"},
    )
    assert login.status_code == 200, login.text
    admin_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    ov = client.get("/api/admin/analytics/overview", headers=admin_headers)
    assert ov.status_code == 200, ov.text
    body = ov.json()
    assert body["roadmap_completion_stats"]["total_roadmaps"] == 1
    assert body["roadmap_completion_stats"]["completed_roadmaps"] == 1
    assert body["roadmap_completion_stats"]["completed_tasks"] == 2
    assert body["roadmap_completion_stats"]["total_tasks"] == 2
