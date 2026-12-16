"""Verification tests for Branch Customization (Jobs, GATE Exams, Resources), Search, and Settings/Support."""
from __future__ import annotations

from app.services.module2_seed import JOB_ROLE_CATALOG, SKILL_CATALOG


def _create_student(
    client,
    *,
    email: str,
    department: str | None,
    technical_skills: str | None = None,
    target_job_role: str | None = None,
) -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Branch Student", "email": email, "password": "Password123!"},
    )
    assert reg.status_code == 201
    login = client.post(
        "/api/auth/student/login",
        json={"email": email, "password": "Password123!", "remember_me": True},
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    if department or technical_skills or target_job_role:
        upd = client.put(
            "/api/student/profile",
            headers=headers,
            json={
                k: v
                for k, v in {
                    "department": department,
                    "technical_skills": technical_skills,
                    "target_job_role": target_job_role,
                }.items()
                if v is not None
            },
        )
        assert upd.status_code == 200
    return headers


def test_branch_gate_recommendations_across_all_branches_and_switching(client, monkeypatch):
    monkeypatch.setattr("app.agents.llm_client.is_llm_configured", lambda: False)

    # 1. CSE student -> GATE CS
    h_cse = _create_student(client, email="cse_gate@example.com", department="CSE", technical_skills="Java, Algorithms")
    ov_cse = client.get("/api/exam-preparation/exams", headers=h_cse).json()
    assert ov_cse["student_branch"] == "CSE"
    assert ov_cse["recommended_gate_paper"]["exam_code"] == "CS"
    assert len(ov_cse["exams"]) >= 30  # All 30 GATE papers + placement/GRE/CAT/tech

    # 2. ECE student (using full department variation) -> GATE EC & EC practice content (no CSE topics)
    h_ece = _create_student(
        client,
        email="ece_gate@example.com",
        department="Electronics and Communication Engineering",
        technical_skills="Embedded C, Verilog",
    )
    ov_ece = client.get("/api/exam-preparation/exams", headers=h_ece).json()
    assert ov_ece["student_branch"] == "ECE"
    assert ov_ece["recommended_gate_paper"]["exam_code"] == "EC"
    ec_plan = client.post(
        "/api/exams/prepare",
        headers=h_ece,
        json={"exam_id": ov_ece["recommended_gate_paper"]["id"], "hours_per_day": 3},
    ).json()
    assert ec_plan["exam"]["exam_code"] == "EC"
    assert ec_plan["practice_questions"]
    assert all("sql" not in q["question"].lower() for q in ec_plan["practice_questions"])

    # Verify verified ECE resources are returned
    res_ece = client.get("/api/exam-preparation/resources", headers=h_ece).json()
    assert res_ece["student_branch"] == "ECE"
    assert res_ece["resources"][0]["is_verified"] is True
    assert any(r["related_branch"] == "ECE" for r in res_ece["resources"])

    # 3. EEE student -> GATE EE
    h_eee = _create_student(client, email="eee_gate@example.com", department="Electrical Engineering")
    ov_eee = client.get("/api/exam-preparation/exams", headers=h_eee).json()
    assert ov_eee["recommended_gate_paper"]["exam_code"] == "EE"

    # 4. Mechanical student -> GATE ME (and no CS coding questions forced)
    h_me = _create_student(client, email="me_gate@example.com", department="Mechanical Engineering")
    ov_me = client.get("/api/exam-preparation/exams", headers=h_me).json()
    assert ov_me["recommended_gate_paper"]["exam_code"] == "ME"
    me_plan = client.post(
        "/api/exams/prepare",
        headers=h_me,
        json={"exam_id": ov_me["recommended_gate_paper"]["id"], "hours_per_day": 2},
    ).json()
    assert me_plan["recommended_coding_questions"] == []
    assert any("carnot" in q["question"].lower() or "torque" in q["question"].lower() for q in me_plan["practice_questions"])

    # 5. Civil student -> GATE CE
    h_ce = _create_student(client, email="ce_gate@example.com", department="Civil Engineering")
    ov_ce = client.get("/api/exam-preparation/exams", headers=h_ce).json()
    assert ov_ce["recommended_gate_paper"]["exam_code"] == "CE"

    # 6. Other supported GATE branches (e.g., Aerospace AE, Data Science DA, Biotechnology BT)
    h_ae = _create_student(client, email="ae_gate@example.com", department="Aerospace Engineering")
    ov_ae = client.get("/api/exam-preparation/exams", headers=h_ae).json()
    assert ov_ae["recommended_gate_paper"]["exam_code"] == "AE"

    h_da = _create_student(client, email="da_gate@example.com", department="Artificial Intelligence and Machine Learning")
    ov_da = client.get("/api/exam-preparation/exams", headers=h_da).json()
    assert ov_da["recommended_gate_paper"]["exam_code"] == "DA"

    # 7. Student exploring a GATE paper outside their branch (ECE student prepares for GATE ME)
    cross_plan = client.post(
        "/api/exams/prepare",
        headers=h_ece,
        json={"exam_name": "ME", "hours_per_day": 2},
    )
    assert cross_plan.status_code == 200
    assert cross_plan.json()["exam"]["exam_code"] == "ME"

    # 8 & 9. Changing branch updates default GATE recommendation & changing target career updates Job Prep roles
    client.put(
        "/api/student/profile",
        headers=h_ce,
        json={"department": "EEE", "target_job_role": "Power Systems Engineer"},
    )
    ov_switched = client.get("/api/exam-preparation/exams", headers=h_ce).json()
    assert ov_switched["recommended_gate_paper"]["exam_code"] == "EE"
    jp_roles = client.get("/api/job-preparation/roles", headers=h_ce).json()
    assert jp_roles["roles"][0]["title"] == "Power Systems Engineer"


def test_skill_analysis_and_development_search_preserves_existing_and_prioritizes_branch(client):
    h_ece = _create_student(client, email="search_ece@example.com", department="ECE")

    # Verify EVERY existing skill & existing role remains intact and searchable
    all_res = client.get("/api/skills/search", headers=h_ece, params={"q": ""}).json()
    skill_names = {s["name"] for s in all_res["skills"]}
    role_titles = {r["title"] for r in all_res["roles"]}
    for orig_skill, _, _ in SKILL_CATALOG:
        assert orig_skill in skill_names
    for orig_role in JOB_ROLE_CATALOG:
        assert orig_role["title"] in role_titles

    # Branch-prioritized search: ECE student searching "Engineer" sees Embedded/VLSI/Hardware high in ranking
    eng = client.get("/api/skills/search", headers=h_ece, params={"q": "Engineer", "kind": "role"}).json()
    assert len(eng["roles"]) >= 5
    assert eng["roles"][0]["is_branch_relevant"] is True

    # Newly added branch skill search + partial match
    emb = client.get("/api/skills/search", headers=h_ece, params={"q": "embed"}).json()
    assert any(s["name"] == "Embedded C" for s in emb["skills"])
    assert any(r["title"] == "Embedded Systems Engineer" for r in emb["roles"])

    # Outside-branch skill remains completely accessible & searchable
    react_hit = client.get("/api/skills/search", headers=h_ece, params={"q": "React"}).json()
    assert any(s["name"] == "React" for s in react_hit["skills"])
    assert any(t["topic"] == "React Hooks" for t in react_hit["topics"])

    # No-result handling
    empty = client.get("/api/skills/search", headers=h_ece, params={"q": "nonexistent_xyz_999"}).json()
    assert empty["total_count"] == 0
    assert empty["skills"] == [] and empty["roles"] == []


def test_settings_change_password_theme_notifications_support_and_isolation(client):
    h_a = _create_student(client, email="settings_a@example.com", department="CSE")
    h_b = _create_student(client, email="settings_b@example.com", department="Civil")

    # Save theme, notifications, and learning preferences for Student A
    upd = client.put(
        "/api/settings",
        headers=h_a,
        json={
            "theme": "dark",
            "learning_reminders": False,
            "quiz_reminders": True,
            "preferred_learning_language": "Java",
            "preferred_difficulty": "advanced",
            "career_interests": "Backend Distributed Systems",
            "preferred_study_categories": ["Job Preparation", "GATE Papers"],
        },
    )
    assert upd.status_code == 200
    s_a = upd.json()
    assert s_a["theme"] == "dark"
    assert s_a["learning_reminders"] is False
    assert s_a["preferred_learning_language"] == "Java"
    assert "GATE Papers" in s_a["preferred_study_categories"]

    # Student B remains isolated with default settings
    s_b = client.get("/api/settings", headers=h_b).json()
    assert s_b["theme"] == "light"
    assert s_b["preferred_learning_language"] == "Python"

    # Change password validation + successful login with new password
    bad_pwd = client.post(
        "/api/auth/change-password",
        headers=h_a,
        json={
            "current_password": "WrongPassword!",
            "new_password": "NewPassword123!",
            "confirm_new_password": "NewPassword123!",
        },
    )
    assert bad_pwd.status_code == 400

    ok_pwd = client.post(
        "/api/auth/change-password",
        headers=h_a,
        json={
            "current_password": "Password123!",
            "new_password": "NewPassword123!",
            "confirm_new_password": "NewPassword123!",
        },
    )
    assert ok_pwd.status_code == 200
    relogin = client.post(
        "/api/auth/student/login",
        json={"email": "settings_a@example.com", "password": "NewPassword123!"},
    )
    assert relogin.status_code == 200

    # Support ticket submission & per-student isolation
    t_res = client.post(
        "/api/support",
        headers=h_a,
        json={
            "subject": "GATE CS Mock Test Question Formatting",
            "category": "Learning Resources",
            "description": "Code snippet alignment looks narrow on mobile viewports.",
            "attachment_name": "screenshot.png",
        },
    )
    assert t_res.status_code == 201
    assert t_res.json()["status"] == "open"

    list_a = client.get("/api/support", headers=h_a).json()
    list_b = client.get("/api/support", headers=h_b).json()
    assert len(list_a) == 1
    assert list_a[0]["subject"] == "GATE CS Mock Test Question Formatting"
    assert list_b == []
