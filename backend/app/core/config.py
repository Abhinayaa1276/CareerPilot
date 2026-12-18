"""Application configuration and environment variable management."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE_PATH = BACKEND_DIR / ".env"
if ENV_FILE_PATH.exists():
    load_dotenv(ENV_FILE_PATH, override=False)

LOCAL_DB_HOSTS = {"localhost", "127.0.0.1", "::1"}


def _preferred_postgres_scheme() -> str:
    """Select an installed synchronous PostgreSQL SQLAlchemy driver scheme."""
    if importlib.util.find_spec("psycopg2") is not None:
        return "postgresql+psycopg2"
    if importlib.util.find_spec("psycopg") is not None:
        return "postgresql+psycopg"
    return "postgresql+psycopg2"


def normalize_database_url(raw_url: str, default_ssl_mode: str = "require") -> str:
    """Normalize PostgreSQL URLs for SQLAlchemy without altering encoded credentials or query params."""
    url = raw_url.strip()
    if not url:
        raise ValueError("DATABASE_URL must not be empty.")

    if url.startswith("sqlite"):
        if url == "sqlite:///./careerpilot.db":
            return f"sqlite:///{(BACKEND_DIR / 'careerpilot.db').as_posix()}"
        return url

    parts = urlsplit(url)
    scheme = parts.scheme.lower()
    preferred_scheme = _preferred_postgres_scheme()

    if scheme in {"postgres", "postgresql"}:
        scheme = preferred_scheme
    elif scheme == "postgresql+psycopg" and importlib.util.find_spec("psycopg") is None:
        scheme = preferred_scheme
    elif scheme == "postgresql+psycopg2" and importlib.util.find_spec("psycopg2") is None:
        scheme = preferred_scheme

    query_pairs = parse_qsl(parts.query, keep_blank_values=True)
    query_keys = {k.lower() for k, _ in query_pairs}

    host = (parts.hostname or "").lower()
    is_remote_postgres = scheme.startswith("postgresql") and host and host not in LOCAL_DB_HOSTS
    if is_remote_postgres and default_ssl_mode and "sslmode" not in query_keys:
        query_pairs.append(("sslmode", default_ssl_mode))

    normalized_query = urlencode(query_pairs)
    return urlunsplit((scheme, parts.netloc, parts.path, normalized_query, parts.fragment))


def mask_database_url(raw_url: str) -> str:
    """Return a log-safe database URL with credentials redacted."""
    try:
        parts = urlsplit(raw_url)
    except ValueError:
        return "<invalid-database-url>"
    if not parts.netloc or "@" not in parts.netloc:
        return raw_url
    userinfo, hostinfo = parts.netloc.rsplit("@", 1)
    user = userinfo.split(":", 1)[0] if ":" in userinfo else userinfo
    safe_netloc = f"{user}:***@{hostinfo}" if user else f"***@{hostinfo}"
    return urlunsplit((parts.scheme, safe_netloc, parts.path, parts.query, parts.fragment))


class Settings(BaseSettings):
    """Centralized environment-driven settings for CareerPilot."""

    APP_NAME: str = "CareerPilot API"
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = Field(default="development")
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"

    DATABASE_URL: str = "sqlite:///./careerpilot.db"
    DB_POOL_SIZE: int = Field(default=5, ge=1, le=50)
    DB_MAX_OVERFLOW: int = Field(default=10, ge=0, le=100)
    DB_POOL_TIMEOUT: int = Field(default=30, ge=1, le=120)
    DB_POOL_RECYCLE: int = Field(default=1800, ge=60, le=7200)
    DB_SSL_MODE: str = "require"

    SECRET_KEY: str = Field(default="change-this-development-secret", min_length=16)
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=60, ge=5, le=10080)
    REMEMBER_ME_EXPIRE_MINUTES: int = Field(default=60 * 24 * 7, ge=60, le=43200)
    PASSWORD_RESET_EXPIRE_MINUTES: int = Field(default=15, ge=5, le=1440)
    EMAIL_VERIFICATION_EXPIRE_MINUTES: int = Field(default=60 * 24, ge=15, le=10080)

    FRONTEND_URL: str = "http://localhost:5173"
    FRONTEND_BASE_URL: str = "http://localhost:5173"

    SMTP_HOST: str | None = "smtp.gmail.com"
    SMTP_PORT: int = Field(default=587, ge=1, le=65535)
    SMTP_USER: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_FROM_EMAIL: str | None = None
    SMTP_FROM_NAME: str = "CareerPilot"
    SMTP_USE_TLS: bool = True
    SMTP_USE_SSL: bool = False

    CORS_ORIGINS: str = "http://localhost:3000,http://localhost:5173"

    OPENAI_API_KEY: str | None = None
    GEMINI_API_KEY: str | None = None
    GEMINI_MODEL: str | None = None
    LLM_MODEL: str = "gpt-4o-mini"
    LLM_BASE_URL: str | None = None

    AGENT_MAX_ITERATIONS: int = Field(default=25, ge=1, le=100)
    AGENT_MAX_TOOL_CALLS: int = Field(default=60, ge=1, le=250)
    AGENT_EXECUTION_TIMEOUT_SECONDS: float = Field(default=180.0, ge=2.0, le=600.0)
    AGENT_REQUEST_TIMEOUT_SECONDS: float = Field(default=60.0, ge=2.0, le=180.0)
    AGENT_MAX_OUTPUT_TOKENS: int = Field(default=4096, ge=128, le=8192)
    AGENT_API_RETRY_LIMIT: int = Field(default=2, ge=0, le=5)
    AGENT_APPROVAL_TTL_MINUTES: int = Field(default=15, ge=1, le=120)
    AGENT_APPROVAL_LEASE_SECONDS: int = Field(default=60, ge=5, le=600)
    LANGGRAPH_CHECKPOINT_DB_PATH: str | None = None

    LANGSMITH_TRACING: bool = False
    LANGSMITH_API_KEY: str | None = None
    LANGSMITH_PROJECT: str = "careerpilot-dev"
    LANGSMITH_ENDPOINT: str = "https://api.smith.langchain.com"

    MCP_SERVER_NAME: str = "careerpilot-mcp"
    MCP_TIMEOUT_SECONDS: int = Field(default=30, ge=1, le=300)

    CODE_SANDBOX_URL: str | None = None
    CODE_SANDBOX_PROVIDER: str = "auto"
    CODE_SANDBOX_API_KEY: str | None = None
    CODE_EXEC_RATE_LIMIT_PER_MIN: int = Field(default=30, ge=5, le=300)
    CODE_EXEC_MAX_CODE_BYTES: int = Field(default=32768, ge=1024, le=131072)
    CODE_EXEC_MAX_STDIN_BYTES: int = Field(default=16384, ge=512, le=65536)

    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE_PATH) if ENV_FILE_PATH.exists() else ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def normalized_database_url(self) -> str:
        """Database URL normalized for the installed SQLAlchemy PostgreSQL driver."""
        return normalize_database_url(self.DATABASE_URL, default_ssl_mode=self.DB_SSL_MODE)

    @property
    def masked_database_url(self) -> str:
        """Safe representation of DATABASE_URL for diagnostics and logs."""
        return mask_database_url(self.normalized_database_url)

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse CORS_ORIGINS from JSON list or comma-separated origins."""
        raw = self.CORS_ORIGINS.strip()
        if not raw:
            return []
        if raw.startswith("["):
            parsed = json.loads(raw)
            return [str(origin).strip() for origin in parsed if str(origin).strip()]
        return [origin.strip() for origin in raw.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.strip().lower() == "production"

    @property
    def frontend_origin(self) -> str:
        return (self.FRONTEND_URL or self.FRONTEND_BASE_URL).strip().rstrip("/")

    @property
    def effective_gemini_api_key(self) -> str | None:
        """Prefer GEMINI_API_KEY; fall back temporarily to OPENAI_API_KEY for backward compatibility."""
        key = (self.GEMINI_API_KEY or "").strip() or (self.OPENAI_API_KEY or "").strip()
        return key or None

    @property
    def effective_gemini_model(self) -> str:
        """Select configured Gemini model ID without breaking existing LLM_MODEL settings."""
        explicit = (self.GEMINI_MODEL or "").strip()
        if explicit:
            return explicit
        legacy = (self.LLM_MODEL or "").strip()
        if legacy and "gemini" in legacy.lower():
            return legacy
        return "gemini-2.5-flash"

    @property
    def effective_checkpoint_db_path(self) -> str:
        """Return isolated SQLite path for LangGraph checkpoints alongside the active DB."""
        explicit = (self.LANGGRAPH_CHECKPOINT_DB_PATH or "").strip()
        if explicit:
            return explicit
        url = self.normalized_database_url
        if url.startswith("sqlite:///") and ":memory:" not in url:
            db_file = Path(url[len("sqlite:///"):])
            return str(db_file.with_name(f"{db_file.stem}_checkpoints.db"))
        return str(BACKEND_DIR / "careerpilot_checkpoints.db")


settings = Settings()
