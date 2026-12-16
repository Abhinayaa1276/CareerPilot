"""Comprehensive Module 1 tests: registration, Gmail SMTP verification, login, reset, dashboards."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import re

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.email_verification import EmailVerificationToken
from app.models.password_reset import PasswordResetToken
from app.models.user import User


def _student_payload(email: str = "ananya@example.com") -> dict:
    return {
        "full_name": "Ananya Verma",
        "email": email,
        "phone_number": "+91 9876543210",
        "password": "Password123!",
        "confirm_password": "Password123!",
        "college_name": "National Institute of Tech",
        "university": "State Technical University",
        "degree": "B.Tech",
        "department": "Computer Science",
        "academic_year": "3rd Year",
        "graduation_year": 2027,
        "cgpa": 8.9,
    }


def _configure_fake_aiosmtplib(monkeypatch):
    sent_messages = []

    async def fake_send(msg, **kwargs):
        sent_messages.append((msg, kwargs))

    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setattr(settings, "SMTP_PORT", 587)
    monkeypatch.setattr(settings, "SMTP_USER", "careerpilot.test@gmail.com")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "abcd1234efgh5678")
    monkeypatch.setattr(settings, "SMTP_FROM_EMAIL", "careerpilot.test@gmail.com")
    monkeypatch.setattr(settings, "SMTP_USE_TLS", True)
    monkeypatch.setattr(settings, "SMTP_USE_SSL", False)
    monkeypatch.setattr("app.services.email_service.aiosmtplib.send", fake_send)
    return sent_messages


def _register_and_verify_student(client, _sent_messages=None, email: str = "ananya@example.com") -> tuple[dict, str]:
    res = client.post("/api/auth/student/register", json=_student_payload(email))
    assert res.status_code == 201
    user = res.json()
    assert user["email_verified"] is True
    return user, ""


def test_student_registration_allows_immediate_login_without_email_verification(client, monkeypatch):
    # Registration works even without SMTP verification enabled
    monkeypatch.setattr(settings, "SMTP_USER", None)
    monkeypatch.setattr(settings, "SMTP_PASSWORD", None)

    # Mismatched passwords & short password rejected
    bad = _student_payload()
    bad["confirm_password"] = "Different123!"
    assert client.post("/api/auth/student/register", json=bad).status_code == 422

    short = _student_payload()
    short["password"] = "short"
    short["confirm_password"] = "short"
    assert client.post("/api/auth/student/register", json=short).status_code == 422

    # Register student -> ready for immediate login
    res = client.post("/api/auth/student/register", json=_student_payload())
    assert res.status_code == 201
    user = res.json()
    assert user["role"] == "student"
    assert user["email_verified"] is True

    # Duplicate email prevented
    dup = client.post("/api/auth/student/register", json=_student_payload("ANANYA@example.com"))
    assert dup.status_code == 409

    # Student can log in immediately without email verification
    ok_login = client.post(
        "/api/auth/student/login",
        json={"email": "ananya@example.com", "password": "Password123!"},
    )
    assert ok_login.status_code == 200


def test_expired_and_invalid_reset_tokens_rejected(client, monkeypatch):
    sent_messages = _configure_fake_aiosmtplib(monkeypatch)
    client.post("/api/auth/student/register", json=_student_payload("expired@example.com"))

    # Trigger forgot password then expire the reset token
    client.post("/api/auth/forgot-password", json={"email": "expired@example.com"})
    reset_body = sent_messages[-1][0].get_body(preferencelist=("plain",)).get_content()
    reset_token = re.search(r"reset-password\?token=([A-Za-z0-9_\-]+)", reset_body).group(1)

    with SessionLocal() as db:
        reset_rec = db.query(PasswordResetToken).first()
        reset_rec.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()

    exp_validate = client.get("/api/auth/reset-password/validate", params={"token": reset_token})
    assert exp_validate.status_code == 400

    invalid_validate = client.get(
        "/api/auth/reset-password/validate",
        params={"token": "invalid-unknown-token-1234"},
    )
    assert invalid_validate.status_code == 400

    exp_reset = client.post(
        "/api/auth/reset-password",
        json={
            "token": reset_token,
            "new_password": "NewPassword123!",
            "confirm_password": "NewPassword123!",
        },
    )
    assert exp_reset.status_code == 400


def test_student_login_profile_and_dashboard_stats(client, monkeypatch):
    sent_messages = _configure_fake_aiosmtplib(monkeypatch)
    _register_and_verify_student(client, sent_messages)

    login_res = client.post(
        "/api/auth/student/login",
        json={"email": "ananya@example.com", "password": "Password123!", "remember_me": True},
    )
    assert login_res.status_code == 200
    headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    assert client.get("/api/admin/students", headers=headers).status_code == 403
    assert client.get("/api/admin/dashboard/stats", headers=headers).status_code == 403

    prof_res = client.get("/api/student/profile", headers=headers)
    assert prof_res.status_code == 200
    assert prof_res.json()["department"] == "Computer Science"
    assert prof_res.json()["cgpa"] == 8.9

    upd_res = client.put(
        "/api/student/profile",
        json={
            "target_job_role": "Backend Engineer",
            "career_goal": "Backend Engineer",
            "technical_skills": "Python, FastAPI, SQL",
            "non_technical_skills": "Communication, Teamwork",
        },
        headers=headers,
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["target_job_role"] == "Backend Engineer"

    stats_res = client.get("/api/student/dashboard/stats", headers=headers)
    assert stats_res.status_code == 200
    assert stats_res.json()["total_skills"] == 5


def test_forgot_and_reset_password_aiosmtplib_confirmation_and_single_use(client, monkeypatch):
    sent_messages = _configure_fake_aiosmtplib(monkeypatch)
    _register_and_verify_student(client, sent_messages)

    # Unregistered email still returns generic 200 without revealing registration status
    unknown = client.post("/api/auth/forgot-password", json={"email": "nobody@example.com"})
    assert unknown.status_code == 200
    assert len(sent_messages) == 0

    forgot_res = client.post("/api/auth/forgot-password", json={"email": "ananya@example.com"})
    assert forgot_res.status_code == 200
    assert len(sent_messages) == 1

    email_body = sent_messages[0][0].get_body(preferencelist=("plain",)).get_content()
    raw_token = re.search(r"reset-password\?token=([A-Za-z0-9_\-]+)", email_body).group(1)

    validate_res = client.get("/api/auth/reset-password/validate", params={"token": raw_token})
    assert validate_res.status_code == 200
    validate_data = validate_res.json()
    assert validate_data["valid"] is True
    assert validate_data["masked_email"] == "an***a@example.com"
    assert validate_data["role"] == "student"

    reset_res = client.post(
        "/api/auth/reset-password",
        json={
            "token": raw_token,
            "new_password": "NewStrongPassword123!",
            "confirm_password": "NewStrongPassword123!",
        },
    )
    assert reset_res.status_code == 200
    # Confirmation email sent after successful reset
    assert len(sent_messages) == 2
    assert "Confirmation" in sent_messages[1][0]["Subject"]

    # Token must be single-use (both validation check and submission rejected)
    post_use_validate = client.get("/api/auth/reset-password/validate", params={"token": raw_token})
    assert post_use_validate.status_code == 400

    reuse_res = client.post(
        "/api/auth/reset-password",
        json={
            "token": raw_token,
            "new_password": "AnotherPassword123!",
            "confirm_password": "AnotherPassword123!",
        },
    )
    assert reuse_res.status_code == 400

    # Old password fails, new password works
    assert client.post(
        "/api/auth/student/login",
        json={"email": "ananya@example.com", "password": "Password123!"},
    ).status_code == 401

    assert client.post(
        "/api/auth/student/login",
        json={"email": "ananya@example.com", "password": "NewStrongPassword123!"},
    ).status_code == 200


def test_admin_login_student_management_and_stats(client, monkeypatch):
    sent_messages = _configure_fake_aiosmtplib(monkeypatch)
    user, _ = _register_and_verify_student(client, sent_messages)
    student_id = user["id"]

    assert client.post(
        "/api/auth/admin/login",
        json={"email": "ananya@example.com", "password": "Password123!"},
    ).status_code == 403

    with SessionLocal() as db:
        db.add(
            User(
                full_name="System Admin",
                email="sysadmin@example.com",
                password_hash=hash_password("AdminSecret123!"),
                role="admin",
                is_active=True,
                email_verified=True,
            )
        )
        db.commit()

    admin_login = client.post(
        "/api/auth/admin/login",
        json={"email": "sysadmin@example.com", "password": "AdminSecret123!"},
    )
    assert admin_login.status_code == 200
    headers = {"Authorization": f"Bearer {admin_login.json()['access_token']}"}

    list_res = client.get(
        "/api/admin/students",
        params={"search": "Ananya", "department": "Computer Science", "graduation_year": 2027},
        headers=headers,
    )
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1

    deact_res = client.patch(
        f"/api/admin/students/{student_id}/status",
        json={"is_active": False},
        headers=headers,
    )
    assert deact_res.status_code == 200
    assert deact_res.json()["is_active"] is False

    assert client.post(
        "/api/auth/student/login",
        json={"email": "ananya@example.com", "password": "Password123!"},
    ).status_code == 403

    stats_res = client.get("/api/admin/dashboard/stats", headers=headers)
    assert stats_res.status_code == 200
    assert stats_res.json()["total_registered_students"] == 1
    assert stats_res.json()["active_students"] == 0


def test_multi_user_dynamic_forgot_password_routing_and_isolation(client, monkeypatch):
    sent_messages = _configure_fake_aiosmtplib(monkeypatch)
    # Intentionally set SMTP_FROM_EMAIL to something else to verify SMTP_USER remains the sender
    monkeypatch.setattr(settings, "SMTP_FROM_EMAIL", "alias.ignored@example.com")

    # User A registers & verifies
    _register_and_verify_student(client, sent_messages, email="usera@example.com")

    # User B registers via v1 (unverified student) and Admin C exists too
    with SessionLocal() as db:
        db.add(
            User(
                full_name="User Beta",
                email="userb@example.com",
                password_hash=hash_password("BetaOld123!"),
                role="student",
                is_active=True,
                email_verified=False,
            )
        )
        db.add(
            User(
                full_name="Admin Gamma",
                email="admin.gamma@example.com",
                password_hash=hash_password("GammaOld123!"),
                role="admin",
                is_active=True,
                email_verified=True,
            )
        )
        db.commit()

    before_count = len(sent_messages)

    # 1. User A requests reset -> recipient must strictly be usera@example.com, sender must be SMTP_USER
    r_a = client.post("/api/auth/forgot-password", json={"email": "  USERA@example.com "})
    assert r_a.status_code == 200
    assert len(sent_messages) == before_count + 1
    msg_a, kw_a = sent_messages[-1]
    assert msg_a["To"] == "usera@example.com"
    assert kw_a["recipients"] == ["usera@example.com"]
    assert kw_a["sender"] == "careerpilot.test@gmail.com"
    assert kw_a["username"] == "careerpilot.test@gmail.com"
    token_a = re.search(
        r"reset-password\?token=([A-Za-z0-9_\-]+)",
        msg_a.get_body(preferencelist=("plain",)).get_content(),
    ).group(1)

    # 2. User B requests reset -> recipient must strictly be userb@example.com, sender stays SMTP_USER
    r_b = client.post("/api/auth/forgot-password", json={"email": "userb@example.com"})
    assert r_b.status_code == 200
    assert len(sent_messages) == before_count + 2
    msg_b, kw_b = sent_messages[-1]
    assert msg_b["To"] == "userb@example.com"
    assert kw_b["recipients"] == ["userb@example.com"]
    assert kw_b["sender"] == "careerpilot.test@gmail.com"
    token_b = re.search(
        r"reset-password\?token=([A-Za-z0-9_\-]+)",
        msg_b.get_body(preferencelist=("plain",)).get_content(),
    ).group(1)
    assert token_a != token_b

    # 3. Unknown email returns generic 200 and sends zero emails
    r_unknown = client.post("/api/auth/forgot-password", json={"email": "notfound@example.com"})
    assert r_unknown.status_code == 200
    assert len(sent_messages) == before_count + 2

    # 4. Resetting with token_a ONLY changes User A's password (not User B's)
    assert (
        client.post(
            "/api/auth/reset-password",
            json={
                "token": token_a,
                "new_password": "AlphaNewPassword123!",
                "confirm_password": "AlphaNewPassword123!",
            },
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/auth/student/login",
            json={"email": "usera@example.com", "password": "AlphaNewPassword123!"},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/auth/student/login",
            json={"email": "userb@example.com", "password": "AlphaNewPassword123!"},
        ).status_code
        == 401
    )

    # 5. User B resets independently with token_b, marks verified, and signs in with new password
    assert (
        client.post(
            "/api/auth/reset-password",
            json={
                "token": token_b,
                "new_password": "BetaNewPassword123!",
                "confirm_password": "BetaNewPassword123!",
            },
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/auth/student/login",
            json={"email": "userb@example.com", "password": "BetaNewPassword123!"},
        ).status_code
        == 200
    )

    # 6. Admin reset confirmation email links to /admin-login and sends to admin.gamma@example.com
    assert client.post("/api/auth/forgot-password", json={"email": "admin.gamma@example.com"}).status_code == 200
    msg_admin, kw_admin = sent_messages[-1]
    assert kw_admin["recipients"] == ["admin.gamma@example.com"]
    token_admin = re.search(
        r"reset-password\?token=([A-Za-z0-9_\-]+)",
        msg_admin.get_body(preferencelist=("plain",)).get_content(),
    ).group(1)
    assert (
        client.post(
            "/api/auth/reset-password",
            json={
                "token": token_admin,
                "new_password": "GammaNewPassword123!",
                "confirm_password": "GammaNewPassword123!",
            },
        ).status_code
        == 200
    )
    confirm_msg, confirm_kw = sent_messages[-1]
    assert confirm_kw["recipients"] == ["admin.gamma@example.com"]
    assert "/admin-login" in confirm_msg.get_body(preferencelist=("plain",)).get_content()
