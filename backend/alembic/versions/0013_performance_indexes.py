"""Add composite performance indexes for hot student, assessment, roadmap, and analytics queries.

Revision ID: 0013_performance_indexes
Revises: 0012_resource_verification_status
Create Date: 2026-12-17 10:30:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0013_performance_indexes"
down_revision = "0012_resource_verification_status"
branch_labels = None
depends_on = None

INDEX_SPECS: tuple[tuple[str, str, list[str]], ...] = (
    ("ix_perf_assessment_results_user_created", "assessment_results", ["user_id", "created_at"]),
    ("ix_perf_coding_attempts_user_status", "coding_assessment_attempts", ["user_id", "status"]),
    ("ix_perf_learning_roadmaps_user_type", "learning_roadmaps", ["user_id", "roadmap_type"]),
    ("ix_perf_roadmap_tasks_user_completed", "roadmap_tasks", ["user_id", "completed"]),
    ("ix_perf_agent_logs_user_created", "agent_execution_logs", ["user_id", "created_at"]),
    ("ix_perf_progress_user_activity_date", "progress", ["user_id", "activity_date"]),
    ("ix_perf_student_skills_user_skill", "student_skills", ["user_id", "skill_id"]),
    ("ix_perf_quiz_attempts_user_created", "quiz_attempts", ["user_id", "created_at"]),
)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    for index_name, table_name, columns in INDEX_SPECS:
        if table_name not in existing_tables:
            continue
        table_cols = {c["name"] for c in inspector.get_columns(table_name)}
        if not all(col in table_cols for col in columns):
            continue
        existing_indexes = {idx["name"] for idx in inspector.get_indexes(table_name)}
        if index_name not in existing_indexes:
            op.create_index(index_name, table_name, columns, unique=False)


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    for index_name, table_name, _columns in reversed(INDEX_SPECS):
        if table_name not in existing_tables:
            continue
        existing_indexes = {idx["name"] for idx in inspector.get_indexes(table_name)}
        if index_name in existing_indexes:
            op.drop_index(index_name, table_name=table_name)
