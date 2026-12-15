"""CareerPilot FastAPI application entrypoint."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.core.config import settings
from app.core.database import check_database_health
from app.core.exceptions import register_exception_handlers
from app.core.logging import RequestLoggingMiddleware, configure_logging

logger = configure_logging()

OPENAPI_TAGS = [
    {"name": "Health", "description": "Service liveness and database readiness probes."},
    {"name": "Authentication", "description": "Registration, login, and JWT session endpoints."},
    {"name": "Student Profile", "description": "Student account and profile management."},
    {"name": "Careers", "description": "Career catalog and career details."},
    {"name": "Skills", "description": "Skill catalog and student skill proficiencies."},
    {"name": "Assessments", "description": "Skill assessments, submissions, and history."},
    {"name": "Roadmaps", "description": "Personalized learning roadmaps and steps."},
    {"name": "Learning Resources", "description": "Curated and recommended learning resources."},
    {"name": "Progress", "description": "Learning progress tracking and milestones."},
    {"name": "Career Chatbot", "description": "Conversational AI career guidance."},
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(
        "application_startup name=%s env=%s db=%s",
        settings.APP_NAME,
        settings.APP_ENV,
        settings.masked_database_url,
    )
    yield
    logger.info("application_shutdown name=%s", settings.APP_NAME)


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Agentic AI-powered personalized career guidance and skill-development backend.",
    openapi_tags=OPENAPI_TAGS,
    lifespan=lifespan,
)

app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)
app.include_router(api_router, prefix="/api/v1")


@app.get("/health", tags=["Health"])
def health() -> dict[str, str]:
    """Lightweight liveness check."""
    return {
        "status": "ok",
        "service": "CareerPilot",
        "environment": settings.APP_ENV,
    }


@app.get("/health/ready", tags=["Health"])
def readiness() -> JSONResponse:
    """Readiness probe verifying Supabase PostgreSQL connectivity."""
    ok, error_type = check_database_health()
    if ok:
        return JSONResponse(
            status_code=200,
            content={"status": "ready", "database": "connected"},
        )
    return JSONResponse(
        status_code=503,
        content={"status": "not_ready", "database": "unavailable", "reason": error_type},
    )
