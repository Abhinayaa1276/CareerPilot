"""Unit tests for context-aware AI CareerPilot chatbot and fallback behavior."""
from __future__ import annotations

from app.core.config import settings


def test_chatbot_passes_student_context_and_persists_history(client, monkeypatch):
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Neha Rao",
            "email": "neha@example.com",
            "password": "Password123!",
        },
    )
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "neha@example.com", "password": "Password123!"},
    )
    headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    client.put(
        "/api/v1/students/profile",
        json={"education": "B.Sc CS", "career_goal": "AI Engineer"},
        headers=headers,
    )

    captured = {}

    class FakeGraph:
        def invoke(self, state):
            captured["state"] = state
            return {"answer": "Focus on Python, SQL, and building an AI project next."}

    monkeypatch.setattr(settings, "OPENAI_API_KEY", "test-key-placeholder")
    monkeypatch.setattr("app.agents.graph.build_career_graph", lambda: FakeGraph())

    res = client.post(
        "/api/v1/chatbot/message",
        json={"message": "What should I learn next?"},
        headers=headers,
    )
    assert res.status_code == 200
    assert "Python" in res.json()["answer"]
    assert "AI Engineer" in captured["state"]["context"]

    hist = client.get("/api/v1/chatbot/history", headers=headers)
    assert hist.status_code == 200
    assert len(hist.json()) == 2


def test_chatbot_falls_back_gracefully_when_llm_quota_fails(client, monkeypatch):
    client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Vikram Das",
            "email": "vikram@example.com",
            "password": "Password123!",
        },
    )
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "vikram@example.com", "password": "Password123!"},
    )
    headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    client.put(
        "/api/v1/students/profile",
        json={"career_goal": "Backend Engineer"},
        headers=headers,
    )

    class FailingGraph:
        def invoke(self, state):
            raise RuntimeError("429 insufficient_quota")

    monkeypatch.setattr(settings, "OPENAI_API_KEY", "test-key-placeholder")
    monkeypatch.setattr("app.agents.graph.build_career_graph", lambda: FailingGraph())

    res = client.post(
        "/api/v1/chatbot/message",
        json={"message": "Suggest a project for my portfolio"},
        headers=headers,
    )
    assert res.status_code == 200
    answer = res.json()["answer"]
    assert "Vikram Das" in answer
    assert "Backend Engineer" in answer
    assert "GitHub" in answer
