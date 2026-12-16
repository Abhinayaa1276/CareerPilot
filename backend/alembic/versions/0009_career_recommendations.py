"""Add personalized career & skill recommendation tables and profile/job extensions.

Revision ID: 0009_career_recommendations
Revises: 0008_multi_question_coding_assessments
Create Date: 2026-12-16 15:40:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0009_career_recommendations"
down_revision = "0008_multi_question_coding_assessments"
branch_labels = None
depends_on = None


def _ensure_index(
    inspector: sa.Inspector,
    table_name: str,
    index_name: str,
    columns: list[str],
    unique: bool = False,
) -> None:
    existing = {idx["name"] for idx in inspector.get_indexes(table_name)}
    if index_name not in existing:
        op.create_index(index_name, table_name, columns, unique=unique)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "student_profiles" in existing_tables:
        sp_cols = {c["name"] for c in inspector.get_columns("student_profiles")}
        if "specialization" not in sp_cols:
            op.add_column("student_profiles", sa.Column("specialization", sa.String(length=120), nullable=True))
        if "preferred_domain" not in sp_cols:
            op.add_column("student_profiles", sa.Column("preferred_domain", sa.String(length=120), nullable=True))
        if "skill_level" not in sp_cols:
            op.add_column(
                "student_profiles",
                sa.Column("skill_level", sa.String(length=40), server_default=sa.text("'Beginner'"), nullable=True),
            )

    if "student_skills" in existing_tables:
        ss_cols = {c["name"] for c in inspector.get_columns("student_skills")}
        if "status" not in ss_cols:
            op.add_column("student_skills", sa.Column("status", sa.String(length=20), nullable=True))

    if "job_roles" in existing_tables:
        jr_cols = {c["name"] for c in inspector.get_columns("job_roles")}
        if "optional_skills_json" not in jr_cols:
            op.add_column(
                "job_roles",
                sa.Column("optional_skills_json", sa.Text(), server_default=sa.text("'[]'"), nullable=False),
            )
        if "relevant_branches_json" not in jr_cols:
            op.add_column(
                "job_roles",
                sa.Column("relevant_branches_json", sa.Text(), server_default=sa.text("'[]'"), nullable=False),
            )
        if "career_growth" not in jr_cols:
            op.add_column("job_roles", sa.Column("career_growth", sa.Text(), nullable=True))
        if "preferred_domain" not in jr_cols:
            op.add_column("job_roles", sa.Column("preferred_domain", sa.String(length=120), nullable=True))

    if "academic_branches" not in existing_tables:
        op.create_table(
            "academic_branches",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("code", sa.String(length=40), nullable=False),
            sa.Column("name", sa.String(length=140), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        _ensure_index(inspector, "academic_branches", "ix_academic_branches_id", ["id"])
        _ensure_index(inspector, "academic_branches", "ix_academic_branches_code", ["code"], unique=True)

    if "branch_career_mappings" not in existing_tables:
        op.create_table(
            "branch_career_mappings",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("branch_id", sa.Integer(), nullable=False),
            sa.Column("job_role_id", sa.Integer(), nullable=False),
            sa.Column("relevance_weight", sa.Integer(), server_default=sa.text("4"), nullable=False),
            sa.Column("rationale", sa.String(length=280), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["branch_id"], ["academic_branches.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["job_role_id"], ["job_roles.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("branch_id", "job_role_id", name="uq_branch_career_mapping"),
        )
        _ensure_index(inspector, "branch_career_mappings", "ix_branch_career_mappings_id", ["id"])
        _ensure_index(inspector, "branch_career_mappings", "ix_branch_career_mappings_branch_id", ["branch_id"])
        _ensure_index(inspector, "branch_career_mappings", "ix_branch_career_mappings_job_role_id", ["job_role_id"])

    if "job_role_skills" not in existing_tables:
        op.create_table(
            "job_role_skills",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("job_role_id", sa.Integer(), nullable=False),
            sa.Column("skill_id", sa.Integer(), nullable=True),
            sa.Column("skill_name", sa.String(length=120), nullable=False),
            sa.Column("skill_group", sa.String(length=80), server_default=sa.text("'Core'"), nullable=False),
            sa.Column("required_level", sa.Integer(), server_default=sa.text("3"), nullable=False),
            sa.Column("importance", sa.Integer(), server_default=sa.text("3"), nullable=False),
            sa.Column("is_optional", sa.Boolean(), server_default=sa.text("0"), nullable=False),
            sa.Column("learning_order", sa.Integer(), server_default=sa.text("1"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["job_role_id"], ["job_roles.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["skill_id"], ["skills.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("job_role_id", "skill_name", name="uq_job_role_skill_name"),
        )
        _ensure_index(inspector, "job_role_skills", "ix_job_role_skills_id", ["id"])
        _ensure_index(inspector, "job_role_skills", "ix_job_role_skills_job_role_id", ["job_role_id"])
        _ensure_index(inspector, "job_role_skills", "ix_job_role_skills_skill_id", ["skill_id"])
        _ensure_index(inspector, "job_role_skills", "ix_job_role_skills_skill_name", ["skill_name"])

    if "student_career_preferences" not in existing_tables:
        op.create_table(
            "student_career_preferences",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("preferred_branch", sa.String(length=80), nullable=True),
            sa.Column("specialization", sa.String(length=120), nullable=True),
            sa.Column("preferred_domain", sa.String(length=120), nullable=True),
            sa.Column("current_skill_level", sa.String(length=40), server_default=sa.text("'Beginner'"), nullable=False),
            sa.Column("target_job_role_id", sa.Integer(), nullable=True),
            sa.Column("explore_outside_branch", sa.Boolean(), server_default=sa.text("1"), nullable=False),
            sa.Column("weekly_study_hours", sa.Integer(), server_default=sa.text("10"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["target_job_role_id"], ["job_roles.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        _ensure_index(inspector, "student_career_preferences", "ix_student_career_preferences_id", ["id"])
        _ensure_index(inspector, "student_career_preferences", "ix_student_career_preferences_user_id", ["user_id"], unique=True)

    if "recommendation_snapshots" not in existing_tables:
        op.create_table(
            "recommendation_snapshots",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("academic_branch", sa.String(length=80), nullable=True),
            sa.Column("target_role", sa.String(length=160), nullable=True),
            sa.Column("readiness_percent", sa.Float(), server_default=sa.text("0"), nullable=False),
            sa.Column("top_roles_json", sa.Text(), server_default=sa.text("'[]'"), nullable=False),
            sa.Column("missing_skills_json", sa.Text(), server_default=sa.text("'[]'"), nullable=False),
            sa.Column("ai_summary", sa.Text(), server_default=sa.text("''"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        _ensure_index(inspector, "recommendation_snapshots", "ix_recommendation_snapshots_id", ["id"])
        _ensure_index(inspector, "recommendation_snapshots", "ix_recommendation_snapshots_user_id", ["user_id"])


def downgrade() -> None:
    op.drop_table("recommendation_snapshots")
    op.drop_table("student_career_preferences")
    op.drop_table("job_role_skills")
    op.drop_table("branch_career_mappings")
    op.drop_table("academic_branches")
