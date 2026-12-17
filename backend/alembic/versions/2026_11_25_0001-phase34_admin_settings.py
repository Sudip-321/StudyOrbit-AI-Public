"""Phase 3.4: Dedicated Administrator Settings, Profile, Platform Configuration, and AI Settings

Revision ID: phase34_admin_settings_001
Revises: phase3_auth_onboarding_001
Create Date: 2026-11-25 01:45:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'phase34_admin_settings_001'
down_revision: Union[str, None] = 'phase3_auth_onboarding_001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. admin_profiles table
    op.create_table(
        'admin_profiles',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('designation', sa.String(length=255), server_default='System Administrator', nullable=False),
        sa.Column('organization', sa.String(length=255), server_default='StudyOrbit AI', nullable=False),
        sa.Column('time_zone', sa.String(length=100), server_default='Asia/Kolkata', nullable=False),
        sa.Column('preferred_language', sa.String(length=10), server_default='en', nullable=False),
        sa.Column('avatar_url', sa.Text(), nullable=True),
        sa.Column('phone_number', sa.String(length=50), nullable=True),
        sa.Column('notification_preferences', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_admin_profiles_id'), 'admin_profiles', ['id'], unique=False)
    op.create_index(op.f('ix_admin_profiles_user_id'), 'admin_profiles', ['user_id'], unique=True)

    # 2. platform_settings table
    op.create_table(
        'platform_settings',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('app_name', sa.String(length=255), server_default='StudyOrbit AI', nullable=False),
        sa.Column('default_language', sa.String(length=10), server_default='en', nullable=False),
        sa.Column('default_time_zone', sa.String(length=100), server_default='Asia/Kolkata', nullable=False),
        sa.Column('allow_student_registration', sa.Boolean(), server_default='true', nullable=False),
        sa.Column('maintenance_mode', sa.Boolean(), server_default='false', nullable=False),
        sa.Column('system_email_notifications', sa.Boolean(), server_default='true', nullable=False),
        sa.Column('ai_default_provider', sa.String(length=50), server_default='gemini', nullable=False),
        sa.Column('ai_default_model', sa.String(length=100), server_default='gemini-1.5-pro', nullable=False),
        sa.Column('ai_daily_request_limit_per_user', sa.Integer(), server_default='100', nullable=False),
        sa.Column('ai_agent_execution_timeout_seconds', sa.Integer(), server_default='60', nullable=False),
        sa.Column('ai_service_active', sa.Boolean(), server_default='true', nullable=False),
        sa.Column('updated_by_user_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['updated_by_user_id'], ['users.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id')
    )


def downgrade() -> None:
    op.drop_table('platform_settings')
    op.drop_index(op.f('ix_admin_profiles_user_id'), table_name='admin_profiles')
    op.drop_index(op.f('ix_admin_profiles_id'), table_name='admin_profiles')
    op.drop_table('admin_profiles')
