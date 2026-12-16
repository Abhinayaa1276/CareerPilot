"""Comprehensive 12-scenario test suite for Personalized Career & Skill Recommendations."""
from __future__ import annotations


def _register_and_login_student(
    client,
    *,
    email: str,
    full_name: str = "Test Student",
    department: str | None = None,
    degree: str | None = "B.Tech",
    specialization: str | None = None,
    graduation_year: int | None = 2027,
    technical_skills: str | None = None,
    non_technical_skills: str | None = None,
    target_job_role: str | None = None,
    career_goal: str | None = None,
    preferred_domain: str | None = None,
    skill_level: str | None = "Beginner",
) -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"full_name": full_name, "email": email, "password": "Password123!"},
    )
    assert reg.status_code == 201
    login = client.post(
        "/api/auth/student/login",
        json={"email": email, "password": "Password123!", "remember_me": True},
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    profile_payload = {}
    if degree is not None:
        profile_payload["degree"] = degree
    if department is not None:
        profile_payload["department"] = department
    if specialization is not None:
        profile_payload["specialization"] = specialization
    if graduation_year is not None:
        profile_payload["graduation_year"] = graduation_year
    if technical_skills is not None:
        profile_payload["technical_skills"] = technical_skills
    if non_technical_skills is not None:
        profile_payload["non_technical_skills"] = non_technical_skills
    if target_job_role is not None:
        profile_payload["target_job_role"] = target_job_role
    if career_goal is not None:
        profile_payload["career_goal"] = career_goal
    if preferred_domain is not None:
        profile_payload["preferred_domain"] = preferred_domain
    if skill_level is not None:
        profile_payload["skill_level"] = skill_level

    if profile_payload:
        upd = client.put("/api/student/profile", headers=headers, json=profile_payload)
        assert upd.status_code == 200
    return headers


def test_scenario_1_cse_java_developer_skill_gaps(client):
    headers = _register_and_login_student(
        client,
        email="cse_java@example.com",
        department="CSE",
        specialization="Software Systems",
        technical_skills="Java, SQL, HTML",
        target_job_role="Java Developer",
        career_goal="Become a backend Java engineer",
        preferred_domain="Software Development",
    )
    res = client.get("/api/careers/recommendations", headers=headers)
    assert res.status_code == 200
    data = res.json()

    titles = [r["title"] for r in data["recommended_job_roles"]]
    assert "Java Developer" in titles
    assert data["target_role_details"]["title"] == "Java Developer"
    gap = data["skill_gap_analysis"]
    assert "Core Java" in gap["completed_skills"]
    assert "SQL" in gap["completed_skills"]
    # Must never fabricate unrecorded skills as completed
    assert "Spring Boot" in gap["missing_skills"]
    assert "REST APIs" in gap["missing_skills"]
    assert gap["completion_percent"] > 0 and gap["completion_percent"] < 100


def test_scenario_2_cse_data_analyst_recommendations(client):
    headers = _register_and_login_student(
        client,
        email="cse_data@example.com",
        department="CSE",
        technical_skills="Python, SQL, Excel",
        target_job_role="Data Analyst",
        career_goal="Analytics and business insights",
        preferred_domain="Data & Analytics",
    )
    res = client.get("/api/careers/recommendations", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["target_role_details"]["title"] == "Data Analyst"
    gap = data["skill_gap_analysis"]
    assert "Python" in gap["completed_skills"]
    assert "SQL" in gap["completed_skills"]
    assert "Excel" in gap["completed_skills"]
    assert any(s in gap["missing_skills"] for s in ["Power BI", "Tableau", "Statistics"])


def test_scenario_3_ece_embedded_systems_recommendations(client):
    headers = _register_and_login_student(
        client,
        email="ece_embedded@example.com",
        department="ECE",
        specialization="Embedded & VLSI",
        technical_skills="C, Microcontrollers",
    )
    res = client.get("/api/careers/recommendations", headers=headers)
    assert res.status_code == 200
    data = res.json()
    titles = [r["title"] for r in data["recommended_job_roles"]]
    assert "Embedded Systems Engineer" in titles
    assert any(r in titles for r in ["VLSI Design Engineer", "IoT Developer", "Firmware Engineer"])


def test_scenario_4_eee_branch_recommendations(client):
    headers = _register_and_login_student(
        client,
        email="eee_power@example.com",
        department="EEE",
        technical_skills="Power Electronics, MATLAB",
    )
    res = client.get("/api/careers/recommendations", headers=headers)
    assert res.status_code == 200
    titles = [r["title"] for r in res.json()["recommended_job_roles"]]
    assert any(
        r in titles
        for r in ["Electrical Design Engineer", "Power Systems Engineer", "Control Systems Engineer"]
    )


def test_scenario_5_mechanical_branch_recommendations(client):
    headers = _register_and_login_student(
        client,
        email="mech_cad@example.com",
        department="Mechanical Engineering",
        technical_skills="AutoCAD, SolidWorks",
    )
    res = client.get("/api/careers/recommendations", headers=headers)
    assert res.status_code == 200
    titles = [r["title"] for r in res.json()["recommended_job_roles"]]
    assert any(
        r in titles
        for r in ["Mechanical Design Engineer", "CAD Engineer", "Manufacturing Engineer"]
    )


def test_scenario_6_civil_branch_recommendations(client):
    headers = _register_and_login_student(
        client,
        email="civil_struct@example.com",
        department="Civil Engineering",
        technical_skills="AutoCAD, Surveying",
    )
    res = client.get("/api/careers/recommendations", headers=headers)
    assert res.status_code == 200
    titles = [r["title"] for r in res.json()["recommended_job_roles"]]
    assert any(
        r in titles
        for r in ["Civil Site Engineer", "Structural Design Engineer", "BIM Engineer"]
    )


def test_scenario_7_cross_branch_selection_is_supported(client):
    headers = _register_and_login_student(
        client,
        email="mech_to_fullstack@example.com",
        department="Mechanical",
        technical_skills="HTML, CSS, Git",
    )
    # Mechanical student freely selects Full Stack Developer
    sel = client.post(
        "/api/careers/target-role",
        headers=headers,
        json={"target_role": "Full Stack Developer", "preferred_domain": "Web Development"},
    )
    assert sel.status_code == 200
    data = sel.json()
    assert data["student_summary"]["target_job_role"] == "Full Stack Developer"
    assert data["target_role_details"]["title"] == "Full Stack Developer"
    assert data["target_role_details"]["is_cross_branch"] is True
    assert data["target_role_details"]["is_target_role"] is True
    assert "HTML" in data["skill_gap_analysis"]["completed_skills"]


def test_scenario_8_student_without_target_role_gets_recommendations(client):
    headers = _register_and_login_student(
        client,
        email="no_target@example.com",
        department="IT",
        technical_skills="SQL, Python",
        target_job_role=None,
        career_goal=None,
    )
    res = client.get("/api/careers/recommendations", headers=headers)
    assert res.status_code == 200
    data = res.json()
    assert data["student_summary"]["target_job_role"] is None
    assert data["target_role_details"] is None
    assert len(data["recommended_job_roles"]) >= 4
    assert len(data["next_skills_to_learn"]) >= 1


def test_scenario_9_incomplete_profile_prompts_completion(client):
    headers = _register_and_login_student(
        client,
        email="incomplete@example.com",
        degree=None,
        department=None,
        specialization=None,
        graduation_year=None,
        technical_skills=None,
        target_job_role=None,
        career_goal=None,
        preferred_domain=None,
    )
    res = client.get("/api/careers/recommendations", headers=headers)
    assert res.status_code == 200
    data = res.json()
    comp = data["profile_completeness"]
    assert comp["is_complete"] is False
    assert comp["completion_percent"] < 100
    assert "Academic Branch / Department" in comp["missing_fields"]
    assert len(data["recommended_job_roles"]) >= 1


def test_scenario_10_changing_career_goal_updates_skills_and_roadmap(client):
    headers = _register_and_login_student(
        client,
        email="switcher@example.com",
        department="ECE",
        technical_skills="C, Python, SQL",
        target_job_role="Embedded Systems Engineer",
    )
    first = client.get("/api/careers/recommendations", headers=headers).json()
    assert first["skill_gap_analysis"]["target_role"] == "Embedded Systems Engineer"

    # Switch goal to Data Analyst
    switched = client.post(
        "/api/careers/target-role",
        headers=headers,
        json={"target_role": "Data Analyst"},
    )
    assert switched.status_code == 200
    sec = switched.json()
    assert sec["skill_gap_analysis"]["target_role"] == "Data Analyst"
    assert any(s in sec["skill_gap_analysis"]["missing_skills"] for s in ["Excel", "Power BI", "Tableau"])

    # Switch to Embedded Systems Engineer and verify domain-aware roadmap generation
    client.post(
        "/api/careers/target-role",
        headers=headers,
        json={"target_role": "Embedded Systems Engineer"},
    )
    rm_res = client.post(
        "/api/roadmaps/generate",
        headers=headers,
        json={"roadmap_type": "job_preparation", "target": "Embedded Systems Engineer", "duration_weeks": 8},
    )
    assert rm_res.status_code == 201
    rm = rm_res.json()
    assert rm["target_job_or_skill"] == "Embedded Systems Engineer"
    assert len(rm["phases"]) >= 6


def test_scenario_11_completing_missing_skill_updates_skill_gap(client):
    headers = _register_and_login_student(
        client,
        email="progress_skill@example.com",
        department="CSE",
        technical_skills="Core Java, SQL",
        target_job_role="Java Developer",
    )
    before = client.get("/api/careers/skill-gaps", headers=headers).json()
    assert "Spring Boot" in before["missing_skills"]
    before_pct = before["completion_percent"]

    upd = client.post(
        "/api/careers/skills/status",
        headers=headers,
        json={"skill_name": "Spring Boot", "status": "completed"},
    )
    assert upd.status_code == 200
    after = upd.json()["skill_gap_analysis"]
    assert "Spring Boot" in after["completed_skills"]
    assert "Spring Boot" not in after["missing_skills"]
    assert after["completion_percent"] > before_pct


def test_scenario_12_auth_and_user_isolation_and_role_comparison(client):
    # Unauthenticated access rejected
    unauth = client.get("/api/careers/recommendations")
    assert unauth.status_code in (401, 403)

    headers_a = _register_and_login_student(
        client,
        email="usera@example.com",
        department="CSE",
        technical_skills="Java, Spring Boot",
        target_job_role="Java Developer",
    )
    headers_b = _register_and_login_student(
        client,
        email="userb@example.com",
        department="Civil",
        technical_skills="AutoCAD, Surveying",
        target_job_role="Civil Site Engineer",
    )

    rec_a = client.get("/api/careers/recommendations", headers=headers_a).json()
    rec_b = client.get("/api/careers/recommendations", headers=headers_b).json()

    assert rec_a["student_summary"]["normalized_branch"] == "CSE"
    assert rec_a["skill_gap_analysis"]["target_role"] == "Java Developer"
    assert rec_b["student_summary"]["normalized_branch"] == "CE"
    assert rec_b["skill_gap_analysis"]["target_role"] == "Civil Site Engineer"
    assert "Java Developer" != rec_b["skill_gap_analysis"]["target_role"]

    # Role detail + comparison endpoint check
    roles = client.get("/api/careers/roles", headers=headers_a).json()
    assert len(roles) >= 10
    r1, r2 = roles[0]["id"], roles[1]["id"]
    detail = client.get(f"/api/careers/roles/{r1}/skills", headers=headers_a)
    assert detail.status_code == 200
    comp = client.get(f"/api/careers/roles/compare?role_ids={r1},{r2}", headers=headers_a)
    assert comp.status_code == 200
    assert len(comp.json()["roles"]) == 2


def test_profile_skills_sync_to_skill_analysis_and_auto_create_roadmap(client):
    headers = _register_and_login_student(
        client,
        email="autosync@example.com",
        department="ECE",
        technical_skills="C, Embedded C, Verilog: Proficient, CustomPCBTool",
        non_technical_skills="Technical Writing",
        target_job_role="Embedded Systems Engineer",
        career_goal="Firmware & Embedded Systems Lead",
    )

    # 1. Profile skills appear automatically in Recorded Skills for Skill Analysis (/api/v1/skills/mine)
    mine_res = client.get("/api/v1/skills/mine", headers=headers)
    assert mine_res.status_code == 200
    by_name = {row["name"].lower(): row for row in mine_res.json()}
    assert "c" in by_name
    assert "embedded c" in by_name
    assert by_name["verilog"]["proficiency"] == 4
    assert "custompcbtool" in by_name
    assert "technical writing" in by_name

    # 2. Personalized roadmap is created automatically from profile target job / career goal
    rm_res = client.get("/api/roadmaps", headers=headers)
    assert rm_res.status_code == 200
    roadmaps = rm_res.json()
    assert len(roadmaps) == 1
    assert roadmaps[0]["target_job_or_skill"] == "Embedded Systems Engineer"
    assert len(roadmaps[0]["phases"]) >= 6

    # Repeated GET /api/roadmaps does not duplicate the auto-created roadmap
    rm_res_again = client.get("/api/roadmaps", headers=headers)
    assert rm_res_again.status_code == 200
    assert len(rm_res_again.json()) == 1

    # Updating target_job_role / career_goal automatically creates a roadmap for the new goal
    upd = client.put(
        "/api/student/profile",
        headers=headers,
        json={
            "target_job_role": "VLSI Design Engineer",
            "career_goal": "ASIC RTL Verification",
        },
    )
    assert upd.status_code == 200
    rm_after = client.get("/api/roadmaps", headers=headers).json()
    targets = {rm["target_job_or_skill"] for rm in rm_after}
    assert "Embedded Systems Engineer" in targets
    assert "VLSI Design Engineer" in targets
