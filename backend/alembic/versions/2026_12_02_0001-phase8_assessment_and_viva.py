"""Phase 8: Intelligent AI Assessments, Timed Mock Exams, Question Bank, Weak Topic Evidence & AI Viva Simulator

Revision ID: phase8_assessment_viva_001
Revises: phase72_settings_001
Create Date: 2026-12-02 10:35:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = 'phase8_assessment_viva_001'
down_revision: Union[str, None] = 'phase72_settings_001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. question_bank_items
    op.create_table(
        'question_bank_items',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('subject_id', sa.Integer(), nullable=True),
        sa.Column('unit_id', sa.Integer(), nullable=True),
        sa.Column('topic_id', sa.Integer(), nullable=True),
        sa.Column('document_id', sa.Integer(), nullable=True),
        sa.Column('note_id', sa.Integer(), nullable=True),
        sa.Column('question_type', sa.String(length=40), nullable=False),
        sa.Column('difficulty', sa.String(length=30), server_default='medium', nullable=False),
        sa.Column('origin_type', sa.String(length=40), server_default='ai_generated_practice', nullable=False),
        sa.Column('prompt_text', sa.Text(), nullable=False),
        sa.Column('code_snippet', sa.Text(), nullable=True),
        sa.Column('diagram_mermaid', sa.Text(), nullable=True),
        sa.Column('options_json', sa.JSON(), nullable=False),
        sa.Column('correct_answer_json', sa.JSON(), nullable=False),
        sa.Column('answer_explanation', sa.Text(), server_default='', nullable=False),
        sa.Column('rubric_json', sa.JSON(), nullable=False),
        sa.Column('numerical_config_json', sa.JSON(), nullable=False),
        sa.Column('accepted_variants_json', sa.JSON(), nullable=False),
        sa.Column('citations_json', sa.JSON(), nullable=False),
        sa.Column('hints_json', sa.JSON(), nullable=False),
        sa.Column('default_marks', sa.Float(), server_default='1.0', nullable=False),
        sa.Column('content_hash', sa.String(length=64), nullable=False),
        sa.Column('is_bookmarked', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('times_attempted', sa.Integer(), server_default='0', nullable=False),
        sa.Column('times_correct', sa.Integer(), server_default='0', nullable=False),
        sa.Column('version', sa.Integer(), server_default='1', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['document_id'], ['uploaded_documents.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['note_id'], ['academic_notes.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['subject_id'], ['student_subjects.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['topic_id'], ['subject_topics.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['unit_id'], ['subject_units.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_question_bank_items_user_id', 'question_bank_items', ['user_id'])
    op.create_index('ix_question_bank_items_subject_id', 'question_bank_items', ['subject_id'])
    op.create_index('ix_question_bank_items_content_hash', 'question_bank_items', ['content_hash'])
    op.create_index('ix_qbank_user_subject_diff', 'question_bank_items', ['user_id', 'subject_id', 'difficulty'])

    # 2. assessments
    op.create_table(
        'assessments',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('mode', sa.String(length=30), server_default='practice', nullable=False),
        sa.Column('source_mode', sa.String(length=40), server_default='syllabus', nullable=False),
        sa.Column('subject_ids_json', sa.JSON(), nullable=False),
        sa.Column('unit_ids_json', sa.JSON(), nullable=False),
        sa.Column('topic_ids_json', sa.JSON(), nullable=False),
        sa.Column('document_ids_json', sa.JSON(), nullable=False),
        sa.Column('language', sa.String(length=20), server_default='en', nullable=False),
        sa.Column('difficulty', sa.String(length=30), server_default='medium', nullable=False),
        sa.Column('academic_system', sa.String(length=30), server_default='semester', nullable=False),
        sa.Column('total_questions', sa.Integer(), server_default='0', nullable=False),
        sa.Column('total_marks', sa.Float(), server_default='0.0', nullable=False),
        sa.Column('time_limit_minutes', sa.Integer(), nullable=True),
        sa.Column('negative_marking_ratio', sa.Float(), server_default='0.0', nullable=False),
        sa.Column('partial_marking_enabled', sa.Boolean(), server_default=sa.text('true'), nullable=False),
        sa.Column('immediate_feedback', sa.Boolean(), server_default=sa.text('true'), nullable=False),
        sa.Column('show_explanations', sa.Boolean(), server_default=sa.text('true'), nullable=False),
        sa.Column('instructions', sa.Text(), server_default='', nullable=False),
        sa.Column('blueprint_json', sa.JSON(), nullable=False),
        sa.Column('workflow_id', sa.String(length=64), nullable=True),
        sa.Column('generation_status', sa.String(length=30), server_default='ready', nullable=False),
        sa.Column('generation_notes', sa.Text(), nullable=True),
        sa.Column('assessment_version', sa.Integer(), server_default='1', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_assessments_user_id', 'assessments', ['user_id'])
    op.create_index('ix_assessments_mode', 'assessments', ['mode'])

    # 3. assessment_sections
    op.create_table(
        'assessment_sections',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('assessment_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('section_label', sa.String(length=40), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('section_order', sa.Integer(), server_default='1', nullable=False),
        sa.Column('question_type', sa.String(length=40), nullable=False),
        sa.Column('difficulty', sa.String(length=30), server_default='medium', nullable=False),
        sa.Column('question_count', sa.Integer(), server_default='1', nullable=False),
        sa.Column('required_count', sa.Integer(), server_default='1', nullable=False),
        sa.Column('marks_per_question', sa.Float(), server_default='1.0', nullable=False),
        sa.Column('total_section_marks', sa.Float(), server_default='1.0', nullable=False),
        sa.Column('negative_marks_per_wrong', sa.Float(), server_default='0.0', nullable=False),
        sa.ForeignKeyConstraint(['assessment_id'], ['assessments.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_assessment_sections_assessment_id', 'assessment_sections', ['assessment_id'])

    # 4. assessment_questions
    op.create_table(
        'assessment_questions',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('assessment_id', sa.Integer(), nullable=False),
        sa.Column('section_id', sa.Integer(), nullable=True),
        sa.Column('question_bank_item_id', sa.Integer(), nullable=True),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('order_index', sa.Integer(), server_default='0', nullable=False),
        sa.Column('question_type', sa.String(length=40), nullable=False),
        sa.Column('subject_id', sa.Integer(), nullable=True),
        sa.Column('unit_id', sa.Integer(), nullable=True),
        sa.Column('topic_id', sa.Integer(), nullable=True),
        sa.Column('topic_label', sa.String(length=255), nullable=True),
        sa.Column('difficulty', sa.String(length=30), server_default='medium', nullable=False),
        sa.Column('max_marks', sa.Float(), server_default='1.0', nullable=False),
        sa.Column('negative_marks', sa.Float(), server_default='0.0', nullable=False),
        sa.Column('origin_type', sa.String(length=40), server_default='ai_generated_practice', nullable=False),
        sa.Column('prompt_text', sa.Text(), nullable=False),
        sa.Column('code_snippet', sa.Text(), nullable=True),
        sa.Column('diagram_mermaid', sa.Text(), nullable=True),
        sa.Column('options_json', sa.JSON(), nullable=False),
        sa.Column('correct_answer_json', sa.JSON(), nullable=False),
        sa.Column('answer_explanation', sa.Text(), server_default='', nullable=False),
        sa.Column('rubric_json', sa.JSON(), nullable=False),
        sa.Column('numerical_config_json', sa.JSON(), nullable=False),
        sa.Column('accepted_variants_json', sa.JSON(), nullable=False),
        sa.Column('citations_json', sa.JSON(), nullable=False),
        sa.Column('hints_json', sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(['assessment_id'], ['assessments.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['question_bank_item_id'], ['question_bank_items.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['section_id'], ['assessment_sections.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_assessment_questions_assessment_id', 'assessment_questions', ['assessment_id'])

    # 5. assessment_attempts
    op.create_table(
        'assessment_attempts',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('assessment_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('attempt_number', sa.Integer(), server_default='1', nullable=False),
        sa.Column('status', sa.String(length=30), server_default='in_progress', nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('server_expires_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('submitted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('last_saved_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('time_spent_seconds', sa.Integer(), server_default='0', nullable=False),
        sa.Column('adaptive_current_difficulty', sa.String(length=30), server_default='medium', nullable=False),
        sa.Column('total_max_marks', sa.Float(), server_default='0.0', nullable=False),
        sa.Column('obtained_marks', sa.Float(), server_default='0.0', nullable=False),
        sa.Column('objective_marks', sa.Float(), server_default='0.0', nullable=False),
        sa.Column('ai_estimated_subjective_marks', sa.Float(), server_default='0.0', nullable=False),
        sa.Column('correct_count', sa.Integer(), server_default='0', nullable=False),
        sa.Column('incorrect_count', sa.Integer(), server_default='0', nullable=False),
        sa.Column('unanswered_count', sa.Integer(), server_default='0', nullable=False),
        sa.Column('pending_subjective_count', sa.Integer(), server_default='0', nullable=False),
        sa.Column('idempotency_key', sa.String(length=64), nullable=True),
        sa.Column('evaluation_version', sa.Integer(), server_default='1', nullable=False),
        sa.Column('report_summary_json', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['assessment_id'], ['assessments.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_assessment_attempts_user_id', 'assessment_attempts', ['user_id'])
    op.create_index('ix_assessment_attempts_status', 'assessment_attempts', ['status'])

    # 6. attempt_answers
    op.create_table(
        'attempt_answers',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('attempt_id', sa.Integer(), nullable=False),
        sa.Column('question_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('answer_payload_json', sa.JSON(), nullable=False),
        sa.Column('is_marked_for_review', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('is_skipped', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('hint_used', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('scoring_status', sa.String(length=30), server_default='unanswered', nullable=False),
        sa.Column('is_correct', sa.Boolean(), nullable=True),
        sa.Column('awarded_marks', sa.Float(), server_default='0.0', nullable=False),
        sa.Column('max_marks', sa.Float(), server_default='1.0', nullable=False),
        sa.Column('evaluation_feedback_json', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['attempt_id'], ['assessment_attempts.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['question_id'], ['assessment_questions.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('attempt_id', 'question_id', name='uq_attempt_question_answer'),
    )
    op.create_index('ix_attempt_answers_attempt_id', 'attempt_answers', ['attempt_id'])

    # 7. topic_assessment_evidence
    op.create_table(
        'topic_assessment_evidence',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('subject_id', sa.Integer(), nullable=True),
        sa.Column('unit_id', sa.Integer(), nullable=True),
        sa.Column('topic_id', sa.Integer(), nullable=True),
        sa.Column('topic_label', sa.String(length=255), nullable=False),
        sa.Column('total_questions_attempted', sa.Integer(), server_default='0', nullable=False),
        sa.Column('correct_count', sa.Integer(), server_default='0', nullable=False),
        sa.Column('incorrect_count', sa.Integer(), server_default='0', nullable=False),
        sa.Column('total_marks_possible', sa.Float(), server_default='0.0', nullable=False),
        sa.Column('total_marks_earned', sa.Float(), server_default='0.0', nullable=False),
        sa.Column('accuracy_percent', sa.Float(), server_default='0.0', nullable=False),
        sa.Column('evidence_status', sa.String(length=40), server_default='not_enough_evidence', nullable=False),
        sa.Column('last_difficulty', sa.String(length=30), server_default='medium', nullable=False),
        sa.Column('weak_concepts_json', sa.JSON(), nullable=False),
        sa.Column('last_assessed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['subject_id'], ['student_subjects.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['topic_id'], ['subject_topics.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_topic_assessment_evidence_user_id', 'topic_assessment_evidence', ['user_id'])

    # 8. viva_sessions (created before assessment_revision_recommendations because of FK)
    op.create_table(
        'viva_sessions',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('viva_mode', sa.String(length=30), server_default='subject', nullable=False),
        sa.Column('subject_id', sa.Integer(), nullable=True),
        sa.Column('unit_id', sa.Integer(), nullable=True),
        sa.Column('topic_id', sa.Integer(), nullable=True),
        sa.Column('document_id', sa.Integer(), nullable=True),
        sa.Column('examiner_style', sa.String(length=40), server_default='standard_university', nullable=False),
        sa.Column('difficulty', sa.String(length=30), server_default='medium', nullable=False),
        sa.Column('language', sa.String(length=20), server_default='en', nullable=False),
        sa.Column('target_question_count', sa.Integer(), server_default='5', nullable=False),
        sa.Column('duration_minutes', sa.Integer(), server_default='15', nullable=False),
        sa.Column('status', sa.String(length=30), server_default='in_progress', nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('server_expires_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('paused_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('elapsed_paused_seconds', sa.Integer(), server_default='0', nullable=False),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('voice_mode_enabled', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('voice_provider_info', sa.String(length=120), server_default='text_only', nullable=False),
        sa.Column('overall_ai_estimated_score', sa.Float(), server_default='0.0', nullable=False),
        sa.Column('max_score', sa.Float(), server_default='0.0', nullable=False),
        sa.Column('workflow_id', sa.String(length=64), nullable=True),
        sa.Column('final_report_json', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['document_id'], ['uploaded_documents.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['subject_id'], ['student_subjects.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['topic_id'], ['subject_topics.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['unit_id'], ['subject_units.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_viva_sessions_user_id', 'viva_sessions', ['user_id'])
    op.create_index('ix_viva_sessions_status', 'viva_sessions', ['status'])

    # 9. viva_turns
    op.create_table(
        'viva_turns',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('viva_session_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('turn_number', sa.Integer(), nullable=False),
        sa.Column('question_text', sa.Text(), nullable=False),
        sa.Column('question_focus', sa.String(length=40), server_default='conceptual', nullable=False),
        sa.Column('target_concepts_json', sa.JSON(), nullable=False),
        sa.Column('student_answer_text', sa.Text(), nullable=True),
        sa.Column('input_mode', sa.String(length=30), server_default='text', nullable=False),
        sa.Column('was_transcript_edited', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('is_skipped', sa.Boolean(), server_default=sa.text('false'), nullable=False),
        sa.Column('evaluation_status', sa.String(length=30), server_default='pending', nullable=False),
        sa.Column('ai_estimated_marks', sa.Float(), server_default='0.0', nullable=False),
        sa.Column('max_marks', sa.Float(), server_default='5.0', nullable=False),
        sa.Column('evaluation_json', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['viva_session_id'], ['viva_sessions.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_viva_turns_viva_session_id', 'viva_turns', ['viva_session_id'])

    # 10. assessment_revision_recommendations
    op.create_table(
        'assessment_revision_recommendations',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('attempt_id', sa.Integer(), nullable=True),
        sa.Column('viva_session_id', sa.Integer(), nullable=True),
        sa.Column('subject_id', sa.Integer(), nullable=True),
        sa.Column('topic_id', sa.Integer(), nullable=True),
        sa.Column('topic_label', sa.String(length=255), nullable=False),
        sa.Column('reason', sa.Text(), nullable=False),
        sa.Column('priority', sa.String(length=20), server_default='high', nullable=False),
        sa.Column('recommended_duration_minutes', sa.Integer(), server_default='45', nullable=False),
        sa.Column('suggested_date', sa.Date(), nullable=True),
        sa.Column('suggested_start_time', sa.String(length=10), nullable=True),
        sa.Column('suggested_end_time', sa.String(length=10), nullable=True),
        sa.Column('status', sa.String(length=20), server_default='pending', nullable=False),
        sa.Column('revision_schedule_id', sa.Integer(), nullable=True),
        sa.Column('study_session_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['attempt_id'], ['assessment_attempts.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['subject_id'], ['student_subjects.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['topic_id'], ['subject_topics.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['viva_session_id'], ['viva_sessions.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_assessment_rev_rec_user_status', 'assessment_revision_recommendations', ['user_id', 'status'])


def downgrade() -> None:
    op.drop_table('assessment_revision_recommendations')
    op.drop_table('viva_turns')
    op.drop_table('viva_sessions')
    op.drop_table('topic_assessment_evidence')
    op.drop_table('attempt_answers')
    op.drop_table('assessment_attempts')
    op.drop_table('assessment_questions')
    op.drop_table('assessment_sections')
    op.drop_table('assessments')
    op.drop_table('question_bank_items')
