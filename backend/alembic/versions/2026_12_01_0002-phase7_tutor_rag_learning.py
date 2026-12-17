"""Phase 7: Advanced AI Tutor, Hybrid RAG, Notes, Diagrams, Flashcards & PDF Exports

Revision ID: phase7_tutor_rag_001
Revises: phase6_scheduling_001
Create Date: 2026-12-01 20:30:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = 'phase7_tutor_rag_001'
down_revision: Union[str, None] = 'phase6_scheduling_001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Safely extend uploaded_documents & document_chunks
    op.execute(sa.text("ALTER TABLE uploaded_documents ADD COLUMN IF NOT EXISTS indexing_status VARCHAR(40) NOT NULL DEFAULT 'pending';"))
    op.execute(sa.text("ALTER TABLE uploaded_documents ADD COLUMN IF NOT EXISTS indexed_chunks_count INTEGER NOT NULL DEFAULT 0;"))
    op.execute(sa.text("ALTER TABLE uploaded_documents ADD COLUMN IF NOT EXISTS last_indexed_at TIMESTAMPTZ;"))
    op.execute(sa.text("ALTER TABLE uploaded_documents ADD COLUMN IF NOT EXISTS retrieval_mode VARCHAR(60) NOT NULL DEFAULT 'postgresql_fts_only';"))

    op.execute(sa.text("ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS chapter_heading VARCHAR(255);"))
    op.execute(sa.text("ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS unit_id INTEGER;"))
    op.execute(sa.text("ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS token_count INTEGER NOT NULL DEFAULT 0;"))
    op.execute(sa.text("ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS content_hash VARCHAR(64);"))
    op.execute(sa.text("ALTER TABLE document_chunks ADD COLUMN IF NOT EXISTS indexed_at TIMESTAMPTZ;"))

    # 1. document_embeddings
    op.create_table(
        'document_embeddings',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('chunk_id', sa.Integer(), nullable=False),
        sa.Column('document_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('embedding_model', sa.String(length=100), nullable=False),
        sa.Column('dimensions', sa.Integer(), nullable=False),
        sa.Column('embedding_vector', sa.JSON(), nullable=False),
        sa.Column('content_hash', sa.String(length=64), nullable=False),
        sa.Column('indexed_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['chunk_id'], ['document_chunks.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['document_id'], ['uploaded_documents.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('chunk_id'),
    )
    op.create_index('ix_doc_embeddings_doc_user', 'document_embeddings', ['document_id', 'user_id'], unique=False)

    # 2. tutor_conversations
    op.create_table(
        'tutor_conversations',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('subject_id', sa.Integer(), nullable=True),
        sa.Column('unit_id', sa.Integer(), nullable=True),
        sa.Column('study_session_id', sa.Integer(), nullable=True),
        sa.Column('selected_document_id', sa.Integer(), nullable=True),
        sa.Column('title', sa.String(length=255), nullable=False, server_default='New Academic Conversation'),
        sa.Column('teaching_mode', sa.String(length=40), nullable=False, server_default='concept_learning'),
        sa.Column('preferred_language', sa.String(length=20), nullable=False, server_default='en'),
        sa.Column('source_mode', sa.String(length=40), nullable=False, server_default='hybrid'),
        sa.Column('use_personal_context', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('is_pinned', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('is_archived', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('running_summary', sa.Text(), nullable=True),
        sa.Column('summary_message_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('last_message_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['subject_id'], ['student_subjects.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['unit_id'], ['subject_units.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['study_session_id'], ['study_sessions.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['selected_document_id'], ['uploaded_documents.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_tutor_conv_user_id', 'tutor_conversations', ['user_id'], unique=False)

    # 3. tutor_messages
    op.create_table(
        'tutor_messages',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('conversation_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('role', sa.String(length=20), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('status', sa.String(length=30), nullable=False, server_default='completed'),
        sa.Column('teaching_mode', sa.String(length=40), nullable=True),
        sa.Column('language', sa.String(length=20), nullable=True),
        sa.Column('source_mode', sa.String(length=40), nullable=True),
        sa.Column('retrieval_method', sa.String(length=60), nullable=True),
        sa.Column('model_name', sa.String(length=100), nullable=True),
        sa.Column('prompt_tokens', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('completion_tokens', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('total_tokens', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('duration_ms', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('request_uuid', sa.String(length=64), nullable=True),
        sa.Column('workflow_id', sa.String(length=64), nullable=True),
        sa.Column('metadata_json', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['conversation_id'], ['tutor_conversations.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_tutor_messages_conv', 'tutor_messages', ['conversation_id'], unique=False)
    op.create_index('ix_tutor_messages_req_uuid', 'tutor_messages', ['request_uuid'], unique=False)

    # 4. message_citations
    op.create_table(
        'message_citations',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('message_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('document_id', sa.Integer(), nullable=True),
        sa.Column('chunk_id', sa.Integer(), nullable=True),
        sa.Column('document_title', sa.String(length=255), nullable=False),
        sa.Column('page_number', sa.Integer(), nullable=True),
        sa.Column('section_heading', sa.String(length=255), nullable=True),
        sa.Column('excerpt', sa.Text(), nullable=False),
        sa.Column('relevance_score', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('verified', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['message_id'], ['tutor_messages.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['document_id'], ['uploaded_documents.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['chunk_id'], ['document_chunks.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )

    # 5. academic_notes
    op.create_table(
        'academic_notes',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('subject_id', sa.Integer(), nullable=True),
        sa.Column('unit_id', sa.Integer(), nullable=True),
        sa.Column('topic_id', sa.Integer(), nullable=True),
        sa.Column('document_id', sa.Integer(), nullable=True),
        sa.Column('conversation_id', sa.Integer(), nullable=True),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('note_type', sa.String(length=40), nullable=False, server_default='unit'),
        sa.Column('content_markdown', sa.Text(), nullable=False),
        sa.Column('language', sa.String(length=20), nullable=False, server_default='en'),
        sa.Column('difficulty', sa.String(length=30), nullable=False, server_default='medium'),
        sa.Column('tags', sa.JSON(), nullable=False),
        sa.Column('topic_coverage', sa.JSON(), nullable=False),
        sa.Column('source_references', sa.JSON(), nullable=False),
        sa.Column('origin', sa.String(length=30), nullable=False, server_default='ai_generated'),
        sa.Column('is_pinned', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['subject_id'], ['student_subjects.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['unit_id'], ['subject_units.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['topic_id'], ['subject_topics.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['document_id'], ['uploaded_documents.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['conversation_id'], ['tutor_conversations.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_academic_notes_user_id', 'academic_notes', ['user_id'], unique=False)

    # 6. academic_diagrams
    op.create_table(
        'academic_diagrams',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('subject_id', sa.Integer(), nullable=True),
        sa.Column('unit_id', sa.Integer(), nullable=True),
        sa.Column('conversation_id', sa.Integer(), nullable=True),
        sa.Column('note_id', sa.Integer(), nullable=True),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('diagram_type', sa.String(length=40), nullable=False, server_default='flowchart'),
        sa.Column('mermaid_syntax', sa.Text(), nullable=False),
        sa.Column('is_syntax_valid', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('validation_error', sa.Text(), nullable=True),
        sa.Column('explanation', sa.Text(), nullable=False, server_default=''),
        sa.Column('text_alternative', sa.Text(), nullable=False, server_default=''),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['subject_id'], ['student_subjects.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['unit_id'], ['subject_units.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['conversation_id'], ['tutor_conversations.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['note_id'], ['academic_notes.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )

    # 7. flashcard_decks
    op.create_table(
        'flashcard_decks',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('subject_id', sa.Integer(), nullable=True),
        sa.Column('unit_id', sa.Integer(), nullable=True),
        sa.Column('note_id', sa.Integer(), nullable=True),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('source_type', sa.String(length=40), nullable=False, server_default='manual'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['subject_id'], ['student_subjects.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['unit_id'], ['subject_units.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['note_id'], ['academic_notes.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_flashcard_decks_user_id', 'flashcard_decks', ['user_id'], unique=False)

    # 8. flashcards
    op.create_table(
        'flashcards',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('deck_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('subject_id', sa.Integer(), nullable=True),
        sa.Column('topic_id', sa.Integer(), nullable=True),
        sa.Column('card_type', sa.String(length=30), nullable=False, server_default='qa'),
        sa.Column('front_text', sa.Text(), nullable=False),
        sa.Column('back_text', sa.Text(), nullable=False),
        sa.Column('difficulty', sa.String(length=20), nullable=False, server_default='medium'),
        sa.Column('source_reference', sa.String(length=255), nullable=True),
        sa.Column('content_hash', sa.String(length=64), nullable=False),
        sa.Column('next_review_date', sa.Date(), nullable=True),
        sa.Column('interval_days', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('ease_factor', sa.Float(), nullable=False, server_default='2.5'),
        sa.Column('repetitions', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['deck_id'], ['flashcard_decks.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['subject_id'], ['student_subjects.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['topic_id'], ['subject_topics.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_flashcards_user_due', 'flashcards', ['user_id', 'next_review_date'], unique=False)

    # 9. flashcard_reviews
    op.create_table(
        'flashcard_reviews',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('flashcard_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('rating', sa.String(length=20), nullable=False),
        sa.Column('previous_interval_days', sa.Integer(), nullable=False),
        sa.Column('new_interval_days', sa.Integer(), nullable=False),
        sa.Column('next_review_date', sa.Date(), nullable=False),
        sa.Column('reviewed_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['flashcard_id'], ['flashcards.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )

    # 10. practice_question_sets
    op.create_table(
        'practice_question_sets',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('subject_id', sa.Integer(), nullable=True),
        sa.Column('unit_id', sa.Integer(), nullable=True),
        sa.Column('document_id', sa.Integer(), nullable=True),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('difficulty', sa.String(length=20), nullable=False, server_default='medium'),
        sa.Column('question_types', sa.JSON(), nullable=False),
        sa.Column('questions', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['subject_id'], ['student_subjects.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['unit_id'], ['subject_units.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['document_id'], ['uploaded_documents.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )

    # 11. academic_export_records
    op.create_table(
        'academic_export_records',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('source_type', sa.String(length=40), nullable=False),
        sa.Column('source_id', sa.Integer(), nullable=False),
        sa.Column('export_format', sa.String(length=10), nullable=False, server_default='pdf'),
        sa.Column('filename', sa.String(length=255), nullable=False),
        sa.Column('stored_path', sa.String(length=500), nullable=False),
        sa.Column('file_size_bytes', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('language', sa.String(length=20), nullable=False, server_default='en'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )


def downgrade() -> None:
    op.drop_table('academic_export_records')
    op.drop_table('practice_question_sets')
    op.drop_table('flashcard_reviews')
    op.drop_table('flashcards')
    op.drop_table('flashcard_decks')
    op.drop_table('academic_diagrams')
    op.drop_table('academic_notes')
    op.drop_table('message_citations')
    op.drop_table('tutor_messages')
    op.drop_table('tutor_conversations')
    op.drop_table('document_embeddings')
