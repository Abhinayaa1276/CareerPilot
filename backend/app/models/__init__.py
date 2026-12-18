from app.models.user import User, StudentProfile
from app.models.email_verification import EmailVerificationToken
from app.models.password_reset import PasswordResetToken
from app.models.career import Career
from app.models.skill import Skill, StudentSkill, CareerSkill
from app.models.assessment import Assessment, AssessmentQuestion, AssessmentAttempt, AssessmentAnswer
from app.models.skill_gap import SkillGap
from app.models.roadmap import Roadmap, RoadmapStep
from app.models.resource import LearningResource
from app.models.progress import Progress
from app.models.revoked_token import RevokedToken
from app.models.chat import ChatMessage, Conversation
from app.models.contact import ContactInquiry
from app.models.module2 import (
    AgentExecutionLog,
    AssessmentResult,
    CareerGoal,
    ExamCatalog,
    ExamPrepPlan,
    JobRole,
    LearningRoadmap,
    Quiz,
    QuizAttempt,
    QuizQuestion,
    RoadmapPhase,
    RoadmapTask,
    SkillDevelopmentModule,
    StudentProgress,
)
from app.models.coding import (
    CodeSubmission,
    CodingAssessmentAttempt,
    CodingAttemptQuestion,
    CodingQuestion,
    CodingTestCase,
    StudentCodingQuestionHistory,
)
from app.models.badge import Badge, UserBadge
from app.models.career_recommendation import (
    AcademicBranch,
    BranchCareerMapping,
    JobRoleSkill,
    RecommendationSnapshot,
    StudentCareerPreference,
)
from app.models.settings_support import StudentSettings, SupportTicket
from app.models.admin_audit import AdminAuditLog
from app.models.agent_approval import AgentPendingApproval
