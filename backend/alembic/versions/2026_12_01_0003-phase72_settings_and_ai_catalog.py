"""Phase 7.2: Student Profile, Settings, AI Approved Model Catalog & Preferences

Revision ID: phase72_settings_001
Revises: phase7_tutor_rag_001
Create Date: 2026-12-01 22:00:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = 'phase72_settings_001'
down_revision: Union[str, None] = 'phase7_tutor_rag_001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Safely extend student_profiles with Phase 7.2 fields without altering existing rows' primary academic data
    op.execute(sa.text("ALTER TABLE student_profiles ADD COLUMN IF NOT EXISTS bio TEXT;"))
    op.execute(sa.text("ALTER TABLE student_profiles ADD COLUMN IF NOT EXISTS degree_program VARCHAR(255);"))
    op.execute(sa.text("ALTER TABLE student_profiles ADD COLUMN IF NOT EXISTS major VARCHAR(255);"))
    op.execute(sa.text("ALTER TABLE student_profiles ADD COLUMN IF NOT EXISTS program_duration_years INTEGER NOT NULL DEFAULT 4;"))
    op.execute(sa.text("ALTER TABLE student_profiles ADD COLUMN IF NOT EXISTS current_term_label VARCHAR(100);"))
    op.execute(sa.text("ALTER TABLE student_profiles ADD COLUMN IF NOT EXISTS theme_preference VARCHAR(20) NOT NULL DEFAULT 'system';"))
    op.execute(sa.text(
        """ALTER TABLE student_profiles ADD COLUMN IF NOT EXISTS ai_learning_preferences JSON NOT NULL DEFAULT '{"default_teaching_mode": "concept_learning", "default_answer_length": "balanced", "default_exam_marks": 5, "default_source_mode": "hybrid", "include_diagrams": false, "include_examples": true, "include_formulas": true, "include_revision_summary": false, "include_citations": true, "use_personal_context": true, "use_uploaded_documents": true}';"""
    ))
    op.execute(sa.text(
        """ALTER TABLE student_profiles ADD COLUMN IF NOT EXISTS notification_preferences JSON NOT NULL DEFAULT '{"study_session_reminders": true, "missed_session_alerts": true, "rescheduling_proposals": true, "exam_countdown_alerts": true, "revision_reminders": true, "in_app_notifications": true, "email_notifications": false}';"""
    ))
    op.execute(sa.text(
        """ALTER TABLE student_profiles ADD COLUMN IF NOT EXISTS privacy_preferences JSON NOT NULL DEFAULT '{"use_personal_context_in_tutor": true, "use_uploaded_documents_in_ai": true, "save_tutor_history": true, "save_study_analytics": true}';"""
    ))

    # Widen model columns if needed and migrate deprecated Gemini defaults safely
    op.execute(sa.text("ALTER TABLE student_profiles ALTER COLUMN gemini_model TYPE VARCHAR(80);"))
    op.execute(sa.text("ALTER TABLE student_profiles ALTER COLUMN openai_model TYPE VARCHAR(80);"))
    op.execute(sa.text("ALTER TABLE student_profiles ALTER COLUMN gemini_model SET DEFAULT 'gemini-3.1-flash-lite-preview';"))
    op.execute(sa.text(
        "UPDATE student_profiles SET gemini_model = 'gemini-3.1-flash-lite-preview' "
        "WHERE gemini_model IN ('gemini-1.5-pro', 'gemini-1.5-flash', 'gemini-2.0-flash', 'gemini-2.5-flash', 'gemini-2.5-flash-lite');"
    ))

    # 2. Safely extend platform_settings with administrator AI catalog controls
    op.execute(sa.text(
        """ALTER TABLE platform_settings ADD COLUMN IF NOT EXISTS enabled_ai_providers JSON NOT NULL DEFAULT '["gemini"]';"""
    ))
    op.execute(sa.text(
        """ALTER TABLE platform_settings ADD COLUMN IF NOT EXISTS approved_gemini_models JSON NOT NULL DEFAULT '["gemini-3.1-flash-lite-preview", "gemini-flash-lite-latest", "gemini-3-flash-preview"]';"""
    ))
    op.execute(sa.text(
        """ALTER TABLE platform_settings ADD COLUMN IF NOT EXISTS approved_openai_models JSON NOT NULL DEFAULT '[]';"""
    ))
    op.execute(sa.text("ALTER TABLE platform_settings ALTER COLUMN ai_default_model SET DEFAULT 'gemini-3.1-flash-lite-preview';"))
    op.execute(sa.text(
        "UPDATE platform_settings SET ai_default_model = 'gemini-3.1-flash-lite-preview' "
        "WHERE ai_default_model IN ('gemini-1.5-pro', 'gemini-1.5-flash', 'gemini-2.0-flash', 'gemini-2.5-flash', 'gemini-2.5-flash-lite');"
    ))


def downgrade() -> None:
    op.execute(sa.text("ALTER TABLE platform_settings DROP COLUMN IF EXISTS approved_openai_models;"))
    op.execute(sa.text("ALTER TABLE platform_settings DROP COLUMN IF EXISTS approved_gemini_models;"))
    op.execute(sa.text("ALTER TABLE platform_settings DROP COLUMN IF EXISTS enabled_ai_providers;"))

    op.execute(sa.text("ALTER TABLE student_profiles DROP COLUMN IF EXISTS privacy_preferences;"))
    op.execute(sa.text("ALTER TABLE student_profiles DROP COLUMN IF EXISTS notification_preferences;"))
    op.execute(sa.text("ALTER TABLE student_profiles DROP COLUMN IF EXISTS ai_learning_preferences;"))
    op.execute(sa.text("ALTER TABLE student_profiles DROP COLUMN IF EXISTS theme_preference;"))
    op.execute(sa.text("ALTER TABLE student_profiles DROP COLUMN IF EXISTS current_term_label;"))
    op.execute(sa.text("ALTER TABLE student_profiles DROP COLUMN IF EXISTS program_duration_years;"))
    op.execute(sa.text("ALTER TABLE student_profiles DROP COLUMN IF EXISTS major;"))
    op.execute(sa.text("ALTER TABLE student_profiles DROP COLUMN IF EXISTS degree_program;"))
    op.execute(sa.text("ALTER TABLE student_profiles DROP COLUMN IF EXISTS bio;"))
