"""Stage 4 authentication tests: student-only registration, admin login, /me, and logout revocation."""
from __future__ import annotations

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.user import User


def test_student_registration_always_creates_student_role(client):
    res = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Priya Nair",
            "email": "Priya.Nair@Example.com",
            "password": "StrongPassword123!",
            "role": "admin",  # extra field must be ignored; API cannot register admins
        },
    )
    assert res.status_code == 201
    user = res.json()
    assert user["email"] == "priya.nair@example.com"
    assert user["role"] == "student"

    # Duplicate email (different casing) rejected
    dup = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Priya Clone",
            "email": "PRIYA.NAIR@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert dup.status_code == 409


def test_login_me_and_logout_token_revocation(client):
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Arjun Mehta",
            "email": "arjun@example.com",
            "password": "Password123!",
        },
    )

    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "arjun@example.com", "password": "Password123!"},
    )
    assert login_res.status_code == 200
    body = login_res.json()
    token = body["access_token"]
    assert body["token_type"] == "bearer"
    assert body["user"]["role"] == "student"

    headers = {"Authorization": f"Bearer {token}"}
    me_res = client.get("/api/v1/auth/me", headers=headers)
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "arjun@example.com"

    # Student cannot access admin-only endpoint
    admin_attempt = client.post(
        "/api/v1/careers/",
        json={"title": "Data Scientist"},
        headers=headers,
    )
    assert admin_attempt.status_code == 403

    # Logout revokes the token server-side
    logout_res = client.post("/api/v1/auth/logout", headers=headers)
    assert logout_res.status_code == 200

    me_after = client.get("/api/v1/auth/me", headers=headers)
    assert me_after.status_code == 401


def test_admin_login_and_admin_route_access(client):
    with SessionLocal() as db:
        admin = User(
            full_name="Platform Admin",
            email="admin@example.com",
            password_hash=hash_password("AdminSecret123!"),
            role="admin",
            is_active=True,
        )
        db.add(admin)
        db.commit()

    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "AdminSecret123!"},
    )
    assert login_res.status_code == 200
    data = login_res.json()
    assert data["user"]["role"] == "admin"

    headers = {"Authorization": f"Bearer {data['access_token']}"}
    career_res = client.post(
        "/api/v1/careers/",
        json={"title": "Machine Learning Engineer", "industry": "Technology"},
        headers=headers,
    )
    assert career_res.status_code == 201
    assert career_res.json()["title"] == "Machine Learning Engineer"
