"""Stage 3 verification tests: config, DB URL normalization, health, CORS, exceptions, models."""
from __future__ import annotations

from sqlalchemy import inspect

from app.core.config import Settings, mask_database_url, normalize_database_url
from app.core.database import Base, engine
from app.core.exceptions import NotFoundError
from app.main import app


def test_normalize_database_url_preserves_encoded_credentials_and_params():
    raw = "postgres://postgres.proj:p%40ss%2Fword%2B1@aws-0-ap-south-1.pooler.supabase.com:5432/postgres?sslmode=require&application_name=cp"
    normalized = normalize_database_url(raw)
    assert normalized.startswith("postgresql+psycopg2://postgres.proj:p%40ss%2Fword%2B1@aws-0-ap-south-1.pooler.supabase.com:5432/postgres?")
    assert "sslmode=require" in normalized
    assert "application_name=cp" in normalized


def test_normalize_database_url_adds_sslmode_for_remote_postgres_when_missing():
    raw = "postgresql://user:pass@aws-0-us-east-1.pooler.supabase.com:5432/postgres"
    normalized = normalize_database_url(raw)
    assert normalized.startswith("postgresql+psycopg2://")
    assert "sslmode=require" in normalized


def test_mask_database_url_hides_password():
    raw = "postgresql+psycopg2://postgres.proj:supersecret@aws-0-us-east-1.pooler.supabase.com:5432/postgres?sslmode=require"
    masked = mask_database_url(raw)
    assert "supersecret" not in masked
    assert "postgres.proj:***@aws-0-us-east-1.pooler.supabase.com:5432/postgres" in masked


def test_cors_origins_parsing_supports_csv_and_json():
    s_csv = Settings(DATABASE_URL="sqlite:///./tmp.db", CORS_ORIGINS="http://localhost:5173, https://app.example.com")
    assert s_csv.cors_origins_list == ["http://localhost:5173", "https://app.example.com"]

    s_json = Settings(DATABASE_URL="sqlite:///./tmp.db", CORS_ORIGINS='["http://localhost:3000"]')
    assert s_json.cors_origins_list == ["http://localhost:3000"]


def test_health_and_readiness_endpoints(client):
    res_live = client.get("/health")
    assert res_live.status_code == 200
    body_live = res_live.json()
    assert body_live["status"] == "ok"
    assert body_live["service"] == "CareerPilot"
    assert "X-Request-ID" in res_live.headers

    res_ready = client.get("/health/ready")
    assert res_ready.status_code == 200
    assert res_ready.json() == {"status": "ready", "database": "connected"}


def test_centralized_validation_and_domain_exception_format(client):
    # Validation error (invalid email on /api/v1/auth/register)
    res = client.post(
        "/api/v1/auth/register",
        json={"full_name": "Alice", "email": "not-an-email", "password": "Password123!"},
    )
    assert res.status_code == 422
    payload = res.json()
    assert "detail" in payload
    assert payload["error"]["code"] == "request_validation_error"
    assert "request_id" in payload["error"]

    # Register a temporary test route raising AppError to verify handler contract
    @app.get("/_test/not-found")
    def _raise_not_found():
        raise NotFoundError("Career item missing", details={"career_id": 999})

    res_nf = client.get("/_test/not-found")
    assert res_nf.status_code == 404
    nf_payload = res_nf.json()
    assert nf_payload["detail"] == "Career item missing"
    assert nf_payload["error"]["code"] == "not_found"
    assert nf_payload["error"]["details"] == {"career_id": 999}


def test_cors_headers_for_allowed_origin(client):
    res = client.options(
        "/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert res.status_code == 200
    assert res.headers.get("access-control-allow-origin") == "http://localhost:5173"

    # Dev loopback ports (e.g., 5174 or 127.0.0.1:5173) must also receive CORS headers
    res_alt = client.options(
        "/api/skills/develop",
        headers={
            "Origin": "http://127.0.0.1:5174",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert res_alt.status_code == 200
    assert res_alt.headers.get("access-control-allow-origin") == "http://127.0.0.1:5174"


def test_agent_runtime_limits_allow_extended_reasoning():
    from app.core.config import settings

    assert settings.AGENT_MAX_ITERATIONS >= 20
    assert settings.AGENT_MAX_TOOL_CALLS >= 50
    assert settings.AGENT_EXECUTION_TIMEOUT_SECONDS >= 120.0
    assert settings.AGENT_REQUEST_TIMEOUT_SECONDS >= 45.0
    assert settings.AGENT_MAX_OUTPUT_TOKENS >= 4096


def test_all_expected_tables_and_timestamps_exist():
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    expected = {
        "users",
        "student_profiles",
        "careers",
        "skills",
        "student_skills",
        "career_skills",
        "assessments",
        "assessment_questions",
        "assessment_attempts",
        "assessment_answers",
        "skill_gaps",
        "roadmaps",
        "roadmap_steps",
        "learning_resources",
        "progress",
        "revoked_tokens",
        "email_verification_tokens",
        "password_reset_tokens",
        "chat_messages",
        "contact_inquiries",
        "job_roles",
        "career_goals",
        "exams",
        "exam_prep_plans",
        "skill_development_modules",
        "learning_roadmaps",
        "roadmap_phases",
        "roadmap_tasks",
        "assessment_results",
        "quizzes",
        "quiz_questions",
        "quiz_attempts",
        "student_progress",
        "agent_execution_logs",
        "coding_questions",
        "coding_test_cases",
        "code_submissions",
        "coding_assessment_attempts",
        "coding_attempt_questions",
        "student_coding_question_history",
        "conversations",
        "badges",
        "user_badges",
        "academic_branches",
        "branch_career_mappings",
        "job_role_skills",
        "student_career_preferences",
        "recommendation_snapshots",
        "student_settings",
        "support_tickets",
        "admin_audit_logs",
        "agent_pending_approvals",
    }
    assert expected.issubset(tables)
    assert set(Base.metadata.tables.keys()) == expected

    for table_name in expected:
        col_names = {col["name"] for col in inspector.get_columns(table_name)}
        required_cols = (
            {"id", "created_at"}
            if table_name in {"contact_inquiries", "admin_audit_logs"}
            else {"id", "created_at", "updated_at"}
        )
        assert required_cols.issubset(col_names), f"Missing timestamps on {table_name}"
