"""Phase 6: Intelligent Study Planner, Automatic Timetable Generation & Self-Healing Scheduling

Revision ID: phase6_scheduling_001
Revises: phase51_academic_systems_001
Create Date: 2026-12-01 19:45:00.000000

Safely extends study_plans and creates normalized scheduling, availability,
examination, timetable version, study session, revision, self-healing,
validation, focus timer, and notification tables.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'phase6_scheduling_001'
down_revision: Union[str, None] = 'phase51_academic_systems_001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Safely extend existing study_plans table without altering/dropping existing columns
    op.execute(sa.text("ALTER TABLE study_plans ADD COLUMN IF NOT EXISTS plan_scope VARCHAR(50) NOT NULL DEFAULT 'weekly';"))
    op.execute(sa.text("ALTER TABLE study_plans ADD COLUMN IF NOT EXISTS start_date DATE;"))
    op.execute(sa.text("ALTER TABLE study_plans ADD COLUMN IF NOT EXISTS end_date DATE;"))
    op.execute(sa.text("ALTER TABLE study_plans ADD COLUMN IF NOT EXISTS target_exam_date DATE;"))
    op.execute(sa.text("ALTER TABLE study_plans ADD COLUMN IF NOT EXISTS is_active_plan BOOLEAN NOT NULL DEFAULT FALSE;"))
    op.execute(sa.text("ALTER TABLE study_plans ADD COLUMN IF NOT EXISTS active_version_id INTEGER;"))
    op.execute(sa.text("ALTER TABLE study_plans ADD COLUMN IF NOT EXISTS total_planned_minutes INTEGER NOT NULL DEFAULT 0;"))
    op.execute(sa.text("ALTER TABLE study_plans ADD COLUMN IF NOT EXISTS unscheduled_workload_minutes INTEGER NOT NULL DEFAULT 0;"))
    op.execute(sa.text("ALTER TABLE study_plans ADD COLUMN IF NOT EXISTS workflow_id VARCHAR(64);"))
    op.execute(sa.text("ALTER TABLE study_plans ADD COLUMN IF NOT EXISTS agent_state_metadata JSON;"))

    # 2. student_availability_settings
    op.create_table(
        'student_availability_settings',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('timezone', sa.String(length=100), nullable=False, server_default='Asia/Kolkata'),
        sa.Column('daily_hours_limit', sa.Float(), nullable=False, server_default='4.0'),
        sa.Column('preferred_session_minutes', sa.Integer(), nullable=False, server_default='60'),
        sa.Column('short_break_minutes', sa.Integer(), nullable=False, server_default='10'),
        sa.Column('long_break_minutes', sa.Integer(), nullable=False, server_default='25'),
        sa.Column('max_continuous_study_minutes', sa.Integer(), nullable=False, server_default='120'),
        sa.Column('rest_days', sa.JSON(), nullable=False),
        sa.Column('preferred_periods', sa.JSON(), nullable=False),
        sa.Column('auto_apply_low_impact_reschedules', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id'),
    )
    op.create_index('ix_student_availability_settings_user_id', 'student_availability_settings', ['user_id'], unique=True)

    # 3. availability_windows
    op.create_table(
        'availability_windows',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('day_of_week', sa.Integer(), nullable=False),
        sa.Column('start_time', sa.String(length=10), nullable=False),
        sa.Column('end_time', sa.String(length=10), nullable=False),
        sa.Column('window_type', sa.String(length=40), nullable=False, server_default='available'),
        sa.Column('label', sa.String(length=150), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_avail_windows_user_day', 'availability_windows', ['user_id', 'day_of_week'], unique=False)

    # 4. availability_exceptions
    op.create_table(
        'availability_exceptions',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('exception_date', sa.Date(), nullable=False),
        sa.Column('is_full_day_unavailable', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('start_time', sa.String(length=10), nullable=True),
        sa.Column('end_time', sa.String(length=10), nullable=True),
        sa.Column('exception_type', sa.String(length=40), nullable=False, server_default='holiday'),
        sa.Column('reason', sa.String(length=255), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_avail_exceptions_user_date', 'availability_exceptions', ['user_id', 'exception_date'], unique=False)

    # 5. examinations
    op.create_table(
        'examinations',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('subject_id', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('exam_type', sa.String(length=40), nullable=False, server_default='semester'),
        sa.Column('exam_date', sa.Date(), nullable=True),
        sa.Column('exam_time', sa.String(length=10), nullable=True),
        sa.Column('priority', sa.String(length=20), nullable=False, server_default='high'),
        sa.Column('weightage_percent', sa.Float(), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('is_completed', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['subject_id'], ['student_subjects.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_examinations_user_id', 'examinations', ['user_id'], unique=False)
    op.create_index('ix_examinations_exam_date', 'examinations', ['exam_date'], unique=False)

    # 6. study_plan_versions
    op.create_table(
        'study_plan_versions',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('study_plan_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('version_number', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('version_type', sa.String(length=40), nullable=False, server_default='generated'),
        sa.Column('revision_reason', sa.Text(), nullable=True),
        sa.Column('approval_status', sa.String(length=30), nullable=False, server_default='pending_review'),
        sa.Column('approved_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('previous_version_id', sa.Integer(), nullable=True),
        sa.Column('workflow_id', sa.String(length=64), nullable=True),
        sa.Column('plan_snapshot', sa.JSON(), nullable=False),
        sa.Column('validation_snapshot', sa.JSON(), nullable=False),
        sa.Column('changed_sessions_summary', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['study_plan_id'], ['study_plans.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['previous_version_id'], ['study_plan_versions.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_study_plan_versions_plan_id', 'study_plan_versions', ['study_plan_id'], unique=False)

    # 7. study_sessions
    op.create_table(
        'study_sessions',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('study_plan_id', sa.Integer(), nullable=True),
        sa.Column('version_id', sa.Integer(), nullable=True),
        sa.Column('subject_id', sa.Integer(), nullable=True),
        sa.Column('unit_id', sa.Integer(), nullable=True),
        sa.Column('topic_id', sa.Integer(), nullable=True),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('learning_objective', sa.Text(), nullable=True),
        sa.Column('scheduled_date', sa.Date(), nullable=False),
        sa.Column('start_time', sa.String(length=10), nullable=False),
        sa.Column('end_time', sa.String(length=10), nullable=False),
        sa.Column('planned_duration_minutes', sa.Integer(), nullable=False),
        sa.Column('actual_duration_minutes', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('session_type', sa.String(length=40), nullable=False, server_default='new_topic'),
        sa.Column('priority_score', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('priority_label', sa.String(length=20), nullable=False, server_default='medium'),
        sa.Column('priority_explanation', sa.Text(), nullable=True),
        sa.Column('priority_source_breakdown', sa.JSON(), nullable=False),
        sa.Column('status', sa.String(length=30), nullable=False, server_default='scheduled'),
        sa.Column('is_locked', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('is_agent_generated', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('confidence_rating', sa.Integer(), nullable=True),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('rescheduled_from_session_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['study_plan_id'], ['study_plans.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['version_id'], ['study_plan_versions.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['subject_id'], ['student_subjects.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['unit_id'], ['subject_units.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['topic_id'], ['subject_topics.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_study_sessions_user_date', 'study_sessions', ['user_id', 'scheduled_date'], unique=False)
    op.create_index('ix_study_sessions_status', 'study_sessions', ['status'], unique=False)

    # 8. study_session_activities
    op.create_table(
        'study_session_activities',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('session_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('event_type', sa.String(length=40), nullable=False),
        sa.Column('recorded_minutes', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('details', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['session_id'], ['study_sessions.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_study_session_activities_session_id', 'study_session_activities', ['session_id'], unique=False)

    # 9. revision_schedules
    op.create_table(
        'revision_schedules',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('subject_id', sa.Integer(), nullable=False),
        sa.Column('topic_id', sa.Integer(), nullable=False),
        sa.Column('study_session_id', sa.Integer(), nullable=True),
        sa.Column('interval_days', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('due_date', sa.Date(), nullable=False),
        sa.Column('status', sa.String(length=30), nullable=False, server_default='scheduled'),
        sa.Column('confidence_rating', sa.Integer(), nullable=True),
        sa.Column('recall_prompt', sa.Text(), nullable=True),
        sa.Column('source_evidence', sa.JSON(), nullable=False),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['subject_id'], ['student_subjects.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['topic_id'], ['subject_topics.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['study_session_id'], ['study_sessions.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_revision_schedules_user_due', 'revision_schedules', ['user_id', 'due_date'], unique=False)

    # 10. rescheduling_proposals
    op.create_table(
        'rescheduling_proposals',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('study_plan_id', sa.Integer(), nullable=True),
        sa.Column('trigger_reason', sa.String(length=60), nullable=False),
        sa.Column('affected_session_ids', sa.JSON(), nullable=False),
        sa.Column('proposed_changes', sa.JSON(), nullable=False),
        sa.Column('unscheduled_workload', sa.JSON(), nullable=False),
        sa.Column('validation_summary', sa.JSON(), nullable=False),
        sa.Column('explanation', sa.Text(), nullable=False),
        sa.Column('impact_level', sa.String(length=20), nullable=False, server_default='medium'),
        sa.Column('status', sa.String(length=30), nullable=False, server_default='pending'),
        sa.Column('applied_version_id', sa.Integer(), nullable=True),
        sa.Column('resolved_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['study_plan_id'], ['study_plans.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_rescheduling_proposals_user_status', 'rescheduling_proposals', ['user_id', 'status'], unique=False)

    # 11. plan_validation_results
    op.create_table(
        'plan_validation_results',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('study_plan_id', sa.Integer(), nullable=True),
        sa.Column('version_id', sa.Integer(), nullable=True),
        sa.Column('validation_status', sa.String(length=20), nullable=False, server_default='valid'),
        sa.Column('is_valid', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('errors', sa.JSON(), nullable=False),
        sa.Column('warnings', sa.JSON(), nullable=False),
        sa.Column('unscheduled_workload', sa.JSON(), nullable=False),
        sa.Column('suggested_corrections', sa.JSON(), nullable=False),
        sa.Column('checks_run', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['study_plan_id'], ['study_plans.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['version_id'], ['study_plan_versions.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
    )

    # 12. focus_timer_logs
    op.create_table(
        'focus_timer_logs',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('session_id', sa.Integer(), nullable=True),
        sa.Column('subject_id', sa.Integer(), nullable=True),
        sa.Column('topic_id', sa.Integer(), nullable=True),
        sa.Column('mode', sa.String(length=30), nullable=False, server_default='pomodoro'),
        sa.Column('planned_minutes', sa.Integer(), nullable=False, server_default='25'),
        sa.Column('actual_seconds', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('ended_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('last_heartbeat_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='active'),
        sa.Column('client_session_uuid', sa.String(length=64), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['session_id'], ['study_sessions.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['subject_id'], ['student_subjects.id'], ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['topic_id'], ['subject_topics.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('client_session_uuid'),
    )
    op.create_index('ix_focus_timer_logs_user_id', 'focus_timer_logs', ['user_id'], unique=False)
    op.create_index('ix_focus_timer_logs_uuid', 'focus_timer_logs', ['client_session_uuid'], unique=True)

    # 13. notifications
    op.create_table(
        'notifications',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('notification_type', sa.String(length=50), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('message', sa.Text(), nullable=False),
        sa.Column('related_entity_type', sa.String(length=50), nullable=True),
        sa.Column('related_entity_id', sa.Integer(), nullable=True),
        sa.Column('dedup_key', sa.String(length=120), nullable=True),
        sa.Column('is_read', sa.Boolean(), nullable=False, server_default='false'),
        sa.Column('read_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_notifications_user_read', 'notifications', ['user_id', 'is_read'], unique=False)


def downgrade() -> None:
    op.drop_table('notifications')
    op.drop_table('focus_timer_logs')
    op.drop_table('plan_validation_results')
    op.drop_table('rescheduling_proposals')
    op.drop_table('revision_schedules')
    op.drop_table('study_session_activities')
    op.drop_table('study_sessions')
    op.drop_table('study_plan_versions')
    op.drop_table('examinations')
    op.drop_table('availability_exceptions')
    op.drop_table('availability_windows')
    op.drop_table('student_availability_settings')
