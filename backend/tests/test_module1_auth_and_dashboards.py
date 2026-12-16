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


def _register_and_verify_student(client, sent_messages, email: str = "ananya@example.com") -> dict:
    res = client.post("/api/auth/student/register", json=_student_payload(email))
    assert res.status_code == 201
    user = res.json()
    assert user["email_verified"] is False

    msg, _ = sent_messages[-1]
    body = msg.get_body(preferencelist=("plain",)).get_content()
    match = re.search(r"verify-email\?token=([A-Za-z0-9_\-]+)", body)
    assert match, "Verification link missing from email"
    token = match.group(1)

    verify_res = client.get("/api/auth/verify-email", params={"token": token})
    assert verify_res.status_code == 200
    assert verify_res.json()["email"] == email.lower()
    return user, token


def test_student_register_requires_smtp_and_verifies_email(client, monkeypatch):
    # Without SMTP configured, registration must fail cleanly with 503 (no simulation)
    monkeypatch.setattr(settings, "SMTP_USER", None)
    monkeypatch.setattr(settings, "SMTP_PASSWORD", None)
    assert client.post("/api/auth/student/register", json=_student_payload()).status_code == 503

    sent_messages = _configure_fake_aiosmtplib(monkeypatch)

    # Mismatched passwords & short password rejected
    bad = _student_payload()
    bad["confirm_password"] = "Different123!"
    assert client.post("/api/auth/student/register", json=bad).status_code == 422

    short = _student_payload()
    short["password"] = "short"
    short["confirm_password"] = "short"
    assert client.post("/api/auth/student/register", json=short).status_code == 422

    # Register student -> email_verified=False, login blocked before verification
    res = client.post("/api/auth/student/register", json=_student_payload())
    assert res.status_code == 201
    user = res.json()
    assert user["role"] == "student"
    assert user["email_verified"] is False
    assert len(sent_messages) == 1

    unverified_login = client.post(
        "/api/auth/student/login",
        json={"email": "ananya@example.com", "password": "Password123!"},
    )
    assert unverified_login.status_code == 403

    # Duplicate email prevented
    dup = client.post("/api/auth/student/register", json=_student_payload("ANANYA@example.com"))
    assert dup.status_code == 409

    # Verify email via token from email
    msg, smtp_kwargs = sent_messages[0]
    assert smtp_kwargs["hostname"] == "smtp.gmail.com"
    assert smtp_kwargs["port"] == 587
    assert smtp_kwargs["start_tls"] is True
    body = msg.get_body(preferencelist=("plain",)).get_content()
    verify_token = re.search(r"verify-email\?token=([A-Za-z0-9_\-]+)", body).group(1)

    verify_res = client.get("/api/auth/verify-email", params={"token": verify_token})
    assert verify_res.status_code == 200

    # Reusing verification token rejected
    reuse_verify = client.get("/api/auth/verify-email", params={"token": verify_token})
    assert reuse_verify.status_code == 400

    # Verified student can now log in
    ok_login = client.post(
        "/api/auth/student/login",
        json={"email": "ananya@example.com", "password": "Password123!"},
    )
    assert ok_login.status_code == 200


def test_expired_verification_and_reset_tokens_rejected(client, monkeypatch):
    sent_messages = _configure_fake_aiosmtplib(monkeypatch)
    client.post("/api/auth/student/register", json=_student_payload("expired@example.com"))
    body = sent_messages[-1][0].get_body(preferencelist=("plain",)).get_content()
    verify_token = re.search(r"verify-email\?token=([A-Za-z0-9_\-]+)", body).group(1)

    with SessionLocal() as db:
        rec = db.query(EmailVerificationToken).first()
        rec.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        user = db.get(User, rec.user_id)
        user.email_verified = True
        db.commit()

    exp_verify = client.get("/api/auth/verify-email", params={"token": verify_token})
    assert exp_verify.status_code == 400

    # Trigger forgot password then expire the reset token
    client.post("/api/auth/forgot-password", json={"email": "expired@example.com"})
    reset_body = sent_messages[-1][0].get_body(preferencelist=("plain",)).get_content()
    reset_token = re.search(r"reset-password\?token=([A-Za-z0-9_\-]+)", reset_body).group(1)

    with SessionLocal() as db:
        reset_rec = db.query(PasswordResetToken).first()
        reset_rec.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        db.commit()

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
    assert len(sent_messages) == 1  # only the initial verification email

    forgot_res = client.post("/api/auth/forgot-password", json={"email": "ananya@example.com"})
    assert forgot_res.status_code == 200
    assert len(sent_messages) == 2

    email_body = sent_messages[1][0].get_body(preferencelist=("plain",)).get_content()
    raw_token = re.search(r"reset-password\?token=([A-Za-z0-9_\-]+)", email_body).group(1)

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
    assert len(sent_messages) == 3
    assert "Confirmation" in sent_messages[2][0]["Subject"]

    # Token must be single-use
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
