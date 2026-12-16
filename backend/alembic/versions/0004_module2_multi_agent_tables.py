"""Add Module 2 multi-agent tables without altering existing user/profile/career records.

Revision ID: 0004_module2_multi_agent_tables
Revises: 0003_email_verification_tokens
Create Date: 2026-12-16 11:05:00
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0004_module2_multi_agent_tables"
down_revision = "0003_email_verification_tokens"
branch_labels = None
depends_on = None


def _ensure_index(inspector: sa.Inspector, table_name: str, index_name: str, columns: list[str], unique: bool = False) -> None:
    existing = {idx["name"] for idx in inspector.get_indexes(table_name)}
    if index_name not in existing:
        op.create_index(index_name, table_name, columns, unique=unique)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "job_roles" not in existing_tables:
        op.create_table(
            "job_roles",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("career_id", sa.Integer(), nullable=True),
            sa.Column("title", sa.String(length=160), nullable=False),
            sa.Column("category", sa.String(length=100), nullable=False),
            sa.Column("overview", sa.Text(), nullable=False),
            sa.Column("required_skills_json", sa.Text(), nullable=False),
            sa.Column("eligibility_requirements", sa.Text(), nullable=False),
            sa.Column("technical_interview_topics_json", sa.Text(), nullable=False),
            sa.Column("aptitude_topics_json", sa.Text(), nullable=False),
            sa.Column("coding_requirements", sa.Text(), nullable=False),
            sa.Column("communication_requirements", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["career_id"], ["careers.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        _ensure_index(inspector, "job_roles", "ix_job_roles_id", ["id"])
        _ensure_index(inspector, "job_roles", "ix_job_roles_career_id", ["career_id"])
        _ensure_index(inspector, "job_roles", "ix_job_roles_title", ["title"], unique=True)
        _ensure_index(inspector, "job_roles", "ix_job_roles_category", ["category"])

    if "career_goals" not in existing_tables:
        op.create_table(
            "career_goals",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("job_role_id", sa.Integer(), nullable=True),
            sa.Column("goal_type", sa.String(length=40), server_default=sa.text("'job_preparation'"), nullable=False),
            sa.Column("target_role", sa.String(length=160), nullable=True),
            sa.Column("target_skill", sa.String(length=160), nullable=True),
            sa.Column("target_exam", sa.String(length=160), nullable=True),
            sa.Column("priority", sa.String(length=20), server_default=sa.text("'high'"), nullable=False),
            sa.Column("status", sa.String(length=30), server_default=sa.text("'active'"), nullable=False),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["job_role_id"], ["job_roles.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        _ensure_index(inspector, "career_goals", "ix_career_goals_id", ["id"])
        _ensure_index(inspector, "career_goals", "ix_career_goals_user_id", ["user_id"])
        _ensure_index(inspector, "career_goals", "ix_career_goals_job_role_id", ["job_role_id"])

    if "exams" not in existing_tables:
        op.create_table(
            "exams",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("name", sa.String(length=160), nullable=False),
            sa.Column("category", sa.String(length=80), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("syllabus_json", sa.Text(), nullable=False),
            sa.Column("sections_json", sa.Text(), nullable=False),
            sa.Column("official_notice", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        _ensure_index(inspector, "exams", "ix_exams_id", ["id"])
        _ensure_index(inspector, "exams", "ix_exams_name", ["name"], unique=True)
        _ensure_index(inspector, "exams", "ix_exams_category", ["category"])

    if "exam_prep_plans" not in existing_tables:
        op.create_table(
            "exam_prep_plans",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("exam_id", sa.Integer(), nullable=True),
            sa.Column("exam_name", sa.String(length=160), nullable=False),
            sa.Column("plan_json", sa.Text(), nullable=False),
            sa.Column("weak_subjects_json", sa.Text(), server_default=sa.text("'[]'"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["exam_id"], ["exams.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        _ensure_index(inspector, "exam_prep_plans", "ix_exam_prep_plans_id", ["id"])
        _ensure_index(inspector, "exam_prep_plans", "ix_exam_prep_plans_user_id", ["user_id"])
        _ensure_index(inspector, "exam_prep_plans", "ix_exam_prep_plans_exam_id", ["exam_id"])

    if "skill_development_modules" not in existing_tables:
        op.create_table(
            "skill_development_modules",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("skill_id", sa.Integer(), nullable=True),
            sa.Column("skill_name", sa.String(length=120), nullable=False),
            sa.Column("category", sa.String(length=80), nullable=False),
            sa.Column("difficulty_level", sa.String(length=30), nullable=False),
            sa.Column("topic_title", sa.String(length=180), nullable=False),
            sa.Column("learning_objectives_json", sa.Text(), nullable=False),
            sa.Column("practice_exercise", sa.Text(), nullable=False),
            sa.Column("resources_json", sa.Text(), nullable=False),
            sa.Column("completed", sa.Boolean(), server_default=sa.text("0"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["skill_id"], ["skills.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        _ensure_index(inspector, "skill_development_modules", "ix_skill_development_modules_id", ["id"])
        _ensure_index(inspector, "skill_development_modules", "ix_skill_development_modules_user_id", ["user_id"])
        _ensure_index(inspector, "skill_development_modules", "ix_skill_development_modules_skill_id", ["skill_id"])
        _ensure_index(inspector, "skill_development_modules", "ix_skill_development_modules_skill_name", ["skill_name"])

    if "learning_roadmaps" not in existing_tables:
        op.create_table(
            "learning_roadmaps",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("roadmap_type", sa.String(length=40), server_default=sa.text("'job_preparation'"), nullable=False),
            sa.Column("target_job_or_skill", sa.String(length=160), nullable=False),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("learning_phase", sa.String(length=120), nullable=False),
            sa.Column("daily_tasks_summary", sa.Text(), nullable=False),
            sa.Column("learning_topics_summary", sa.Text(), nullable=False),
            sa.Column("estimated_duration", sa.String(length=80), nullable=False),
            sa.Column("priority", sa.String(length=20), server_default=sa.text("'high'"), nullable=False),
            sa.Column("completion_status", sa.String(length=30), server_default=sa.text("'in_progress'"), nullable=False),
            sa.Column("start_date", sa.Date(), nullable=False),
            sa.Column("target_completion_date", sa.Date(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        _ensure_index(inspector, "learning_roadmaps", "ix_learning_roadmaps_id", ["id"])
        _ensure_index(inspector, "learning_roadmaps", "ix_learning_roadmaps_user_id", ["user_id"])
        _ensure_index(inspector, "learning_roadmaps", "ix_learning_roadmaps_target_job_or_skill", ["target_job_or_skill"])

    if "roadmap_phases" not in existing_tables:
        op.create_table(
            "roadmap_phases",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("roadmap_id", sa.Integer(), nullable=False),
            sa.Column("phase_number", sa.Integer(), nullable=False),
            sa.Column("phase_name", sa.String(length=180), nullable=False),
            sa.Column("learning_topics_json", sa.Text(), nullable=False),
            sa.Column("estimated_duration", sa.String(length=80), nullable=False),
            sa.Column("priority", sa.String(length=20), server_default=sa.text("'high'"), nullable=False),
            sa.Column("completion_status", sa.String(length=30), server_default=sa.text("'pending'"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["roadmap_id"], ["learning_roadmaps.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        _ensure_index(inspector, "roadmap_phases", "ix_roadmap_phases_id", ["id"])
        _ensure_index(inspector, "roadmap_phases", "ix_roadmap_phases_roadmap_id", ["roadmap_id"])

    if "roadmap_tasks" not in existing_tables:
        op.create_table(
            "roadmap_tasks",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("roadmap_id", sa.Integer(), nullable=False),
            sa.Column("phase_id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("sequence", sa.Integer(), server_default=sa.text("1"), nullable=False),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("learning_topic", sa.String(length=180), nullable=False),
            sa.Column("daily_task_description", sa.Text(), nullable=False),
            sa.Column("estimated_duration", sa.String(length=60), nullable=False),
            sa.Column("priority", sa.String(length=20), server_default=sa.text("'medium'"), nullable=False),
            sa.Column("completion_status", sa.String(length=30), server_default=sa.text("'pending'"), nullable=False),
            sa.Column("completed", sa.Boolean(), server_default=sa.text("0"), nullable=False),
            sa.Column("due_date", sa.Date(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["roadmap_id"], ["learning_roadmaps.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["phase_id"], ["roadmap_phases.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        _ensure_index(inspector, "roadmap_tasks", "ix_roadmap_tasks_id", ["id"])
        _ensure_index(inspector, "roadmap_tasks", "ix_roadmap_tasks_roadmap_id", ["roadmap_id"])
        _ensure_index(inspector, "roadmap_tasks", "ix_roadmap_tasks_phase_id", ["phase_id"])
        _ensure_index(inspector, "roadmap_tasks", "ix_roadmap_tasks_user_id", ["user_id"])

    if "assessment_results" not in existing_tables:
        op.create_table(
            "assessment_results",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("assessment_id", sa.Integer(), nullable=False),
            sa.Column("attempt_id", sa.Integer(), nullable=False),
            sa.Column("assessment_category", sa.String(length=40), server_default=sa.text("'daily'"), nullable=False),
            sa.Column("topic", sa.String(length=160), nullable=False),
            sa.Column("score", sa.Integer(), nullable=False),
            sa.Column("total_questions", sa.Integer(), nullable=False),
            sa.Column("percentage", sa.Float(), nullable=False),
            sa.Column("time_taken_seconds", sa.Integer(), server_default=sa.text("0"), nullable=False),
            sa.Column("weak_topics_json", sa.Text(), server_default=sa.text("'[]'"), nullable=False),
            sa.Column("feedback_summary", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["assessment_id"], ["assessments.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["attempt_id"], ["assessment_attempts.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        _ensure_index(inspector, "assessment_results", "ix_assessment_results_id", ["id"])
        _ensure_index(inspector, "assessment_results", "ix_assessment_results_user_id", ["user_id"])
        _ensure_index(inspector, "assessment_results", "ix_assessment_results_assessment_id", ["assessment_id"])
        _ensure_index(inspector, "assessment_results", "ix_assessment_results_attempt_id", ["attempt_id"])

    if "quizzes" not in existing_tables:
        op.create_table(
            "quizzes",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("title", sa.String(length=180), nullable=False),
            sa.Column("topic", sa.String(length=160), nullable=False),
            sa.Column("difficulty", sa.String(length=30), server_default=sa.text("'medium'"), nullable=False),
            sa.Column("quiz_type", sa.String(length=30), server_default=sa.text("'daily'"), nullable=False),
            sa.Column("scheduled_date", sa.Date(), nullable=False),
            sa.Column("status", sa.String(length=30), server_default=sa.text("'ready'"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        _ensure_index(inspector, "quizzes", "ix_quizzes_id", ["id"])
        _ensure_index(inspector, "quizzes", "ix_quizzes_user_id", ["user_id"])
        _ensure_index(inspector, "quizzes", "ix_quizzes_topic", ["topic"])

    if "quiz_questions" not in existing_tables:
        op.create_table(
            "quiz_questions",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("quiz_id", sa.Integer(), nullable=False),
            sa.Column("question_format", sa.String(length=40), server_default=sa.text("'mcq'"), nullable=False),
            sa.Column("difficulty", sa.String(length=30), server_default=sa.text("'medium'"), nullable=False),
            sa.Column("topic", sa.String(length=160), nullable=False),
            sa.Column("question_text", sa.Text(), nullable=False),
            sa.Column("options_json", sa.Text(), server_default=sa.text("'[]'"), nullable=False),
            sa.Column("correct_answer", sa.String(length=500), nullable=False),
            sa.Column("explanation", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["quiz_id"], ["quizzes.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        _ensure_index(inspector, "quiz_questions", "ix_quiz_questions_id", ["id"])
        _ensure_index(inspector, "quiz_questions", "ix_quiz_questions_quiz_id", ["quiz_id"])

    if "quiz_attempts" not in existing_tables:
        op.create_table(
            "quiz_attempts",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("quiz_id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("score", sa.Integer(), nullable=False),
            sa.Column("total_questions", sa.Integer(), nullable=False),
            sa.Column("percentage", sa.Float(), nullable=False),
            sa.Column("answers_json", sa.Text(), nullable=False),
            sa.Column("feedback_json", sa.Text(), nullable=False),
            sa.Column("weak_topics_json", sa.Text(), server_default=sa.text("'[]'"), nullable=False),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["quiz_id"], ["quizzes.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        _ensure_index(inspector, "quiz_attempts", "ix_quiz_attempts_id", ["id"])
        _ensure_index(inspector, "quiz_attempts", "ix_quiz_attempts_quiz_id", ["quiz_id"])
        _ensure_index(inspector, "quiz_attempts", "ix_quiz_attempts_user_id", ["user_id"])

    if "student_progress" not in existing_tables:
        op.create_table(
            "student_progress",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("skills_learned_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
            sa.Column("skills_remaining_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
            sa.Column("assessments_completed", sa.Integer(), server_default=sa.text("0"), nullable=False),
            sa.Column("avg_assessment_score", sa.Float(), server_default=sa.text("0"), nullable=False),
            sa.Column("quizzes_completed", sa.Integer(), server_default=sa.text("0"), nullable=False),
            sa.Column("avg_quiz_score", sa.Float(), server_default=sa.text("0"), nullable=False),
            sa.Column("roadmap_completion_percent", sa.Float(), server_default=sa.text("0"), nullable=False),
            sa.Column("weekly_activity_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
            sa.Column("strong_topics_json", sa.Text(), server_default=sa.text("'[]'"), nullable=False),
            sa.Column("weak_topics_json", sa.Text(), server_default=sa.text("'[]'"), nullable=False),
            sa.Column("overall_progress_percent", sa.Float(), server_default=sa.text("0"), nullable=False),
            sa.Column("recommendation_summary", sa.Text(), server_default=sa.text("''"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.CheckConstraint(
                "overall_progress_percent >= 0 AND overall_progress_percent <= 100",
                name="ck_student_progress_overall_range",
            ),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        _ensure_index(inspector, "student_progress", "ix_student_progress_id", ["id"])
        _ensure_index(inspector, "student_progress", "ix_student_progress_user_id", ["user_id"], unique=True)

    if "agent_execution_logs" not in existing_tables:
        op.create_table(
            "agent_execution_logs",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=False),
            sa.Column("orchestration_id", sa.String(length=64), nullable=False),
            sa.Column("agent_name", sa.String(length=100), nullable=False),
            sa.Column("intent", sa.String(length=80), nullable=False),
            sa.Column("selected_agents_json", sa.Text(), server_default=sa.text("'[]'"), nullable=False),
            sa.Column("execution_mode", sa.String(length=40), server_default=sa.text("'structured_fallback'"), nullable=False),
            sa.Column("status", sa.String(length=30), server_default=sa.text("'completed'"), nullable=False),
            sa.Column("latency_ms", sa.Integer(), server_default=sa.text("0"), nullable=False),
            sa.Column("input_summary", sa.Text(), nullable=True),
            sa.Column("output_summary", sa.Text(), nullable=True),
            sa.Column("error_message", sa.Text(), nullable=True),
            sa.Column("langsmith_run_id", sa.String(length=120), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        _ensure_index(inspector, "agent_execution_logs", "ix_agent_execution_logs_id", ["id"])
        _ensure_index(inspector, "agent_execution_logs", "ix_agent_execution_logs_user_id", ["user_id"])
        _ensure_index(inspector, "agent_execution_logs", "ix_agent_execution_logs_orchestration_id", ["orchestration_id"])
        _ensure_index(inspector, "agent_execution_logs", "ix_agent_execution_logs_agent_name", ["agent_name"])


def downgrade() -> None:
    for table_name in [
        "agent_execution_logs",
        "student_progress",
        "quiz_attempts",
        "quiz_questions",
        "quizzes",
        "assessment_results",
        "roadmap_tasks",
        "roadmap_phases",
        "learning_roadmaps",
        "skill_development_modules",
        "exam_prep_plans",
        "exams",
        "career_goals",
        "job_roles",
    ]:
        op.drop_table(table_name)
