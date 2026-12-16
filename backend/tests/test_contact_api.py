"""Contact inquiry API and SQLite persistence tests."""
from __future__ import annotations

from app.core.database import SessionLocal
from app.models.contact import ContactInquiry


def test_submit_valid_contact_inquiry_and_multiple_submissions(client):
    payload_1 = {
        "full_name": "Abhinaya",
        "email": "example@gmail.com",
        "subject": "Career Guidance",
        "message": "I want to know more about CareerPilot.",
    }
    res_1 = client.post("/api/contact", json=payload_1)
    assert res_1.status_code == 201
    body_1 = res_1.json()
    assert body_1["success"] is True
    assert body_1["message"] == "Your inquiry has been submitted successfully."
    assert body_1["data"]["id"] == 1
    assert body_1["data"]["full_name"] == "Abhinaya"
    assert body_1["data"]["email"] == "example@gmail.com"
    assert body_1["data"]["subject"] == "Career Guidance"
    assert body_1["data"]["message"] == "I want to know more about CareerPilot."
    assert body_1["data"]["created_at"] is not None

    payload_2 = {
        "full_name": "Rahul Sharma",
        "email": "rahul@example.com",
        "subject": "Roadmap Question",
        "message": "How do skill assessments map to roadmaps?",
    }
    res_2 = client.post("/api/contact", json=payload_2)
    assert res_2.status_code == 201
    assert res_2.json()["data"]["id"] == 2

    with SessionLocal() as db:
        rows = db.query(ContactInquiry).order_by(ContactInquiry.id.asc()).all()
        assert len(rows) == 2
        assert rows[0].full_name == "Abhinaya"
        assert rows[1].email == "rahul@example.com"


def test_contact_validation_rejects_missing_and_invalid_fields(client):
    # Missing / blank full_name
    res_name = client.post(
        "/api/contact",
        json={
            "full_name": "   ",
            "email": "example@gmail.com",
            "subject": "Career Guidance",
            "message": "Hello",
        },
    )
    assert res_name.status_code == 422

    # Invalid email
    res_email = client.post(
        "/api/contact",
        json={
            "full_name": "Abhinaya",
            "email": "not-an-email",
            "subject": "Career Guidance",
            "message": "Hello",
        },
    )
    assert res_email.status_code == 422

    # Missing subject
    res_subject = client.post(
        "/api/contact",
        json={
            "full_name": "Abhinaya",
            "email": "example@gmail.com",
            "subject": "",
            "message": "Hello",
        },
    )
    assert res_subject.status_code == 422

    # Missing message
    res_message = client.post(
        "/api/contact",
        json={
            "full_name": "Abhinaya",
            "email": "example@gmail.com",
            "subject": "Career Guidance",
            "message": "  ",
        },
    )
    assert res_message.status_code == 422
