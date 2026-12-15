# CareerPilot Backend

FastAPI + PostgreSQL + SQLAlchemy backend starter for CareerPilot.

## Setup
1. Create PostgreSQL database `careerpilot`.
2. Create and activate a virtual environment.
3. Run `pip install -r requirements.txt`.
4. Copy `.env.example` to `.env` and update credentials and SECRET_KEY.
5. From this folder run `alembic upgrade head`.
6. Run `uvicorn app.main:app --reload`.
7. Open http://127.0.0.1:8000/docs

## Database migrations
After changing SQLAlchemy models:
- `alembic revision --autogenerate -m "describe change"`
- `alembic upgrade head`

## Important
This is a functional development starter, not a production-certified system. Configure HTTPS,
secret management, rate limiting, logging, backups, authorization policies, tests, and privacy
controls before deployment. AI routes require OPENAI_API_KEY; without it, deterministic fallback
responses are returned. Review all generated AI output before treating it as career advice.
