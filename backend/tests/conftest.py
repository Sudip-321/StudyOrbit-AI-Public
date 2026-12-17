"""
Pytest configuration and shared fixtures for StudyOrbit AI backend.
Ensures 100% test isolation using a dedicated PostgreSQL test database: studyorbit_test_db.
The development/production database (studyorbit_db) is NEVER touched during testing.
"""

import os
import sys

# CRITICAL: Force test database environment before importing any app modules
os.environ["POSTGRES_DB"] = "studyorbit_test_db"
os.environ["DATABASE_URL"] = "postgresql+psycopg://postgres:postgres@localhost:5432/studyorbit_test_db"
os.environ["EMAIL_PROVIDER"] = "console"
os.environ["ENVIRONMENT"] = "testing"
os.environ.setdefault("EMAIL_VERIFICATION_REQUIRED", "False")

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app.core.config import get_settings
get_settings.cache_clear()

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from app.core.config import Settings
from app.db.base import Base
from app.db.session import engine, SessionLocal
from app.api.deps import reset_rate_limits
from app.main import app

# Import all models to ensure they register on Base.metadata
from app.models.user import User
from app.models.student_profile import StudentProfile, StudentSubject
from app.models.academic import (
    SubjectUnit,
    SubjectTopic,
    TopicPrerequisite,
    UploadedDocument,
    DocumentChunk,
    SyllabusExtractionJob,
)
from app.models.workflow import (
    AIWorkflow,
    AgentExecutionRecord,
    WorkflowCheckpoint,
    AIUsageEvent,
)
from app.models.refresh_token import RefreshToken
from app.models.password_reset import PasswordResetToken
from app.models.email_verification_token import EmailVerificationToken
from app.models.study_plan import StudyPlan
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
from app.models.admin_profile import AdminProfile
from app.models.platform_settings import PlatformSettings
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


@pytest.fixture(scope="session", autouse=True)
def setup_test_database():
    """
    Session-level fixture that verifies studyorbit_test_db is active,
    ensures its schema is created, and verifies strict database isolation.
    """
    settings = get_settings()
    assert "studyorbit_test_db" in settings.sqlalchemy_database_uri, (
        f"CRITICAL TEST ISOLATION FAILURE: Expected studyorbit_test_db, got {settings.sqlalchemy_database_uri}"
    )

    # Ensure all tables exist in studyorbit_test_db
    Base.metadata.create_all(bind=engine)

    # Ensure schema migrations are reflected in test database
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS is_email_verified BOOLEAN NOT NULL DEFAULT FALSE;"))
        conn.execute(text("ALTER TABLE users ADD COLUMN IF NOT EXISTS email_verified_at TIMESTAMPTZ;"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_users_is_email_verified ON users (is_email_verified);"))

        # Phase 4 student_subjects upgrades
        conn.execute(text("ALTER TABLE student_subjects ADD COLUMN IF NOT EXISTS user_id INTEGER REFERENCES users(id) ON DELETE CASCADE;"))
        conn.execute(text("ALTER TABLE student_subjects ADD COLUMN IF NOT EXISTS priority VARCHAR(20) NOT NULL DEFAULT 'medium';"))
        conn.execute(text("ALTER TABLE student_subjects ADD COLUMN IF NOT EXISTS difficulty VARCHAR(20) NOT NULL DEFAULT 'medium';"))
        conn.execute(text("ALTER TABLE student_subjects ADD COLUMN IF NOT EXISTS color VARCHAR(30) DEFAULT '#6366F1';"))
        conn.execute(text("ALTER TABLE student_subjects ADD COLUMN IF NOT EXISTS description TEXT;"))
        conn.execute(text("ALTER TABLE student_subjects ADD COLUMN IF NOT EXISTS syllabus_status VARCHAR(50) NOT NULL DEFAULT 'pending_syllabus';"))
        conn.execute(text("ALTER TABLE student_subjects ADD COLUMN IF NOT EXISTS created_at TIMESTAMPTZ NOT NULL DEFAULT now();"))
        conn.execute(text("ALTER TABLE student_subjects ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT now();"))
        conn.execute(text("ALTER TABLE student_subjects ALTER COLUMN profile_id DROP NOT NULL;"))

        # Phase 5.1 student_profiles academic systems & onboarding upgrades
        conn.execute(text("ALTER TABLE student_profiles ADD COLUMN IF NOT EXISTS academic_system VARCHAR(50) NOT NULL DEFAULT 'semester';"))
        conn.execute(text("ALTER TABLE student_profiles ADD COLUMN IF NOT EXISTS grading_system VARCHAR(50) NOT NULL DEFAULT 'gpa_4';"))
        conn.execute(text("ALTER TABLE student_profiles ADD COLUMN IF NOT EXISTS target_score DOUBLE PRECISION;"))
        conn.execute(text("ALTER TABLE student_profiles ADD COLUMN IF NOT EXISTS current_score DOUBLE PRECISION;"))
        conn.execute(text("ALTER TABLE student_profiles ADD COLUMN IF NOT EXISTS trimester VARCHAR(50);"))
        conn.execute(text("ALTER TABLE student_profiles ADD COLUMN IF NOT EXISTS onboarding_current_step INTEGER NOT NULL DEFAULT 1;"))
        conn.execute(text("ALTER TABLE student_profiles ADD COLUMN IF NOT EXISTS onboarding_completed_at TIMESTAMPTZ;"))

        # Phase 6 & Phase 10.2 study_plans upgrades and legacy column normalization
        conn.execute(text("ALTER TABLE study_plans ADD COLUMN IF NOT EXISTS subject_code VARCHAR(50);"))
        conn.execute(text("ALTER TABLE study_plans ALTER COLUMN subject_code DROP NOT NULL;"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_study_plans_subject_code ON study_plans (subject_code);"))
        conn.execute(text("ALTER TABLE study_plans ADD COLUMN IF NOT EXISTS plan_scope VARCHAR(50) NOT NULL DEFAULT 'weekly';"))
        conn.execute(text("ALTER TABLE study_plans ADD COLUMN IF NOT EXISTS start_date DATE;"))
        conn.execute(text("ALTER TABLE study_plans ALTER COLUMN start_date DROP NOT NULL;"))
        conn.execute(text("ALTER TABLE study_plans ADD COLUMN IF NOT EXISTS end_date DATE;"))
        conn.execute(text("ALTER TABLE study_plans ALTER COLUMN end_date DROP NOT NULL;"))
        conn.execute(text("ALTER TABLE study_plans ADD COLUMN IF NOT EXISTS target_exam_date DATE;"))
        conn.execute(text("ALTER TABLE study_plans ADD COLUMN IF NOT EXISTS is_active_plan BOOLEAN NOT NULL DEFAULT FALSE;"))
        conn.execute(text("ALTER TABLE study_plans ADD COLUMN IF NOT EXISTS active_version_id INTEGER;"))
        conn.execute(text("ALTER TABLE study_plans ADD COLUMN IF NOT EXISTS total_planned_minutes INTEGER NOT NULL DEFAULT 0;"))
        conn.execute(text("ALTER TABLE study_plans ADD COLUMN IF NOT EXISTS unscheduled_workload_minutes INTEGER NOT NULL DEFAULT 0;"))
        conn.execute(text("ALTER TABLE study_plans ADD COLUMN IF NOT EXISTS workflow_id VARCHAR(64);"))
        conn.execute(text("ALTER TABLE study_plans ADD COLUMN IF NOT EXISTS agent_state_metadata JSON;"))

        # Phase 7 document indexing & chunking upgrades
        conn.execute(text("ALTER TABLE uploaded_documents ADD COLUMN IF NOT EXISTS indexing_status VARCHAR(40) NOT NULL DEFAULT 'pending';"))
        conn.execute(text("ALTER TABLE uploaded_documents ADD COLUMN IF NOT EXISTS indexed_chunks_count INTEGER NOT NULL DEFAULT 0;"))
        conn.execute(text("ALTER TABLE uploaded_documents ADD COLUMN IF NOT EXISTS last_indexed_at TIMESTAMPTZ;"))
        conn.execute(text("ALTER TABLE uploaded_documents ADD COLUMN IF NOT EXISTS retrieval_mode VARCHAR(60) NOT NULL DEFAULT 'postgresql_fts_only';"))
        conn.execute(text("ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS chapter_heading VARCHAR(255);"))
        conn.execute(text("ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS unit_id INTEGER;"))
        conn.execute(text("ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS token_count INTEGER NOT NULL DEFAULT 0;"))
        conn.execute(text("ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS content_hash VARCHAR(64);"))
        conn.execute(text("ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS indexed_at TIMESTAMPTZ;"))

        # Phase 7.2 student_profiles & platform_settings upgrades
        conn.execute(text("ALTER TABLE student_profiles ADD COLUMN IF NOT EXISTS bio TEXT;"))
        conn.execute(text("ALTER TABLE student_profiles ADD COLUMN IF NOT EXISTS degree_program VARCHAR(255);"))
        conn.execute(text("ALTER TABLE student_profiles ADD COLUMN IF NOT EXISTS major VARCHAR(255);"))
        conn.execute(text("ALTER TABLE student_profiles ADD COLUMN IF NOT EXISTS program_duration_years INTEGER NOT NULL DEFAULT 4;"))
        conn.execute(text("ALTER TABLE student_profiles ADD COLUMN IF NOT EXISTS current_term_label VARCHAR(100);"))
        conn.execute(text("ALTER TABLE student_profiles ADD COLUMN IF NOT EXISTS theme_preference VARCHAR(20) NOT NULL DEFAULT 'system';"))
        conn.execute(text("""ALTER TABLE student_profiles ADD COLUMN IF NOT EXISTS ai_learning_preferences JSON NOT NULL DEFAULT '{"default_teaching_mode": "concept_learning", "default_answer_length": "balanced", "default_exam_marks": 5, "default_source_mode": "hybrid", "include_diagrams": false, "include_examples": true, "include_formulas": true, "include_revision_summary": false, "include_citations": true, "use_personal_context": true, "use_uploaded_documents": true}';"""))
        conn.execute(text("""ALTER TABLE student_profiles ADD COLUMN IF NOT EXISTS notification_preferences JSON NOT NULL DEFAULT '{"study_session_reminders": true, "missed_session_alerts": true, "rescheduling_proposals": true, "exam_countdown_alerts": true, "revision_reminders": true, "in_app_notifications": true, "email_notifications": false}';"""))
        conn.execute(text("""ALTER TABLE student_profiles ADD COLUMN IF NOT EXISTS privacy_preferences JSON NOT NULL DEFAULT '{"use_personal_context_in_tutor": true, "use_uploaded_documents_in_ai": true, "save_tutor_history": true, "save_study_analytics": true}';"""))
        conn.execute(text("ALTER TABLE student_profiles ALTER COLUMN gemini_model TYPE VARCHAR(80);"))
        conn.execute(text("ALTER TABLE student_profiles ALTER COLUMN openai_model TYPE VARCHAR(80);"))
        conn.execute(text("""ALTER TABLE platform_settings ADD COLUMN IF NOT EXISTS enabled_ai_providers JSON NOT NULL DEFAULT '["gemini"]';"""))
        conn.execute(text("""ALTER TABLE platform_settings ADD COLUMN IF NOT EXISTS approved_gemini_models JSON NOT NULL DEFAULT '["gemini-3.1-flash-lite-preview", "gemini-flash-lite-latest", "gemini-3-flash-preview"]';"""))
        conn.execute(text("""ALTER TABLE platform_settings ADD COLUMN IF NOT EXISTS approved_openai_models JSON NOT NULL DEFAULT '[]';"""))
        conn.execute(text("ALTER TABLE platform_settings ADD COLUMN IF NOT EXISTS max_upload_file_size_mb INTEGER NOT NULL DEFAULT 20;"))
        conn.execute(text("""ALTER TABLE platform_settings ADD COLUMN IF NOT EXISTS allowed_upload_extensions JSON NOT NULL DEFAULT '["pdf", "docx", "txt"]';"""))
        conn.execute(text("ALTER TABLE notifications ADD COLUMN IF NOT EXISTS priority VARCHAR(20) NOT NULL DEFAULT 'normal';"))
        conn.execute(text("ALTER TABLE notifications ADD COLUMN IF NOT EXISTS action_url VARCHAR(255);"))
        conn.execute(text("""ALTER TABLE notifications ADD COLUMN IF NOT EXISTS metadata_json JSON NOT NULL DEFAULT '{}';"""))

    yield


@pytest.fixture(autouse=True)
def clean_rate_limits() -> None:
    """Ensures test isolation for rate-limited endpoints."""
    reset_rate_limits()
    yield
    reset_rate_limits()


@pytest.fixture(scope="session")
def client() -> TestClient:
    """
    Synchronous FastAPI test client fixture.
    """
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def db():
    """Provides a database session for test setup and assertions."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def custom_settings() -> Settings:
    """
    Returns current application settings.
    """
    return get_settings()
