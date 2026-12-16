"""Pydantic schemas for the Coding Assessment IDE and Admin test-case management."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

LanguageLiteral = Literal["c", "python", "java"]
ModeLiteral = Literal["practice", "assessment"]
DifficultyLiteral = Literal["easy", "medium", "hard"]
ReusePolicyLiteral = Literal["prefer_unseen", "avoid_consecutive", "strict_unseen"]


class PublicTestCaseOut(BaseModel):
    id: int
    order_index: int
    input_data: str
    expected_output: str


class CodingQuestionSummaryOut(BaseModel):
    id: int
    title: str
    slug: str
    difficulty: str
    category: str
    marks: int
    time_limit_seconds: int
    memory_limit_mb: int
    attempt_limit: int | None = None
    assessment_id: int | None = None
    is_published: bool


class CodingQuestionDetailOut(CodingQuestionSummaryOut):
    description: str
    input_format: str
    output_format: str
    constraints: str
    sample_input: str
    sample_output: str
    sample_explanation: str | None = None
    starter_code: dict[str, str]
    hints: str | None = None
    sample_test_cases: list[PublicTestCaseOut]
    hidden_test_cases_count: int


class CodingRunRequest(BaseModel):
    question_id: int
    language: LanguageLiteral
    source_code: str = Field(min_length=1, max_length=32768)
    custom_input: str | None = Field(default=None, max_length=16384)
    use_custom_input: bool = False


class CodingRunResponse(BaseModel):
    question_id: int
    language: str
    execution_status: str
    stdout: str
    stderr: str
    compile_output: str
    execution_time_ms: int
    engine: str
    error_message: str | None = None
    used_input: str
    expected_sample_output: str | None = None
    sample_passed: bool | None = None


class CodingSubmitRequest(BaseModel):
    question_id: int
    language: LanguageLiteral
    source_code: str = Field(min_length=1, max_length=32768)
    mode: ModeLiteral = "practice"
    assessment_id: int | None = None
    time_taken_seconds: int = Field(default=0, ge=0, le=10800)


class SafeTestCaseResultOut(BaseModel):
    case_number: int
    is_hidden: bool
    passed: bool
    execution_status: str
    execution_time_ms: int
    input_data: str | None = None
    expected_output: str | None = None
    actual_output: str | None = None
    error: str | None = None


class CodingSubmissionOut(BaseModel):
    id: int
    user_id: int
    question_id: int
    question_title: str
    assessment_id: int | None = None
    mode: str
    language: str
    source_code: str
    passed_test_cases: int
    total_test_cases: int
    score: float
    max_score: float
    execution_status: str
    execution_time_ms: int
    stdout_preview: str | None = None
    stderr_preview: str | None = None
    test_results: list[SafeTestCaseResultOut] = Field(default_factory=list)
    submitted_at: datetime


# --- Admin Management Schemas ---
class AdminTestCaseIn(BaseModel):
    input_data: str = Field(default="", max_length=16384)
    expected_output: str = Field(default="", max_length=16384)
    is_sample: bool = False
    is_hidden: bool = True
    marks_weight: int = Field(default=1, ge=1, le=20)
    order_index: int = Field(default=1, ge=1, le=100)


class AdminTestCaseOut(AdminTestCaseIn):
    id: int


class AdminCodingQuestionIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=5, max_length=8000)
    input_format: str = Field(min_length=2, max_length=2000)
    output_format: str = Field(min_length=2, max_length=2000)
    constraints: str = Field(min_length=2, max_length=2000)
    sample_input: str = Field(default="", max_length=4000)
    sample_output: str = Field(default="", max_length=4000)
    sample_explanation: str | None = Field(default=None, max_length=2000)
    difficulty: Literal["easy", "medium", "hard"] = "easy"
    category: str = Field(min_length=2, max_length=80)
    marks: int = Field(default=10, ge=1, le=100)
    time_limit_seconds: int = Field(default=5, ge=1, le=15)
    memory_limit_mb: int = Field(default=128, ge=64, le=512)
    attempt_limit: int | None = Field(default=None, ge=1, le=20)
    assessment_id: int | None = None
    starter_code: dict[str, str] | None = None
    hints: str | None = Field(default=None, max_length=2000)
    is_published: bool = True
    test_cases: list[AdminTestCaseIn] = Field(min_length=1, max_length=30)


class AdminQuestionUsageStatsOut(BaseModel):
    attempts_assigned: int = 0
    total_submissions: int = 0
    passed_submissions: int = 0
    pass_rate_percent: float = 0.0
    avg_score_percent: float = 0.0


class AdminCodingQuestionOut(BaseModel):
    id: int
    title: str
    slug: str
    description: str
    input_format: str
    output_format: str
    constraints: str
    sample_input: str
    sample_output: str
    sample_explanation: str | None = None
    difficulty: str
    category: str
    marks: int
    time_limit_seconds: int
    memory_limit_mb: int
    attempt_limit: int | None = None
    assessment_id: int | None = None
    starter_code: dict[str, str]
    hints: str | None = None
    is_published: bool
    test_cases: list[AdminTestCaseOut]
    usage_stats: AdminQuestionUsageStatsOut = AdminQuestionUsageStatsOut()


class AdminPublishToggleIn(BaseModel):
    is_published: bool


class AdminBulkImportIn(BaseModel):
    questions: list[AdminCodingQuestionIn] = Field(min_length=1, max_length=50)


class AdminBulkImportOut(BaseModel):
    created_count: int
    skipped_titles: list[str] = Field(default_factory=list)
    questions: list[AdminCodingQuestionOut] = Field(default_factory=list)


# --- Multi-Question Dynamic Coding Assessment Schemas ---
class AssessmentStartRequest(BaseModel):
    difficulty: DifficultyLiteral = "easy"
    language: LanguageLiteral = "python"
    question_count: Literal[5, 10, 15] = 5
    duration_minutes: int | None = Field(default=None, ge=5, le=240)
    reuse_policy: ReusePolicyLiteral = "prefer_unseen"


class AttemptQuestionStateOut(BaseModel):
    attempt_question_id: int
    order_index: int
    question_id: int
    title: str
    difficulty: str
    category: str
    marks: int
    time_limit_seconds: int
    memory_limit_mb: int
    description: str
    input_format: str
    output_format: str
    constraints: str
    sample_input: str
    sample_output: str
    sample_explanation: str | None = None
    sample_test_cases: list[PublicTestCaseOut]
    hidden_test_cases_count: int
    starter_code: dict[str, str]
    active_language: str
    code_drafts: dict[str, str]
    marked_for_review: bool
    is_answered: bool
    best_score: float
    max_score: float
    passed_test_cases: int
    total_test_cases: int
    execution_status: str
    latest_submission: CodingSubmissionOut | None = None


class CodingAttemptSummaryOut(BaseModel):
    id: int
    title: str
    difficulty: str
    default_language: str
    question_count: int
    duration_minutes: int
    reuse_policy: str
    status: str
    started_at: datetime
    expires_at: datetime
    submitted_at: datetime | None = None
    remaining_seconds: int
    time_taken_seconds: int
    total_marks: float
    obtained_marks: float
    percentage: float
    solved_count: int
    partial_count: int
    unsolved_count: int
    passed_test_cases: int
    total_test_cases: int
    answered_count: int = 0


class CodingAttemptDetailOut(CodingAttemptSummaryOut):
    questions: list[AttemptQuestionStateOut] = Field(default_factory=list)


class AttemptConfigOut(BaseModel):
    difficulties: list[dict[str, Any]]
    languages: list[dict[str, Any]]
    question_count_options: list[int]
    duration_matrix: dict[str, dict[int, int]]
    reuse_policies: list[dict[str, str]]
    available_counts: dict[str, int]
    unseen_counts: dict[str, int]
    topics_by_difficulty: dict[str, list[str]]
    engine_capabilities: dict[str, Any]
    active_attempt: CodingAttemptSummaryOut | None = None
    recent_attempts: list[CodingAttemptSummaryOut] = Field(default_factory=list)


class AttemptDraftSaveIn(BaseModel):
    language: LanguageLiteral
    source_code: str = Field(max_length=32768)
    marked_for_review: bool | None = None


class AttemptRunCodeIn(BaseModel):
    question_id: int
    language: LanguageLiteral
    source_code: str = Field(min_length=1, max_length=32768)
    custom_input: str | None = Field(default=None, max_length=16384)
    use_custom_input: bool = False


class AttemptSubmitCodeIn(BaseModel):
    question_id: int
    language: LanguageLiteral
    source_code: str = Field(min_length=1, max_length=32768)


class AttemptSubmitCodeOut(BaseModel):
    submission: CodingSubmissionOut
    attempt_question: AttemptQuestionStateOut


class AttemptFinalSubmitIn(BaseModel):
    auto_submitted: bool = False


class TopicPerformanceOut(BaseModel):
    topic: str
    questions_count: int
    solved_count: int
    obtained_marks: float
    total_marks: float
    percentage: float


class QuestionResultBreakdownOut(BaseModel):
    order_index: int
    question_id: int
    title: str
    topic: str
    difficulty: str
    language: str
    execution_status: str
    passed_test_cases: int
    total_test_cases: int
    obtained_marks: float
    max_score: float
    percentage: float
    status_label: str


class CodingAttemptResultOut(BaseModel):
    attempt_id: int
    title: str
    difficulty: str
    default_language: str
    status: str
    started_at: datetime
    submitted_at: datetime | None = None
    time_taken_seconds: int
    duration_minutes: int
    total_marks: float
    obtained_marks: float
    overall_percentage: float
    solved_count: int
    partial_count: int
    unsolved_count: int
    passed_test_cases: int
    total_test_cases: int
    question_results: list[QuestionResultBreakdownOut]
    topic_performance: list[TopicPerformanceOut]
    strong_topics: list[str]
    weak_topics: list[str]
    suggested_topics: list[str]
    progress_updated: bool = True
