"""Comprehensive tests for CareerPilot Admin Dashboard enhancements, RBAC, Support Inbox, Verification, Catalogs, Monitoring, and Audit Logging."""
from __future__ import annotations

import json

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.module2 import AgentExecutionLog
from app.models.user import StudentProfile, User


def _create_admin(email: str, admin_role: str = "super_admin", password: str = "AdminPass123!") -> int:
    db = SessionLocal()
    try:
        user = User(
            full_name=f"Admin {admin_role}",
            email=email,
            password_hash=hash_password(password),
            role="admin",
            admin_role=admin_role,
            is_active=True,
            email_verified=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user.id
    finally:
        db.close()


def _login_admin(client, email: str, password: str = "AdminPass123!") -> tuple[dict[str, str], dict]:
    resp = client.post("/api/auth/admin/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    return {"Authorization": f"Bearer {body['access_token']}"}, body["user"]


def _register_and_login_student(client, email: str = "student_admin_test@example.com") -> tuple[dict[str, str], int]:
    reg = client.post(
        "/api/auth/student/register",
        json={
            "full_name": "Student Tester",
            "email": email,
            "phone_number": "9876543210",
            "password": "StudentPass123!",
            "confirm_password": "StudentPass123!",
            "college_name": "ABC Tech",
            "university": "State Univ",
            "degree": "B.Tech",
            "department": "CSE",
            "academic_year": "3rd Year",
            "graduation_year": 2027,
            "cgpa": 8.4,
        },
    )
    assert reg.status_code == 201, reg.text
    login = client.post(
        "/api/auth/student/login",
        json={"email": email, "password": "StudentPass123!", "remember_me": False},
    )
    assert login.status_code == 200, login.text
    body = login.json()
    return {"Authorization": f"Bearer {body['access_token']}"}, body["user"]["id"]


def test_rbac_enforcement_denied_audit_and_anti_lockout(client):
    super_id = _create_admin("super@careerpilot.dev", "super_admin")
    content_id = _create_admin("content@careerpilot.dev", "content_manager")
    support_id = _create_admin("support@careerpilot.dev", "support_manager")
    assess_id = _create_admin("assess@careerpilot.dev", "assessment_manager")
    viewer_id = _create_admin("viewer@careerpilot.dev", "analytics_viewer")
    assert super_id and content_id and support_id and assess_id and viewer_id

    student_headers, _ = _register_and_login_student(client)
    super_headers, super_user = _login_admin(client, "super@careerpilot.dev")
    content_headers, _ = _login_admin(client, "content@careerpilot.dev")
    support_headers, _ = _login_admin(client, "support@careerpilot.dev")
    assess_headers, _ = _login_admin(client, "assess@careerpilot.dev")
    viewer_headers, _ = _login_admin(client, "viewer@careerpilot.dev")

    assert super_user["admin_role"] == "super_admin"
    assert "admin:manage" in super_user["permissions"]

    # Student cannot access any admin route
    assert client.get("/api/admin/dashboard/stats", headers=student_headers).status_code == 403
    assert client.get("/api/admin/audit-logs", headers=student_headers).status_code == 403

    # Content Manager cannot access students, support, or audit logs, but can access resources & analytics
    assert client.get("/api/admin/students", headers=content_headers).status_code == 403
    assert client.get("/api/admin/support-requests", headers=content_headers).status_code == 403
    assert client.get("/api/admin/audit-logs", headers=content_headers).status_code == 403
    assert client.get("/api/admin/resources", headers=content_headers).status_code == 200

    # Support Manager can access support inbox, cannot access students PII or coding questions
    assert client.get("/api/admin/support-requests", headers=support_headers).status_code == 200
    assert client.get("/api/admin/students", headers=support_headers).status_code == 403
    assert client.get("/api/admin/coding/questions", headers=support_headers).status_code == 403

    # Assessment Manager can manage coding & quiz bank, cannot modify branches or students
    assert client.get("/api/admin/quiz-questions", headers=assess_headers).status_code == 200
    assert client.get("/api/admin/coding/questions", headers=assess_headers).status_code == 200
    assert (
        client.post(
            "/api/admin/branches",
            json={"code": "TST", "name": "Test Branch"},
            headers=assess_headers,
        ).status_code
        == 403
    )

    # Analytics Viewer is strictly read-only
    assert client.get("/api/admin/analytics/overview", headers=viewer_headers).status_code == 200
    assert client.get("/api/admin/monitoring/system-health", headers=viewer_headers).status_code == 200
    assert client.get("/api/admin/students", headers=viewer_headers).status_code == 403
    assert (
        client.post(
            "/api/admin/resources",
            json={"title": "Blocked", "url": "https://example.com"},
            headers=viewer_headers,
        ).status_code
        == 403
    )

    # Denied permission attempts were recorded in AdminAuditLog
    denied_logs = client.get("/api/admin/audit-logs?status=denied", headers=super_headers)
    assert denied_logs.status_code == 200
    assert denied_logs.json()["total"] >= 4

    # Super Admin cannot demote the last active Super Admin
    demote_last = client.patch(
        f"/api/admin/rbac/admins/{super_id}",
        json={"admin_role": "analytics_viewer"},
        headers=super_headers,
    )
    assert demote_last.status_code == 400
    assert "last active Super Admin" in demote_last.json()["detail"]

    # Super Admin can promote/update another admin role and audit log records it
    assign_res = client.patch(
        f"/api/admin/rbac/admins/{viewer_id}",
        json={"admin_role": "support_manager"},
        headers=super_headers,
    )
    assert assign_res.status_code == 200
    assert assign_res.json()["admin_role"] == "support_manager"


def test_support_inbox_and_student_isolation_of_internal_notes(client):
    _create_admin("super@careerpilot.dev", "super_admin")
    support_id = _create_admin("support@careerpilot.dev", "support_manager")
    super_headers, _ = _login_admin(client, "super@careerpilot.dev")
    support_headers, _ = _login_admin(client, "support@careerpilot.dev")

    student_a_headers, _ = _register_and_login_student(client, "student_a@example.com")
    student_b_headers, _ = _register_and_login_student(client, "student_b@example.com")

    # Student A creates a support ticket; anonymous homepage user creates a contact inquiry
    t_resp = client.post(
        "/api/support",
        json={
            "subject": "Compiler Timeout Issue",
            "category": "Technical Issue",
            "description": "Java submission keeps timing out on problem #2.",
        },
        headers=student_a_headers,
    )
    assert t_resp.status_code == 201, t_resp.text
    ticket_id = t_resp.json()["id"]

    c_resp = client.post(
        "/api/contact",
        json={
            "full_name": "Prospective Learner",
            "email": "visitor@example.com",
            "subject": "Syllabus Coverage Question",
            "message": "Do you cover GATE EC syllabus?",
        },
    )
    assert c_resp.status_code == 201, c_resp.text
    contact_id = c_resp.json()["data"]["id"]

    # Support manager lists unified inbox
    inbox = client.get("/api/admin/support-requests", headers=support_headers)
    assert inbox.status_code == 200
    data = inbox.json()
    assert data["summary"]["total"] == 2
    assert data["summary"]["open"] == 2

    # Update ticket with internal note & assignment & resolved status
    upd_ticket = client.patch(
        f"/api/admin/support-requests/support_ticket/{ticket_id}",
        json={
            "status": "resolved",
            "assigned_to_id": support_id,
            "admin_notes": "INTERNAL ONLY: Raised sandbox JDK timeout check.",
        },
        headers=support_headers,
    )
    assert upd_ticket.status_code == 200
    assert upd_ticket.json()["status"] == "resolved"
    assert upd_ticket.json()["resolved_at"] is not None
    assert "INTERNAL ONLY" in upd_ticket.json()["admin_notes"]

    # Update contact inquiry status
    upd_contact = client.patch(
        f"/api/admin/support-requests/contact_inquiry/{contact_id}",
        json={"status": "in_progress", "admin_notes": "Internal follow-up queued."},
        headers=support_headers,
    )
    assert upd_contact.status_code == 200
    assert upd_contact.json()["status"] == "in_progress"

    # Student A must NOT see admin_notes or assigned_to_id on their support list
    student_a_tickets = client.get("/api/support", headers=student_a_headers).json()
    assert len(student_a_tickets) == 1
    assert student_a_tickets[0]["status"] == "resolved"
    assert "admin_notes" not in student_a_tickets[0]
    assert "assigned_to_id" not in student_a_tickets[0]

    # Student B must NOT see Student A's support ticket
    assert client.get("/api/support", headers=student_b_headers).json() == []

    # Verify audit log tracked support updates
    audit_res = client.get("/api/admin/audit-logs?action=update_support_request", headers=super_headers)
    assert audit_res.status_code == 200
    assert audit_res.json()["total"] == 2


def test_resource_verification_url_security_and_catalog_crud(client):
    _create_admin("super@careerpilot.dev", "super_admin")
    content_headers, _ = _login_admin(client, "content@careerpilot.dev") if False else _login_admin(client, "super@careerpilot.dev")
    _create_admin("content@careerpilot.dev", "content_manager")
    cm_headers, _ = _login_admin(client, "content@careerpilot.dev")
    am_id = _create_admin("assess@careerpilot.dev", "assessment_manager")
    assert am_id
    am_headers, _ = _login_admin(client, "assess@careerpilot.dev")

    # Reject dangerous javascript: URL
    bad_res = client.post(
        "/api/admin/resources",
        json={"title": "XSS Attempt", "url": "javascript:alert(1)"},
        headers=cm_headers,
    )
    assert bad_res.status_code == 422

    # Create valid HTTP resource -> initially unverified
    good_res = client.post(
        "/api/admin/resources",
        json={
            "title": "Official Python Tutorial",
            "url": "https://docs.python.org/3/tutorial/",
            "resource_type": "documentation",
            "related_branch": "CSE",
            "topic": "Python",
            "difficulty": "beginner",
            "provider": "PSF",
        },
        headers=cm_headers,
    )
    assert good_res.status_code == 201, good_res.text
    res_id = good_res.json()["id"]
    assert good_res.json()["is_verified"] is False

    # Mark verified -> sets verified_by_id and last_verified_at
    ver_res = client.patch(
        f"/api/admin/resources/{res_id}/verify",
        json={"is_verified": True, "reverify": False},
        headers=cm_headers,
    )
    assert ver_res.status_code == 200
    assert ver_res.json()["is_verified"] is True
    assert ver_res.json()["verified_by_id"] is not None
    assert ver_res.json()["last_verified_at"] is not None

    # Branch, Mapping, Role Skill & Exam Catalog CRUD
    branch_res = client.post(
        "/api/admin/branches",
        json={"code": "ROBO", "name": "Robotics Engineering", "description": "Autonomous robotics"},
        headers=cm_headers,
    )
    assert branch_res.status_code == 201
    branch_id = branch_res.json()["id"]

    assert (
        client.patch(
            f"/api/admin/branches/{branch_id}/status",
            json={"is_active": False},
            headers=cm_headers,
        ).json()["is_active"]
        is False
    )
    assert (
        client.patch(
            f"/api/admin/branches/{branch_id}/status",
            json={"is_active": True},
            headers=cm_headers,
        ).json()["is_active"]
        is True
    )

    # Bad exam official_url rejected
    bad_exam = client.post(
        "/api/admin/exams",
        json={
            "name": "Bad Exam URL",
            "description": "Invalid url test description",
            "official_url": "ftp://invalid.example.com",
        },
        headers=cm_headers,
    )
    assert bad_exam.status_code == 422

    exam_res = client.post(
        "/api/admin/exams",
        json={
            "name": "GATE Robotics Special (RB)",
            "category": "GATE Papers",
            "exam_code": "RB",
            "relevant_branches": ["ROBO", "ME"],
            "description": "Syllabus for Robotics & Mechatronics test.",
            "sections": ["Kinematics", "Control"],
            "syllabus": {"Kinematics": ["Forward Kinematics", "Inverse Kinematics"]},
            "official_url": "https://gate2026.iitg.ac.in/",
            "availability_period": "2026 Cycle",
        },
        headers=cm_headers,
    )
    assert exam_res.status_code == 201, exam_res.text
    exam_id = exam_res.json()["id"]
    assert client.patch(f"/api/admin/exams/{exam_id}/status", json={"is_active": False}, headers=cm_headers).json()["is_active"] is False

    # Branch mapping & role skill
    roles_data = client.get("/api/admin/branch-mappings", headers=cm_headers).json()
    first_role_id = roles_data["job_roles"][0]["id"]
    map_res = client.post(
        "/api/admin/branch-mappings",
        json={"branch_id": branch_id, "job_role_id": first_role_id, "relevance_weight": 5, "rationale": "Strong match"},
        headers=cm_headers,
    )
    assert map_res.status_code == 201
    mapping_id = map_res.json()["id"]
    assert client.delete(f"/api/admin/branch-mappings/{mapping_id}", headers=cm_headers).status_code == 200

    rs_res = client.post(
        "/api/admin/role-skills",
        json={"job_role_id": first_role_id, "skill_name": "ROS2 Navigation", "skill_group": "Robotics", "required_level": 4, "importance": 5, "learning_order": 2},
        headers=cm_headers,
    )
    assert rs_res.status_code == 201
    rs_id = rs_res.json()["id"]
    assert client.delete(f"/api/admin/role-skills/{rs_id}", headers=cm_headers).status_code == 200

    # Quiz Question Bank CRUD (assessment_manager)
    q_res = client.post(
        "/api/admin/quiz-questions",
        json={
            "topic": "SQL Indexing",
            "difficulty": "medium",
            "question_format": "mcq",
            "question_text": "Which structure commonly powers B-Tree indexes in SQL databases?",
            "options": ["Balanced Tree", "Linked List", "Stack", "Queue"],
            "correct_answer": "Balanced Tree",
            "explanation": "B-Trees keep keys sorted in balanced multi-way nodes.",
        },
        headers=am_headers,
    )
    assert q_res.status_code == 201
    q_id = q_res.json()["id"]
    assert client.patch(f"/api/admin/quiz-questions/{q_id}/status", json={"is_active": False}, headers=am_headers).json()["is_active"] is False
    assert client.delete(f"/api/admin/quiz-questions/{q_id}", headers=am_headers).status_code == 200

    # Check audit log filter by actor_email
    audit = client.get("/api/admin/audit-logs?actor_email=content@careerpilot.dev", headers=content_headers)
    assert audit.status_code == 200
    assert audit.json()["total"] >= 6


def test_overview_analytics_ai_system_health_and_admin_change_password(client):
    admin_id = _create_admin("super@careerpilot.dev", "super_admin")
    headers, _ = _login_admin(client, "super@careerpilot.dev")
    _, student_id = _register_and_login_student(client)

    # Seed one real AgentExecutionLog row to test live AI monitoring aggregation
    db = SessionLocal()
    try:
        prof = db.query(StudentProfile).filter(StudentProfile.user_id == student_id).first()
        if prof:
            prof.career_goal = "Backend Engineer"
        db.add(
            AgentExecutionLog(
                user_id=student_id,
                orchestration_id="orch-test-1",
                agent_name="job_preparation",
                intent="job_preparation",
                selected_agents_json=json.dumps(["job_preparation"]),
                execution_mode="structured_fallback",
                status="completed",
                latency_ms=42,
            )
        )
        db.commit()
    finally:
        db.close()

    stats = client.get("/api/admin/dashboard/stats", headers=headers)
    assert stats.status_code == 200
    sdata = stats.json()
    assert sdata["total_registered_students"] == 1
    assert sdata["ai_agent_executions"] == 1
    assert sdata["ai_fallback_rate"] == 100.0

    overview = client.get("/api/admin/analytics/overview", headers=headers)
    assert overview.status_code == 200
    odata = overview.json()
    assert odata["ai_execution_stats"]["total_executions"] == 1
    assert len(odata["registration_trends"]) >= 1

    ai_health = client.get("/api/admin/monitoring/ai-health", headers=headers)
    assert ai_health.status_code == 200
    assert ai_health.json()["fallback_executions"] == 1

    sys_health = client.get("/api/admin/monitoring/system-health", headers=headers)
    assert sys_health.status_code == 200
    sh = sys_health.json()
    assert sh["database"]["status"] == "healthy"
    assert "coding_sandbox" in sh
    assert "password" not in json.dumps(sh).lower()

    # Admin password change
    ch_pwd = client.post(
        "/api/auth/change-password",
        json={
            "current_password": "AdminPass123!",
            "new_password": "NewAdminPass456!",
            "confirm_new_password": "NewAdminPass456!",
        },
        headers=headers,
    )
    assert ch_pwd.status_code == 200
    _, logged_user = _login_admin(client, "super@careerpilot.dev", "NewAdminPass456!")
    assert logged_user["id"] == admin_id


def test_student_full_profile_skill_standardization_career_skills_results_and_exports(client, monkeypatch):
    import io
    import zipfile
    from app.api.routes import admin_operations

    _create_admin("super@careerpilot.dev", "super_admin")
    _create_admin("content@careerpilot.dev", "content_manager")
    super_headers, _ = _login_admin(client, "super@careerpilot.dev")
    cm_headers, _ = _login_admin(client, "content@careerpilot.dev")
    _, student_id = _register_and_login_student(client, "fullprof@example.com")

    # 1. Integrated Student Profile access & RBAC guard
    assert client.get(f"/api/admin/students/{student_id}/full-profile", headers=cm_headers).status_code == 403
    fp_res = client.get(f"/api/admin/students/{student_id}/full-profile", headers=super_headers)
    assert fp_res.status_code == 200, fp_res.text
    fp = fp_res.json()
    assert fp["student"]["email"] == "fullprof@example.com"
    assert "recorded_skills" in fp
    assert "skill_analysis" in fp
    assert "assessment_history" in fp
    assert "learning_roadmaps" in fp
    assert "study_activity" in fp
    assert "progress" in fp

    # 2. Skill standardization & duplicate overlap detection + central career-skill mapping
    car_res = client.post(
        "/api/v1/careers/",
        json={"title": "Cloud Architect", "industry": "Cloud"},
        headers=cm_headers,
    )
    assert car_res.status_code == 201
    career_id = car_res.json()["id"]

    # Known alias 'js' collides with seeded 'JavaScript' -> 409
    dup_alias = client.post(
        "/api/v1/skills/",
        json={"name": "js", "category": "Programming"},
        headers=cm_headers,
    )
    assert dup_alias.status_code == 409
    assert "JavaScript" in dup_alias.json()["detail"]

    sk1 = client.post(
        "/api/v1/skills/",
        json={"name": "Terraform   IaC", "category": "Cloud"},
        headers=cm_headers,
    )
    assert sk1.status_code == 201
    assert sk1.json()["name"] == "Terraform IaC"
    skill_id = sk1.json()["id"]

    dup_sk = client.post(
        "/api/v1/skills/",
        json={"name": "  terraform iac  ", "category": "Cloud"},
        headers=cm_headers,
    )
    assert dup_sk.status_code == 409
    assert "Terraform IaC" in dup_sk.json()["detail"]

    cs_map = client.post(
        "/api/admin/career-skills",
        json={"career_id": career_id, "skill_id": skill_id, "importance": 5, "required_level": 4},
        headers=cm_headers,
    )
    assert cs_map.status_code == 201
    mapping_id = cs_map.json()["id"]
    assert len(client.get("/api/admin/career-skills", params={"career_id": career_id}, headers=cm_headers).json()) == 1
    assert client.delete(f"/api/admin/career-skills/{mapping_id}", headers=cm_headers).status_code == 200

    # 3. Live resource verification probe (fail vs pass)
    r_created = client.post(
        "/api/admin/resources",
        json={"title": "Probe Resource", "url": "https://docs.python.org/3/", "resource_type": "documentation"},
        headers=cm_headers,
    ).json()
    res_id = r_created["id"]

    monkeypatch.setattr(
        admin_operations,
        "_probe_http_link",
        lambda url: {"reachable": False, "http_status": 404, "error": "HTTP 404"},
    )
    fail_verify = client.patch(
        f"/api/admin/resources/{res_id}/verify",
        json={"status": "verified", "run_link_check": True},
        headers=cm_headers,
    )
    assert fail_verify.status_code == 400
    assert "broken" in fail_verify.json()["detail"].lower()

    monkeypatch.setattr(
        admin_operations,
        "_probe_http_link",
        lambda url: {"reachable": True, "http_status": 200, "error": None},
    )
    ok_check = client.post(f"/api/admin/resources/{res_id}/check-link", headers=cm_headers)
    assert ok_check.status_code == 200
    assert ok_check.json()["probe"]["reachable"] is True

    # 4. Assessment Results endpoint & Reports + CSV / XLSX Export
    results = client.get("/api/admin/assessments/results", headers=super_headers)
    assert results.status_code == 200
    assert "coding_summary" in results.json()

    det_report = client.get("/api/admin/reports/detailed", params={"branch": "CSE"}, headers=super_headers)
    assert det_report.status_code == 200
    assert det_report.json()["summary"]["students_matched"] == 1

    csv_exp = client.get("/api/admin/reports/export", params={"format": "csv", "branch": "CSE"}, headers=super_headers)
    assert csv_exp.status_code == 200
    assert "text/csv" in csv_exp.headers["content-type"]
    assert "fullprof@example.com" in csv_exp.text

    xlsx_exp = client.get("/api/admin/reports/export", params={"format": "xlsx"}, headers=super_headers)
    assert xlsx_exp.status_code == 200
    assert "spreadsheetml.sheet" in xlsx_exp.headers["content-type"]
    with zipfile.ZipFile(io.BytesIO(xlsx_exp.content), "r") as zf:
        assert "xl/workbook.xml" in zf.namelist()
        assert "xl/worksheets/sheet1.xml" in zf.namelist()
