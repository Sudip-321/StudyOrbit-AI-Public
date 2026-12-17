"""Phase 4: Intelligent AI Syllabus Upload, Document Processing and Academic Knowledge Management

Revision ID: phase4_syllabus_documents_001
Revises: phase35_email_verification_001
Create Date: 2026-11-25 13:10:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'phase4_syllabus_documents_001'
down_revision: Union[str, None] = 'phase35_email_verification_001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # -------------------------------------------------------------
    # 1. Upgrade student_subjects
    # -------------------------------------------------------------
    op.add_column('student_subjects', sa.Column('user_id', sa.Integer(), nullable=True))
    op.create_foreign_key(
        'fk_student_subjects_user_id',
        'student_subjects',
        'users',
        ['user_id'],
        ['id'],
        ondelete='CASCADE'
    )
    op.create_index(op.f('ix_student_subjects_user_id'), 'student_subjects', ['user_id'], unique=False)

    # Backfill user_id from student_profiles for any existing subjects
    op.execute(
        "UPDATE student_subjects SET user_id = student_profiles.user_id "
        "FROM student_profiles WHERE student_subjects.profile_id = student_profiles.id "
        "AND student_subjects.user_id IS NULL"
    )

    op.alter_column('student_subjects', 'user_id', nullable=False)
    op.alter_column('student_subjects', 'profile_id', nullable=True)

    op.add_column('student_subjects', sa.Column('priority', sa.String(length=20), server_default='medium', nullable=False))
    op.add_column('student_subjects', sa.Column('difficulty', sa.String(length=20), server_default='medium', nullable=False))
    op.add_column('student_subjects', sa.Column('color', sa.String(length=30), server_default='#6366F1', nullable=True))
    op.add_column('student_subjects', sa.Column('description', sa.Text(), nullable=True))
    op.add_column('student_subjects', sa.Column('syllabus_status', sa.String(length=50), server_default='pending_syllabus', nullable=False))
    op.add_column('student_subjects', sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False))
    op.add_column('student_subjects', sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False))
    op.create_index(op.f('ix_student_subjects_code'), 'student_subjects', ['code'], unique=False)

    # -------------------------------------------------------------
    # 2. Create subject_units
    # -------------------------------------------------------------
    op.create_table(
        'subject_units',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('subject_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('unit_number', sa.Integer(), server_default='1', nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('estimated_hours', sa.Float(), server_default='10.0', nullable=False),
        sa.Column('order_index', sa.Integer(), server_default='0', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['subject_id'], ['student_subjects.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_subject_units_id'), 'subject_units', ['id'], unique=False)
    op.create_index(op.f('ix_subject_units_subject_id'), 'subject_units', ['subject_id'], unique=False)
    op.create_index(op.f('ix_subject_units_user_id'), 'subject_units', ['user_id'], unique=False)

    # -------------------------------------------------------------
    # 3. Create subject_topics
    # -------------------------------------------------------------
    op.create_table(
        'subject_topics',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('unit_id', sa.Integer(), nullable=False),
        sa.Column('subject_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('is_completed', sa.Boolean(), server_default='false', nullable=False),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('estimated_minutes', sa.Integer(), server_default='60', nullable=False),
        sa.Column('difficulty', sa.String(length=20), server_default='medium', nullable=False),
        sa.Column('order_index', sa.Integer(), server_default='0', nullable=False),
        sa.Column('learning_objectives', sa.JSON(), server_default='[]', nullable=False),
        sa.Column('marks_weightage', sa.Float(), server_default='0.0', nullable=False),
        sa.Column('source_page_ref', sa.String(length=100), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['subject_id'], ['student_subjects.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['unit_id'], ['subject_units.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_subject_topics_id'), 'subject_topics', ['id'], unique=False)
    op.create_index(op.f('ix_subject_topics_unit_id'), 'subject_topics', ['unit_id'], unique=False)
    op.create_index(op.f('ix_subject_topics_subject_id'), 'subject_topics', ['subject_id'], unique=False)
    op.create_index(op.f('ix_subject_topics_user_id'), 'subject_topics', ['user_id'], unique=False)
    op.create_index(op.f('ix_subject_topics_is_completed'), 'subject_topics', ['is_completed'], unique=False)

    # -------------------------------------------------------------
    # 4. Create topic_prerequisites
    # -------------------------------------------------------------
    op.create_table(
        'topic_prerequisites',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('topic_id', sa.Integer(), nullable=False),
        sa.Column('prerequisite_topic_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['prerequisite_topic_id'], ['subject_topics.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['topic_id'], ['subject_topics.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_topic_prerequisites_id'), 'topic_prerequisites', ['id'], unique=False)
    op.create_index(op.f('ix_topic_prerequisites_topic_id'), 'topic_prerequisites', ['topic_id'], unique=False)
    op.create_index(op.f('ix_topic_prerequisites_prerequisite_topic_id'), 'topic_prerequisites', ['prerequisite_topic_id'], unique=False)
    op.create_index(op.f('ix_topic_prerequisites_user_id'), 'topic_prerequisites', ['user_id'], unique=False)

    # -------------------------------------------------------------
    # 5. Create uploaded_documents
    # -------------------------------------------------------------
    op.create_table(
        'uploaded_documents',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('subject_id', sa.Integer(), nullable=True),
        sa.Column('filename', sa.String(length=255), nullable=False),
        sa.Column('stored_filename', sa.String(length=255), nullable=False),
        sa.Column('file_path', sa.String(length=500), nullable=False),
        sa.Column('file_size_bytes', sa.Integer(), nullable=False),
        sa.Column('file_type', sa.String(length=20), nullable=False),
        sa.Column('mime_type', sa.String(length=100), nullable=False),
        sa.Column('file_hash', sa.String(length=64), nullable=False),
        sa.Column('extracted_text', sa.Text(), nullable=True),
        sa.Column('extracted_char_count', sa.Integer(), server_default='0', nullable=False),
        sa.Column('page_count', sa.Integer(), server_default='0', nullable=False),
        sa.Column('status', sa.String(length=50), server_default='uploaded', nullable=False),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('is_scanned', sa.Boolean(), server_default='false', nullable=False),
        sa.Column('extraction_metadata', sa.JSON(), server_default='{}', nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['subject_id'], ['student_subjects.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_uploaded_documents_id'), 'uploaded_documents', ['id'], unique=False)
    op.create_index(op.f('ix_uploaded_documents_user_id'), 'uploaded_documents', ['user_id'], unique=False)
    op.create_index(op.f('ix_uploaded_documents_subject_id'), 'uploaded_documents', ['subject_id'], unique=False)
    op.create_index(op.f('ix_uploaded_documents_stored_filename'), 'uploaded_documents', ['stored_filename'], unique=True)
    op.create_index(op.f('ix_uploaded_documents_file_hash'), 'uploaded_documents', ['file_hash'], unique=False)
    op.create_index(op.f('ix_uploaded_documents_status'), 'uploaded_documents', ['status'], unique=False)

    # -------------------------------------------------------------
    # 6. Create document_chunks
    # -------------------------------------------------------------
    op.create_table(
        'document_chunks',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('document_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('subject_id', sa.Integer(), nullable=True),
        sa.Column('chunk_index', sa.Integer(), nullable=False),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('page_number', sa.Integer(), nullable=True),
        sa.Column('section_title', sa.String(length=255), nullable=True),
        sa.Column('char_count', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['document_id'], ['uploaded_documents.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['subject_id'], ['student_subjects.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_document_chunks_id'), 'document_chunks', ['id'], unique=False)
    op.create_index(op.f('ix_document_chunks_document_id'), 'document_chunks', ['document_id'], unique=False)
    op.create_index(op.f('ix_document_chunks_user_id'), 'document_chunks', ['user_id'], unique=False)
    op.create_index(op.f('ix_document_chunks_subject_id'), 'document_chunks', ['subject_id'], unique=False)

    # PostgreSQL Full-Text Search GIN index
    op.execute("CREATE INDEX ix_document_chunks_content_fts ON document_chunks USING gin(to_tsvector('english', content));")

    # -------------------------------------------------------------
    # 7. Create syllabus_extraction_jobs
    # -------------------------------------------------------------
    op.create_table(
        'syllabus_extraction_jobs',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('document_id', sa.Integer(), nullable=False),
        sa.Column('subject_id', sa.Integer(), nullable=True),
        sa.Column('status', sa.String(length=50), server_default='pending', nullable=False),
        sa.Column('ai_provider', sa.String(length=50), server_default='gemini', nullable=False),
        sa.Column('ai_model', sa.String(length=50), server_default='gemini-1.5-flash', nullable=False),
        sa.Column('raw_response', sa.Text(), nullable=True),
        sa.Column('structured_data', sa.JSON(), nullable=True),
        sa.Column('reviewed_by_user', sa.Boolean(), server_default='false', nullable=False),
        sa.Column('applied_to_subject', sa.Boolean(), server_default='false', nullable=False),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['document_id'], ['uploaded_documents.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['subject_id'], ['student_subjects.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_syllabus_extraction_jobs_id'), 'syllabus_extraction_jobs', ['id'], unique=False)
    op.create_index(op.f('ix_syllabus_extraction_jobs_user_id'), 'syllabus_extraction_jobs', ['user_id'], unique=False)
    op.create_index(op.f('ix_syllabus_extraction_jobs_document_id'), 'syllabus_extraction_jobs', ['document_id'], unique=False)
    op.create_index(op.f('ix_syllabus_extraction_jobs_subject_id'), 'syllabus_extraction_jobs', ['subject_id'], unique=False)
    op.create_index(op.f('ix_syllabus_extraction_jobs_status'), 'syllabus_extraction_jobs', ['status'], unique=False)


def downgrade() -> None:
    op.drop_table('syllabus_extraction_jobs')
    op.execute("DROP INDEX IF EXISTS ix_document_chunks_content_fts;")
    op.drop_table('document_chunks')
    op.drop_table('uploaded_documents')
    op.drop_table('topic_prerequisites')
    op.drop_table('subject_topics')
    op.drop_table('subject_units')

    op.drop_index(op.f('ix_student_subjects_code'), table_name='student_subjects')
    op.drop_column('student_subjects', 'updated_at')
    op.drop_column('student_subjects', 'created_at')
    op.drop_column('student_subjects', 'syllabus_status')
    op.drop_column('student_subjects', 'description')
    op.drop_column('student_subjects', 'color')
    op.drop_column('student_subjects', 'difficulty')
    op.drop_column('student_subjects', 'priority')
    op.alter_column('student_subjects', 'profile_id', nullable=False)
    op.drop_index(op.f('ix_student_subjects_user_id'), table_name='student_subjects')
    op.drop_constraint('fk_student_subjects_user_id', 'student_subjects', type_='foreignkey')
    op.drop_column('student_subjects', 'user_id')
