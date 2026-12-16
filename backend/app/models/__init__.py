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
from app.models.chat import ChatMessage
from app.models.contact import ContactInquiry
