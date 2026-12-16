"""Module 1 auth, student academic profile fields, and password reset tokens

Revision ID: 0002_module1_auth_profiles
Revises: c4a7ac6931af
Create Date: 2026-12-15 19:58:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0002_module1_auth_profiles"
down_revision = "c4a7ac6931af"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    user_cols = {c["name"] for c in inspector.get_columns("users")}
    if "phone_number" not in user_cols:
        with op.batch_alter_table("users") as batch_op:
            batch_op.add_column(sa.Column("phone_number", sa.String(length=30), nullable=True))

    profile_cols = {c["name"] for c in inspector.get_columns("student_profiles")}
    profile_indexes = {idx["name"] for idx in inspector.get_indexes("student_profiles")}
    with op.batch_alter_table("student_profiles") as batch_op:
        if "college_name" not in profile_cols:
            batch_op.add_column(sa.Column("college_name", sa.String(length=180), nullable=True))
        if "university" not in profile_cols:
            batch_op.add_column(sa.Column("university", sa.String(length=180), nullable=True))
        if "degree" not in profile_cols:
            batch_op.add_column(sa.Column("degree", sa.String(length=120), nullable=True))
        if "department" not in profile_cols:
            batch_op.add_column(sa.Column("department", sa.String(length=120), nullable=True))
        if "academic_year" not in profile_cols:
            batch_op.add_column(sa.Column("academic_year", sa.String(length=40), nullable=True))
        if "cgpa" not in profile_cols:
            batch_op.add_column(sa.Column("cgpa", sa.Float(), nullable=True))
        if "target_job_role" not in profile_cols:
            batch_op.add_column(sa.Column("target_job_role", sa.String(length=160), nullable=True))
        if "technical_skills" not in profile_cols:
            batch_op.add_column(sa.Column("technical_skills", sa.Text(), nullable=True))
        if "non_technical_skills" not in profile_cols:
            batch_op.add_column(sa.Column("non_technical_skills", sa.Text(), nullable=True))
        if "ix_student_profiles_department" not in profile_indexes:
            batch_op.create_index("ix_student_profiles_department", ["department"], unique=False)
        if "ix_student_profiles_graduation_year" not in profile_indexes:
            batch_op.create_index("ix_student_profiles_graduation_year", ["graduation_year"], unique=False)

    if "password_reset_tokens" not in existing_tables:
        op.create_table(
            "password_reset_tokens",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("token_hash", sa.String(length=128), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("is_used", sa.Boolean(), server_default=sa.text("0"), nullable=False),
            sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_password_reset_tokens_id", "password_reset_tokens", ["id"], unique=False)
        op.create_index("ix_password_reset_tokens_user_id", "password_reset_tokens", ["user_id"], unique=False)
        op.create_index("ix_password_reset_tokens_token_hash", "password_reset_tokens", ["token_hash"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_password_reset_tokens_token_hash", table_name="password_reset_tokens")
    op.drop_index("ix_password_reset_tokens_user_id", table_name="password_reset_tokens")
    op.drop_index("ix_password_reset_tokens_id", table_name="password_reset_tokens")
    op.drop_table("password_reset_tokens")

    with op.batch_alter_table("student_profiles") as batch_op:
        batch_op.drop_index("ix_student_profiles_graduation_year")
        batch_op.drop_index("ix_student_profiles_department")
        batch_op.drop_column("non_technical_skills")
        batch_op.drop_column("technical_skills")
        batch_op.drop_column("target_job_role")
        batch_op.drop_column("cgpa")
        batch_op.drop_column("academic_year")
        batch_op.drop_column("department")
        batch_op.drop_column("degree")
        batch_op.drop_column("university")
        batch_op.drop_column("college_name")

    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("phone_number")
