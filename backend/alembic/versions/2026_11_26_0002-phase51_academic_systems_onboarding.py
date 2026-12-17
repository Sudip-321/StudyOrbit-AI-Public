"""Phase 5.1: Academic Systems & Onboarding Persistence

Revision ID: phase51_academic_systems_001
Revises: phase5_multi_agent_001
Create Date: 2026-11-26 20:25:00.000000

Adds academic_system, grading_system, target_score, current_score, trimester,
onboarding_current_step, and onboarding_completed_at to student_profiles table.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'phase51_academic_systems_001'
down_revision: Union[str, None] = 'phase5_multi_agent_001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add new columns to student_profiles with safe server defaults
    op.add_column(
        'student_profiles',
        sa.Column('academic_system', sa.String(length=50), nullable=False, server_default='semester')
    )
    op.add_column(
        'student_profiles',
        sa.Column('grading_system', sa.String(length=50), nullable=False, server_default='gpa_4')
    )
    op.add_column(
        'student_profiles',
        sa.Column('target_score', sa.Float(), nullable=True)
    )
    op.add_column(
        'student_profiles',
        sa.Column('current_score', sa.Float(), nullable=True)
    )
    op.add_column(
        'student_profiles',
        sa.Column('trimester', sa.String(length=50), nullable=True, server_default='')
    )
    op.add_column(
        'student_profiles',
        sa.Column('onboarding_current_step', sa.Integer(), nullable=False, server_default='1')
    )
    op.add_column(
        'student_profiles',
        sa.Column('onboarding_completed_at', sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    op.drop_column('student_profiles', 'onboarding_completed_at')
    op.drop_column('student_profiles', 'onboarding_current_step')
    op.drop_column('student_profiles', 'trimester')
    op.drop_column('student_profiles', 'current_score')
    op.drop_column('student_profiles', 'target_score')
    op.drop_column('student_profiles', 'grading_system')
    op.drop_column('student_profiles', 'academic_system')
