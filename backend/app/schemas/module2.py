"""Pydantic schemas for Module 2 multi-agent AI career guidance, roadmaps, assessments, quizzes, and progress."""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


class OrchestrateRequest(BaseModel):
    query: str = Field(min_length=2, max_length=4000)
    goal_type: Literal[
        "auto",
        "job_preparation",
        "exam_preparation",
        "skill_analysis",
        "skill_development",
        "roadmap_generation",
        "daily_assessment",
        "daily_quiz",
        "progress_tracking",
    ] = "auto"
    target_role: str | None = Field(default=None, max_length=160)
    target_skill: str | None = Field(default=None, max_length=160)
    target_exam: str | None = Field(default=None, max_length=160)
    difficulty: Literal["beginner", "intermediate", "advanced", "easy", "medium", "hard"] | None = None
    require_approval: bool = False


class AgentStepTrace(BaseModel):
    agent_name: str
    status: str
    execution_mode: str
    latency_ms: int
    summary: str


class OrchestrateResponse(BaseModel):
    orchestration_id: str
    intent: str
    status: str = "completed"
    execution_mode: str = "structured_fallback"
    selected_agents: list[str]
    student_snapshot: dict[str, Any]
    guidance_summary: str
    recommended_next_actions: list[str]
    agent_outputs: dict[str, Any]
    execution_trace: list[AgentStepTrace]
    pending_approval: dict[str, Any] | None = None
    missing_info: list[str] = Field(default_factory=list)
    telemetry: dict[str, Any] | None = None
    langsmith_enabled: bool


class AgentStatusOut(BaseModel):
    orchestrator_ready: bool
    llm_configured: bool
    llm_model: str
    langsmith_enabled: bool
    langsmith_project: str
    registered_agents: list[str]
    mcp_tools: list[dict[str, Any]] = Field(default_factory=list)
    recent_executions: list[dict[str, Any]]


class MCPCallRequest(BaseModel):
    tool_name: str = Field(min_length=2, max_length=120)
    arguments: dict[str, Any] = Field(default_factory=dict)


class MCPCallResponse(BaseModel):
    tool_name: str
    status: str = "completed"
    result: dict[str, Any]


# --- Job Preparation Agent ---
class JobRoleOut(BaseModel):
    id: int
    title: str
    category: str
    overview: str
    required_skills: list[dict[str, Any]]
    eligibility_requirements: str
    technical_interview_topics: list[str]
    aptitude_topics: list[str]
    coding_requirements: str
    communication_requirements: str


class JobPrepareRequest(BaseModel):
    job_role_id: int | None = None
    job_title: str | None = Field(default=None, max_length=160)
    custom_focus: str | None = Field(default=None, max_length=500)

    @model_validator(mode="before")
    @classmethod
    def _reject_client_approval_fields(cls, data: Any) -> Any:
        if isinstance(data, dict):
            forbidden = {"approved_actions", "approval_user_id"} & set(data.keys())
            if forbidden:
                raise ValueError(
                    "Client-supplied approval fields are not permitted; confirm via /api/agents/approvals/confirm."
                )
        return data


class JobPreparationPlanOut(BaseModel):
    job_role: JobRoleOut
    student_readiness_note: str
    preparation_plan: list[str]
    interview_checklist: list[str]
    execution_mode: str
    langsmith_run_id: str | None = None
    pending_approval: dict[str, Any] | None = None
    agent_telemetry: dict[str, Any] | None = None


class AgentApprovalConfirmRequest(BaseModel):
    approval_token: str = Field(min_length=16, max_length=256)
    decision: Literal["approve", "reject"]


class AgentApprovalConfirmOut(BaseModel):
    approval_status: Literal["completed", "rejected"]
    execution_id: str
    agent_name: str
    goal_updated: bool = False
    result: JobPreparationPlanOut | None = None


class PendingApprovalSummaryOut(BaseModel):
    id: int
    execution_id: str
    agent_name: str
    tool_name: str
    action_label: str
    current_arguments: dict[str, Any]
    proposed_arguments: dict[str, Any]
    status: str
    expires_at: str
    created_at: str | None = None


# --- Exam Preparation Agent ---
class ExamCatalogOut(BaseModel):
    id: int
    name: str
    category: str
    exam_code: str | None = None
    relevant_branches: list[str] = Field(default_factory=list)
    is_branch_specific: bool = False
    resources: list[dict[str, Any]] = Field(default_factory=list)
    is_recommended: bool = False
    branch_relevance: int = 1
    description: str
    sections: list[str]
    syllabus: dict[str, list[str]]
    official_notice: str


class ExamPrepareRequest(BaseModel):
    exam_id: int | None = None
    exam_name: str | None = Field(default=None, max_length=160)
    weak_subjects: list[str] = Field(default_factory=list)
    hours_per_day: int = Field(default=2, ge=1, le=12)
    preparation_level: str | None = Field(default=None, max_length=40)


class ExamPreparationPlanOut(BaseModel):
    exam: ExamCatalogOut
    topic_wise_plan: list[dict[str, Any]]
    practice_questions: list[dict[str, Any]]
    weak_subjects: list[str]
    evaluation_guidance: str
    recommended_coding_questions: list[dict[str, Any]] = Field(default_factory=list)
    execution_mode: str
    langsmith_run_id: str | None = None
    agent_telemetry: dict[str, Any] | None = None


# --- Skill Analysis Agent ---
class SkillAnalyzeRequest(BaseModel):
    target_role: str | None = Field(default=None, max_length=160)
    job_role_id: int | None = None


class SkillGapReportItem(BaseModel):
    skill_id: int | None = None
    skill_name: str
    current_level: int
    current_label: str
    required_level: int
    required_label: str
    gap_score: int
    priority: str
    status: Literal["missing", "needs_improvement", "meets_target"]
    recommendation: str


class SkillAnalysisReportOut(BaseModel):
    target_role: str
    existing_skills: list[dict[str, Any]]
    missing_skills: list[str]
    skills_needing_improvement: list[str]
    strong_skills: list[str]
    gap_report: list[SkillGapReportItem]
    readiness_percent: float
    ai_summary: str
    execution_mode: str
    langsmith_run_id: str | None = None
    agent_telemetry: dict[str, Any] | None = None


# --- Skill Development Agent ---
class SkillDevelopRequest(BaseModel):
    skill_name: str = Field(min_length=1, max_length=120)
    level: Literal["beginner", "intermediate", "advanced"] = "beginner"
    hours_per_week: int | None = Field(default=None, ge=1, le=70)
    target_role: str | None = Field(default=None, max_length=160)


class SkillTopicModuleOut(BaseModel):
    id: int
    skill_name: str
    category: str
    difficulty_level: str
    topic_title: str
    learning_objectives: list[str]
    practice_exercise: str
    resources: list[dict[str, Any]]
    completed: bool


class SkillDevelopmentOut(BaseModel):
    skill_name: str
    category: str
    level: str
    modules: list[SkillTopicModuleOut]
    completed_count: int
    total_count: int
    execution_mode: str
    learning_strategy: dict[str, Any] | None = None
    langsmith_run_id: str | None = None
    agent_telemetry: dict[str, Any] | None = None


# --- Roadmap Generation Agent ---
class RoadmapGenerateRequest(BaseModel):
    roadmap_type: Literal["job_preparation", "skill_development"] = "job_preparation"
    target: str | None = Field(default=None, max_length=160)
    start_date: date | None = None
    duration_weeks: int = Field(default=8, ge=1, le=24)
    hours_per_week: int | None = Field(default=None, ge=1, le=70)
    force_new: bool = False


class RoadmapTaskOut(BaseModel):
    id: int
    phase_id: int
    sequence: int
    title: str
    learning_topic: str
    daily_task_description: str
    estimated_duration: str
    priority: str
    completion_status: str
    completed: bool
    due_date: date | None = None


class RoadmapPhaseOut(BaseModel):
    id: int
    phase_number: int
    phase_name: str
    learning_topics: list[str]
    estimated_duration: str
    priority: str
    completion_status: str
    tasks: list[RoadmapTaskOut] = Field(default_factory=list)


class LearningRoadmapOut(BaseModel):
    id: int
    student_id: int
    roadmap_type: str
    target_job_or_skill: str
    title: str
    learning_phase: str
    daily_tasks_summary: str
    learning_topics_summary: str
    estimated_duration: str
    priority: str
    completion_status: str
    start_date: date
    target_completion_date: date
    completion_percent: float
    phases: list[RoadmapPhaseOut] = Field(default_factory=list)
    execution_mode: str = "structured_fallback"
    roadmap_details: dict[str, Any] | None = None
    langsmith_run_id: str | None = None
    agent_telemetry: dict[str, Any] | None = None
    draft_only: bool = False
    pending_approval: dict[str, Any] | None = None


class RoadmapTaskUpdateIn(BaseModel):
    completed: bool
    completion_status: Literal["pending", "in_progress", "completed"] | None = None


# --- Daily Assessment Agent ---
class AssessmentGenerateRequest(BaseModel):
    category: Literal["practical", "daily", "topic", "job", "skill"] = "practical"
    branch_code: str | None = Field(default=None, max_length=40)
    subject: str | None = Field(default=None, max_length=120)
    topic: str | None = Field(default=None, max_length=160)
    job_role: str | None = Field(default=None, max_length=160)
    difficulty: Literal["beginner", "intermediate", "advanced"] = "intermediate"
    answer_format: Literal["numerical", "written", "coding", "mcq", "short_answer"] | None = None
    question_count: int = Field(default=5, ge=3, le=12)
    duration_minutes: int = Field(default=20, ge=5, le=90)
    use_llm: bool = False


class AssessmentQuestionOut(BaseModel):
    id: int
    assessment_id: int
    question: str
    question_type: str
    answer_format: str = "mcq"
    difficulty: str
    branch_code: str | None = None
    subject: str | None = None
    topic: str | None = None
    unit: str | None = None
    min_length: int | None = None
    max_length: int | None = None
    marks: float = 5.0
    options: list[str]
    skill_id: int | None = None


class AssessmentPackageOut(BaseModel):
    id: int
    title: str
    description: str | None = None
    category: str
    assessment_mode: str = "practical"
    branch_code: str | None = None
    subject: str | None = None
    topic: str
    difficulty: str
    duration_minutes: int
    total_marks: float = 0.0
    programming_required: bool | None = None
    programming_reason: str | None = None
    profile_incomplete: bool = False
    profile_completion_prompt: str | None = None
    supported_answer_formats: list[str] = Field(default_factory=list)
    questions: list[AssessmentQuestionOut]
    recommended_coding_questions: list[dict[str, Any]] = Field(default_factory=list)
    execution_mode: str = "structured_fallback"
    selection_rationale: str | None = None
    langsmith_run_id: str | None = None
    agent_telemetry: dict[str, Any] | None = None


class AssessmentAnswerIn(BaseModel):
    question_id: int
    answer: str = Field(min_length=1, max_length=5000)


class AssessmentSubmitRequest(BaseModel):
    assessment_id: int
    time_taken_seconds: int = Field(default=0, ge=0, le=10800)
    answers: list[AssessmentAnswerIn] = Field(min_length=1)


class AssessmentResultOut(BaseModel):
    result_id: int
    attempt_id: int
    assessment_id: int
    topic: str
    branch_code: str | None = None
    subject: str | None = None
    answer_format: str | None = None
    score: int
    total_questions: int
    obtained_marks: float = 0.0
    max_marks: float = 0.0
    needs_review: bool = False
    percentage: float
    time_taken_seconds: int
    weak_topics: list[str]
    feedback_summary: str
    question_breakdown: list[dict[str, Any]]
    created_at: datetime | None = None


# --- Daily Quiz Agent ---
class QuizGenerateRequest(BaseModel):
    topic: str | None = Field(default=None, max_length=160)
    subject: str | None = Field(default=None, max_length=120)
    branch_code: str | None = Field(default=None, max_length=40)
    category: Literal["auto", "branch", "common"] = "auto"
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    quiz_type: Literal["daily", "topic"] = "daily"
    question_count: int = Field(default=8, ge=3, le=20)
    negative_marking: float = Field(default=0.0, ge=0.0, le=2.0)
    use_llm: bool = False


class QuizQuestionOut(BaseModel):
    id: int
    question_format: str
    difficulty: str
    branch_code: str | None = None
    subject: str | None = None
    category: str = "branch"
    topic: str
    marks: float = 1.0
    negative_marks: float = 0.0
    question_text: str
    options: list[str]


class QuizPackageOut(BaseModel):
    id: int
    title: str
    topic: str
    branch_code: str | None = None
    subject: str | None = None
    category: str = "branch"
    difficulty: str
    quiz_type: str
    duration_minutes: int = 10
    negative_marking: float = 0.0
    scheduled_date: date
    status: str
    questions: list[QuizQuestionOut]
    recent_attempts: list[dict[str, Any]] = Field(default_factory=list)
    execution_mode: str = "structured_fallback"
    selection_rationale: str | None = None
    langsmith_run_id: str | None = None
    agent_telemetry: dict[str, Any] | None = None


class QuizAnswerIn(BaseModel):
    question_id: int
    answer: str = Field(min_length=1, max_length=1000)


class QuizSubmitRequest(BaseModel):
    quiz_id: int
    answers: list[QuizAnswerIn] = Field(min_length=1)


class QuizAttemptOut(BaseModel):
    attempt_id: int
    quiz_id: int
    topic: str
    branch_code: str | None = None
    subject: str | None = None
    category: str | None = None
    difficulty: str | None = None
    score: int
    total_questions: int
    correct_count: int = 0
    incorrect_count: int = 0
    obtained_marks: float = 0.0
    max_marks: float = 0.0
    percentage: float
    weak_topics: list[str]
    feedback: list[dict[str, Any]]
    completed_at: datetime


# --- Progress Tracking Agent ---
class StudentProgressOut(BaseModel):
    user_id: int
    skills_learned_count: int
    skills_remaining_count: int
    assessments_completed: int
    avg_assessment_score: float
    quizzes_completed: int
    avg_quiz_score: float
    roadmap_completion_percent: float
    weekly_activity_count: int
    strong_topics: list[str]
    weak_topics: list[str]
    overall_progress_percent: float
    recommendation_summary: str
    practical_analytics: dict[str, Any] = Field(default_factory=dict)
    quiz_analytics: dict[str, Any] = Field(default_factory=dict)


class ProgressAnalyticsOut(BaseModel):
    summary: StudentProgressOut
    recent_assessments: list[dict[str, Any]]
    recent_quizzes: list[dict[str, Any]]
    roadmap_progress: list[dict[str, Any]]
    recommendations: list[str]
    execution_mode: str
    delayed_milestones: list[dict[str, Any]] = Field(default_factory=list)
    incomplete_activities: dict[str, Any] = Field(default_factory=dict)
    performance_trends: dict[str, Any] = Field(default_factory=dict)
    missing_data: list[str] = Field(default_factory=list)
    langsmith_run_id: str | None = None
    agent_telemetry: dict[str, Any] | None = None
