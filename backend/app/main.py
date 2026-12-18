"""CareerPilot FastAPI application entrypoint."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse

from app.api.contact import router as contact_router
from app.api.router import api_router
from app.api.routes.admin_operations import router as admin_operations_router
from app.api.routes.badges import router as badges_router
from app.api.routes.career_recommendations import router as career_recommendations_router
from app.api.routes.chatbot_v2 import router as chatbot_v2_router
from app.api.routes.student_settings import router as student_settings_router
from app.api.routes.coding import admin_coding_router, router as coding_router
from app.api.routes.module1_admin import router as module1_admin_router
from app.api.routes.module1_auth import router as module1_auth_router
from app.api.routes.module1_student import router as module1_student_router
from app.api.routes.module2_agents import router as module2_agents_router
from app.api.routes.module2_learning import router as module2_learning_router
import app.models  # noqa: F401 - register all SQLAlchemy models
from app.core.config import settings
from app.core.database import Base, SessionLocal, check_database_health, engine
from app.core.exceptions import register_exception_handlers
from app.core.logging import RequestLoggingMiddleware, configure_logging
from app.services.badge_service import seed_badges_catalog
from app.services.coding_seed import seed_coding_questions
from app.services.module2_seed import seed_module2_catalog

logger = configure_logging()

OPENAPI_TAGS = [
    {"name": "Health", "description": "Service liveness and database readiness probes."},
    {"name": "Authentication", "description": "Registration, login, and JWT session endpoints."},
    {"name": "Student Profile", "description": "Student account and profile management."},
    {"name": "Careers", "description": "Career catalog and career details."},
    {"name": "Career Recommendations", "description": "Branch-aware career recommendations, skill gaps, and readiness."},
    {"name": "Skills", "description": "Skill catalog and student skill proficiencies."},
    {"name": "Assessments", "description": "Skill assessments, submissions, and history."},
    {"name": "Roadmaps", "description": "Personalized learning roadmaps and steps."},
    {"name": "Learning Resources", "description": "Curated and recommended learning resources."},
    {"name": "Progress", "description": "Learning progress tracking and milestones."},
    {"name": "Career Chatbot", "description": "Conversational AI career guidance."},
    {"name": "Contact", "description": "Contact Us inquiry submissions."},
    {"name": "Module 1 Authentication", "description": "Student/admin login, registration, and password recovery."},
    {"name": "Module 1 Student", "description": "Authenticated student profile and dashboard metrics."},
    {"name": "Module 1 Admin", "description": "Admin student management and platform analytics."},
    {"name": "Module 2 Orchestration", "description": "LangGraph multi-agent orchestration and tracing."},
    {"name": "Module 2 Jobs", "description": "Job Preparation Agent catalog and readiness plans."},
    {"name": "Module 2 Exams", "description": "Exam Preparation Agent for placement and competitive exams."},
    {"name": "Module 2 Skills", "description": "Skill Analysis and Skill Development Agents."},
    {"name": "Module 2 Roadmaps", "description": "Job and Skill Roadmap Generation Agent."},
    {"name": "Module 2 Assessments", "description": "Daily Assessment Agent generation and scoring."},
    {"name": "Module 2 Quizzes", "description": "Daily Quiz Agent generation and scoring."},
    {"name": "Module 2 Progress", "description": "Progress Tracking Agent metrics and recommendations."},
    {"name": "Coding IDE", "description": "Built-in coding workspace, sandbox execution, and evaluation."},
    {"name": "Admin Coding IDE", "description": "Admin programming question and test-case management."},
    {"name": "Advanced AI Chatbot", "description": "Multi-turn conversational AI Career Assistant with orchestration."},
    {"name": "Achievement Badges", "description": "Real-activity achievement badges earned by students."},
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_module2_catalog(db)
        seed_coding_questions(db)
        seed_badges_catalog(db)
    finally:
        db.close()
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

app.add_middleware(GZipMiddleware, minimum_size=500)
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_origin_regex=(
        r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"
        if not settings.is_production
        else None
    ),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

register_exception_handlers(app)
app.include_router(contact_router, prefix="/api")
app.include_router(module1_auth_router, prefix="/api/auth")
app.include_router(module1_student_router, prefix="/api/student")
app.include_router(module1_admin_router, prefix="/api/admin")
app.include_router(admin_operations_router, prefix="/api/admin")
app.include_router(module2_agents_router, prefix="/api")
app.include_router(module2_learning_router, prefix="/api")
app.include_router(coding_router, prefix="/api/coding")
app.include_router(admin_coding_router, prefix="/api/admin/coding")
app.include_router(chatbot_v2_router, prefix="/api/chatbot")
app.include_router(badges_router, prefix="/api/badges")
app.include_router(career_recommendations_router, prefix="/api/careers")
app.include_router(student_settings_router, prefix="/api")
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
