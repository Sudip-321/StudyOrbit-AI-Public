"""
SQLAlchemy models initialization.
Exports all models so Alembic can detect metadata.
"""

from app.db.base import Base
from app.models.base import TimestampMixin
from app.models.user import User
from app.models.refresh_token import RefreshToken
from app.models.password_reset import PasswordResetToken
from app.models.email_verification_token import EmailVerificationToken
from app.models.student_profile import StudentProfile, StudentSubject
from app.models.academic import (
    SubjectUnit,
    SubjectTopic,
    TopicPrerequisite,
    UploadedDocument,
    DocumentChunk,
    SyllabusExtractionJob,
)
from app.models.study_plan import StudyPlan
from app.models.admin_profile import AdminProfile
from app.models.platform_settings import PlatformSettings
from app.models.workflow import (
    AIWorkflow,
    AgentExecutionRecord,
    WorkflowCheckpoint,
    AIUsageEvent,
)
from app.models.scheduling import (
    StudentAvailabilitySetting,
    AvailabilityWindow,
    AvailabilityException,
    Examination,
    StudyPlanVersion,
    StudySession,
    StudySessionActivity,
    RevisionSchedule,
    ReschedulingProposal,
    PlanValidationResult,
    FocusTimerLog,
    Notification,
)
from app.models.learning import (
    DocumentEmbedding,
    TutorConversation,
    TutorMessage,
    MessageCitation,
    AcademicNote,
    AcademicDiagram,
    FlashcardDeck,
    Flashcard,
    FlashcardReview,
    PracticeQuestionSet,
    AcademicExportRecord,
)
from app.models.assessment import (
    QuestionBankItem,
    Assessment,
    AssessmentSection,
    AssessmentQuestion,
    AssessmentAttempt,
    AttemptAnswer,
    TopicAssessmentEvidence,
    AssessmentRevisionRecommendation,
    VivaSession,
    VivaTurn,
)
from app.models.learning_twin import (
    AcademicLearningEvent,
    StudentLearningTwin,
    TopicLearningState,
    LearningSnapshot,
    LearningRecommendation,
    WhatIfSimulation,
    LearningTwinJobRun,
)
from app.models.knowledge_graph import (
    KnowledgeGraphNode,
    KnowledgeGraphRelationship,
    KnowledgeGraphGenerationRun,
    LearningPathProposal,
)
from app.models.exam_survival import (
    ExamSurvivalPlan,
    RevisionKit,
    PastPaperAnalysisRecord,
    ExtractedPastQuestion,
    AdvancedFocusSession,
)
from app.models.governance import AdminAnnouncement, AdminAuditLog

__all__ = [
    "Base",
    "TimestampMixin",
    "User",
    "RefreshToken",
    "PasswordResetToken",
    "EmailVerificationToken",
    "StudentProfile",
    "StudentSubject",
    "SubjectUnit",
    "SubjectTopic",
    "TopicPrerequisite",
    "UploadedDocument",
    "DocumentChunk",
    "SyllabusExtractionJob",
    "StudyPlan",
    "AdminProfile",
    "PlatformSettings",
    "AIWorkflow",
    "AgentExecutionRecord",
    "WorkflowCheckpoint",
    "AIUsageEvent",
    "StudentAvailabilitySetting",
    "AvailabilityWindow",
    "AvailabilityException",
    "Examination",
    "StudyPlanVersion",
    "StudySession",
    "StudySessionActivity",
    "RevisionSchedule",
    "ReschedulingProposal",
    "PlanValidationResult",
    "FocusTimerLog",
    "Notification",
    "DocumentEmbedding",
    "TutorConversation",
    "TutorMessage",
    "MessageCitation",
    "AcademicNote",
    "AcademicDiagram",
    "FlashcardDeck",
    "Flashcard",
    "FlashcardReview",
    "PracticeQuestionSet",
    "AcademicExportRecord",
    "QuestionBankItem",
    "Assessment",
    "AssessmentSection",
    "AssessmentQuestion",
    "AssessmentAttempt",
    "AttemptAnswer",
    "TopicAssessmentEvidence",
    "AssessmentRevisionRecommendation",
    "VivaSession",
    "VivaTurn",
    "AcademicLearningEvent",
    "StudentLearningTwin",
    "TopicLearningState",
    "LearningSnapshot",
    "LearningRecommendation",
    "WhatIfSimulation",
    "LearningTwinJobRun",
    "KnowledgeGraphNode",
    "KnowledgeGraphRelationship",
    "KnowledgeGraphGenerationRun",
    "LearningPathProposal",
    "ExamSurvivalPlan",
    "RevisionKit",
    "PastPaperAnalysisRecord",
    "ExtractedPastQuestion",
    "AdvancedFocusSession",
    "AdminAnnouncement",
    "AdminAuditLog",
]
