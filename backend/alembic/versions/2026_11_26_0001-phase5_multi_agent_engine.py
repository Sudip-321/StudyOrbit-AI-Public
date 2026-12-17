"""Phase 5: Real Multi-Agent AI Engine and Intelligent Agent Orchestration

Revision ID: phase5_multi_agent_001
Revises: phase4_syllabus_documents_001
Create Date: 2026-11-26 18:30:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'phase5_multi_agent_001'
down_revision: Union[str, None] = 'phase4_syllabus_documents_001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # -------------------------------------------------------------
    # 1. Create ai_workflows
    # -------------------------------------------------------------
    op.create_table(
        'ai_workflows',
        sa.Column('id', sa.String(length=64), primary_key=True, nullable=False),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('workflow_type', sa.String(length=50), nullable=False),
        sa.Column('status', sa.String(length=30), nullable=False, server_default='pending'),
        sa.Column('request_payload', sa.JSON(), nullable=False),
        sa.Column('final_result', sa.JSON(), nullable=True),
        sa.Column('summary', sa.Text(), nullable=True, server_default=''),
        sa.Column('total_tokens', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('estimated_cost_usd', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('error_category', sa.String(length=100), nullable=True),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('retry_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    )
    op.create_index(op.f('ix_ai_workflows_id'), 'ai_workflows', ['id'], unique=False)
    op.create_index(op.f('ix_ai_workflows_user_id'), 'ai_workflows', ['user_id'], unique=False)
    op.create_index(op.f('ix_ai_workflows_workflow_type'), 'ai_workflows', ['workflow_type'], unique=False)
    op.create_index(op.f('ix_ai_workflows_status'), 'ai_workflows', ['status'], unique=False)

    # -------------------------------------------------------------
    # 2. Create agent_execution_records
    # -------------------------------------------------------------
    op.create_table(
        'agent_execution_records',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('workflow_id', sa.String(length=64), sa.ForeignKey('ai_workflows.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('agent_name', sa.String(length=50), nullable=False),
        sa.Column('step_number', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('status', sa.String(length=30), nullable=False, server_default='running'),
        sa.Column('input_summary', sa.Text(), nullable=True, server_default=''),
        sa.Column('output_summary', sa.Text(), nullable=True, server_default=''),
        sa.Column('action_summary', sa.Text(), nullable=True, server_default=''),
        sa.Column('duration_ms', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('tokens_used', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('error_message', sa.Text(), nullable=True),
        sa.Column('started_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(op.f('ix_agent_execution_records_id'), 'agent_execution_records', ['id'], unique=False)
    op.create_index(op.f('ix_agent_execution_records_workflow_id'), 'agent_execution_records', ['workflow_id'], unique=False)
    op.create_index(op.f('ix_agent_execution_records_user_id'), 'agent_execution_records', ['user_id'], unique=False)
    op.create_index(op.f('ix_agent_execution_records_agent_name'), 'agent_execution_records', ['agent_name'], unique=False)
    op.create_index(op.f('ix_agent_execution_records_status'), 'agent_execution_records', ['status'], unique=False)

    # -------------------------------------------------------------
    # 3. Create workflow_checkpoints
    # -------------------------------------------------------------
    op.create_table(
        'workflow_checkpoints',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('workflow_id', sa.String(length=64), sa.ForeignKey('ai_workflows.id', ondelete='CASCADE'), nullable=False),
        sa.Column('step_name', sa.String(length=50), nullable=False),
        sa.Column('state_snapshot', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    )
    op.create_index(op.f('ix_workflow_checkpoints_id'), 'workflow_checkpoints', ['id'], unique=False)
    op.create_index(op.f('ix_workflow_checkpoints_workflow_id'), 'workflow_checkpoints', ['workflow_id'], unique=False)
    op.create_index(op.f('ix_workflow_checkpoints_step_name'), 'workflow_checkpoints', ['step_name'], unique=False)

    # -------------------------------------------------------------
    # 4. Create ai_usage_events
    # -------------------------------------------------------------
    op.create_table(
        'ai_usage_events',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('workflow_id', sa.String(length=64), sa.ForeignKey('ai_workflows.id', ondelete='SET NULL'), nullable=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('agent_name', sa.String(length=50), nullable=False),
        sa.Column('model_name', sa.String(length=100), nullable=False),
        sa.Column('prompt_tokens', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('completion_tokens', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('total_tokens', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('estimated_cost_usd', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    )
    op.create_index(op.f('ix_ai_usage_events_id'), 'ai_usage_events', ['id'], unique=False)
    op.create_index(op.f('ix_ai_usage_events_workflow_id'), 'ai_usage_events', ['workflow_id'], unique=False)
    op.create_index(op.f('ix_ai_usage_events_user_id'), 'ai_usage_events', ['user_id'], unique=False)
    op.create_index(op.f('ix_ai_usage_events_agent_name'), 'ai_usage_events', ['agent_name'], unique=False)
    op.create_index(op.f('ix_ai_usage_events_created_at'), 'ai_usage_events', ['created_at'], unique=False)


def downgrade() -> None:
    op.drop_table('ai_usage_events')
    op.drop_table('workflow_checkpoints')
    op.drop_table('agent_execution_records')
    op.drop_table('ai_workflows')
