"""Tests for Dynamic Multi-Question Coding Assessments, anti-repetition selection, IDE workflows, and Admin bank."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.coding import CodingAssessmentAttempt
from app.models.module2 import StudentProgress
from app.models.user import User


def _verified_student(client, email: str) -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Test Coder", "email": email, "password": "Password123!"},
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
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _admin_headers(client, email: str = "bankadmin@example.com") -> dict[str, str]:
    with SessionLocal() as db:
        db.add(
            User(
                full_name="Bank Admin",
                email=email,
                password_hash=hash_password("AdminPass123!"),
                role="admin",
                is_active=True,
                email_verified=True,
            )
        )
        db.commit()
    login = client.post(
        "/api/auth/admin/login",
        json={"email": email, "password": "AdminPass123!"},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_dynamic_multi_question_selection_difficulties_and_anti_repetition(client):
    assert client.get("/api/coding/assessment/configuration").status_code == 401
    s1 = _verified_student(client, "multi1@example.com")
    s2 = _verified_student(client, "multi2@example.com")

    cfg_res = client.get("/api/coding/assessment/configuration", headers=s1)
    assert cfg_res.status_code == 200
    cfg = cfg_res.json()
    for diff in ("easy", "medium", "hard"):
        assert cfg["available_counts"][diff] >= 15

    # Easy (5), Medium (10), Hard (15) strict difficulty match & uniqueness
    for diff, count in (("easy", 5), ("medium", 10), ("hard", 15)):
        res = client.post(
            "/api/coding/assessment/start",
            headers=s1,
            json={
                "difficulty": diff,
                "language": "python",
                "question_count": count,
                "reuse_policy": "prefer_unseen",
            },
        )
        assert res.status_code == 201
        data = res.json()
        assert data["question_count"] == count
        qids = [q["question_id"] for q in data["questions"]]
        assert len(qids) == count
        assert len(set(qids)) == count
        assert all(q["difficulty"] == diff for q in data["questions"])
        assert all(q["hidden_test_cases_count"] >= 1 for q in data["questions"])
        # Hidden test case details must not appear in question payload
        assert "is_hidden" not in str(data["questions"][0]["sample_test_cases"])

    # Consecutive Easy attempt of 5 questions must not repeat previous Easy questions
    easy2 = client.post(
        "/api/coding/assessment/start",
        headers=s1,
        json={"difficulty": "easy", "language": "c", "question_count": 5, "reuse_policy": "avoid_consecutive"},
    )
    assert easy2.status_code == 201
    easy3 = client.post(
        "/api/coding/assessment/start",
        headers=s1,
        json={"difficulty": "easy", "language": "java", "question_count": 5, "reuse_policy": "avoid_consecutive"},
    )
    assert easy3.status_code == 201

    qids2 = {q["question_id"] for q in easy2.json()["questions"]}
    qids3 = {q["question_id"] for q in easy3.json()["questions"]}
    assert qids2.isdisjoint(qids3)

    # Fourth Easy attempt with strict_unseen should return 409 because only 16 exist and 15 were already seen
    strict_exhausted = client.post(
        "/api/coding/assessment/start",
        headers=s1,
        json={"difficulty": "easy", "language": "python", "question_count": 5, "reuse_policy": "strict_unseen"},
    )
    assert strict_exhausted.status_code == 409

    # Refreshing / reloading the exact attempt preserves exact question order & blocks other users
    attempt_id = easy3.json()["id"]
    refreshed = client.get(f"/api/coding/assessment/{attempt_id}", headers=s1)
    assert refreshed.status_code == 200
    assert [q["question_id"] for q in refreshed.json()["questions"]] == [
        q["question_id"] for q in easy3.json()["questions"]
    ]
    assert client.get(f"/api/coding/assessment/{attempt_id}", headers=s2).status_code == 404


def test_draft_persistence_execution_scoring_auto_submit_and_progress(client):
    s_headers = _verified_student(client, "ideflow@example.com")

    # Start 5-question Easy assessment
    start = client.post(
        "/api/coding/assessment/start",
        headers=s_headers,
        json={"difficulty": "easy", "language": "python", "question_count": 5},
    )
    assert start.status_code == 201
    attempt = start.json()
    attempt_id = attempt["id"]
    q1 = attempt["questions"][0]
    q2 = attempt["questions"][1]

    # Save independent code drafts across languages for Q1 and Q2
    assert (
        client.put(
            f"/api/coding/assessment/{attempt_id}/questions/{q1['question_id']}/draft",
            headers=s_headers,
            json={"language": "c", "source_code": "// C draft for Q1", "marked_for_review": True},
        ).status_code
        == 200
    )
    assert (
        client.put(
            f"/api/coding/assessment/{attempt_id}/questions/{q2['question_id']}/draft",
            headers=s_headers,
            json={"language": "java", "source_code": "// Java draft for Q2"},
        ).status_code
        == 200
    )

    reloaded = client.get(f"/api/coding/assessment/{attempt_id}/questions", headers=s_headers).json()
    rq1 = next(x for x in reloaded if x["question_id"] == q1["question_id"])
    rq2 = next(x for x in reloaded if x["question_id"] == q2["question_id"])
    assert rq1["code_drafts"]["c"] == "// C draft for Q1"
    assert rq1["marked_for_review"] is True
    assert rq2["code_drafts"]["java"] == "// Java draft for Q2"

    # Run Code with sample output echo and runtime error — Run Code never awards assessment marks
    run_err = client.post(
        f"/api/coding/assessment/{attempt_id}/run",
        headers=s_headers,
        json={"question_id": q1["question_id"], "language": "python", "source_code": "print(1/0)"},
    )
    assert run_err.status_code == 200
    assert run_err.json()["execution_status"] == "runtime_error"

    run_custom = client.post(
        f"/api/coding/assessment/{attempt_id}/run",
        headers=s_headers,
        json={
            "question_id": q1["question_id"],
            "language": "python",
            "source_code": "import sys; print(sys.stdin.read().strip().upper())",
            "use_custom_input": True,
            "custom_input": "careerpilot",
        },
    )
    assert run_custom.status_code == 200
    assert run_custom.json()["stdout"].strip() == "CAREERPILOT"

    # Submit code matching sample output (partial or full depending on hidden cases)
    # Note: hidden test cases stay private in response
    sample_only_code = f"print({q1['sample_output']!r})"
    sub_res = client.post(
        f"/api/coding/assessment/{attempt_id}/submit-code",
        headers=s_headers,
        json={"question_id": q1["question_id"], "language": "python", "source_code": sample_only_code},
    )
    assert sub_res.status_code == 200
    sub_json = sub_res.json()["submission"]
    assert sub_json["passed_test_cases"] >= 1
    hidden_cases = [tc for tc in sub_json["test_results"] if tc["is_hidden"]]
    assert len(hidden_cases) >= 1
    assert all(tc["input_data"] is None and tc["expected_output"] is None for tc in hidden_cases)

    # Final Submit & Progress Tracking sync
    final_res = client.post(
        f"/api/coding/assessment/{attempt_id}/final-submit",
        headers=s_headers,
        json={"auto_submitted": False},
    )
    assert final_res.status_code == 200
    final_json = final_res.json()
    assert final_json["status"] == "submitted"
    assert final_json["total_marks"] > 0
    assert final_json["obtained_marks"] >= sub_json["score"]
    assert len(final_json["question_results"]) == 5
    assert len(final_json["topic_performance"]) >= 1
    assert final_json["progress_updated"] is True

    with SessionLocal() as db:
        prog = db.query(StudentProgress).first()
        assert prog is not None
        assert prog.assessments_completed >= 1

    # Expired active attempt auto-submits automatically when loaded after deadline
    start2 = client.post(
        "/api/coding/assessment/start",
        headers=s_headers,
        json={"difficulty": "medium", "language": "python", "question_count": 5},
    )
    assert start2.status_code == 201
    expired_id = start2.json()["id"]
    with SessionLocal() as db:
        row = db.get(CodingAssessmentAttempt, expired_id)
        row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=30)
        db.commit()

    after_expire = client.get(f"/api/coding/assessment/{expired_id}", headers=s_headers)
    assert after_expire.status_code == 200
    assert after_expire.json()["status"] == "auto_submitted"


def test_admin_bulk_import_and_usage_stats(client):
    s_headers = _verified_student(client, "studcheck@example.com")
    a_headers = _admin_headers(client)

    payload = [
        {
            "title": "Bulk Custom Sum Square",
            "description": "Read N and print N*N.",
            "input_format": "Integer N.",
            "output_format": "Integer N*N.",
            "constraints": "1 <= N <= 1000",
            "sample_input": "5",
            "sample_output": "25",
            "difficulty": "easy",
            "category": "Simple Math",
            "marks": 10,
            "time_limit_seconds": 5,
            "memory_limit_mb": 128,
            "is_published": True,
            "test_cases": [
                {"input_data": "5", "expected_output": "25", "is_sample": True, "is_hidden": False, "order_index": 1},
                {"input_data": "9", "expected_output": "81", "is_sample": False, "is_hidden": True, "order_index": 2},
            ],
        }
    ]
    assert (
        client.post("/api/admin/coding/questions/bulk-import", headers=s_headers, json={"questions": payload}).status_code
        == 403
    )
    imp = client.post("/api/admin/coding/questions/bulk-import", headers=a_headers, json={"questions": payload})
    assert imp.status_code == 201
    assert imp.json()["created_count"] == 1

    # Duplicate bulk import skips cleanly
    imp2 = client.post("/api/admin/coding/questions/bulk-import", headers=a_headers, json={"questions": payload})
    assert imp2.status_code == 201
    assert imp2.json()["created_count"] == 0
    assert "Bulk Custom Sum Square" in imp2.json()["skipped_titles"]

    # Usage stats field present on admin list
    listed = client.get("/api/admin/coding/questions", headers=a_headers)
    assert listed.status_code == 200
    assert "usage_stats" in listed.json()[0]
