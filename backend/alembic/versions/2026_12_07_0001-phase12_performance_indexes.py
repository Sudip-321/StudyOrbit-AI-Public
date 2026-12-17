"""Phase 12: Composite Database Performance Indexes

Revision ID: phase12_performance_indexes_001
Revises: phase11_admin_notif_audit_001
Create Date: 2026-12-07 18:50:00.000000

Safely adds missing composite indexes on hot query paths (notifications,
study_sessions, tutor_messages, admin_audit_logs) using existence checks.
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "phase12_performance_indexes_001"
down_revision: Union[str, None] = "phase11_admin_notif_audit_001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


_INDEX_SPECS = [
    ("notifications", "ix_notifications_user_read_created", ["user_id", "is_read", "created_at"]),
    ("study_sessions", "ix_study_sessions_user_status_date", ["user_id", "status", "scheduled_date"]),
    ("tutor_messages", "ix_tutor_messages_conv_created", ["conversation_id", "created_at"]),
    ("admin_audit_logs", "ix_audit_logs_action_created", ["action_type", "created_at"]),
]


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    for table_name, index_name, columns in _INDEX_SPECS:
        if table_name not in tables:
            continue
        existing = {idx["name"] for idx in inspector.get_indexes(table_name)}
        if index_name not in existing:
            op.create_index(index_name, table_name, columns, unique=False)


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    for table_name, index_name, _columns in reversed(_INDEX_SPECS):
        if table_name not in tables:
            continue
        existing = {idx["name"] for idx in inspector.get_indexes(table_name)}
        if index_name in existing:
            op.drop_index(index_name, table_name=table_name)
