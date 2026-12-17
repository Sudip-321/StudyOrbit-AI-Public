"""Phase 11: Admin Governance, Announcements, Audit Logs & Smart Notifications

Revision ID: phase11_admin_notif_audit_001
Revises: phase102_study_plans_schema_001
Create Date: 2026-12-06 23:55:00.000000

Safely extends platform_settings & notifications and creates admin_announcements
and admin_audit_logs tables without altering or removing existing student records.
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "phase11_admin_notif_audit_001"
down_revision: Union[str, None] = "phase102_study_plans_schema_001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    # 1. Extend platform_settings safely with upload limits
    ps_cols = {c["name"] for c in inspector.get_columns("platform_settings")} if "platform_settings" in tables else set()
    if "max_upload_file_size_mb" not in ps_cols:
        op.add_column(
            "platform_settings",
            sa.Column("max_upload_file_size_mb", sa.Integer(), server_default="20", nullable=False),
        )
    if "allowed_upload_extensions" not in ps_cols:
        op.add_column(
            "platform_settings",
            sa.Column(
                "allowed_upload_extensions",
                sa.JSON(),
                server_default=sa.text("'[\"pdf\", \"docx\", \"txt\"]'"),
                nullable=False,
            ),
        )

    # 2. Extend notifications safely with priority, action_url, metadata_json
    notif_cols = {c["name"] for c in inspector.get_columns("notifications")} if "notifications" in tables else set()
    if "priority" not in notif_cols:
        op.add_column(
            "notifications",
            sa.Column("priority", sa.String(length=20), server_default="normal", nullable=False),
        )
    if "action_url" not in notif_cols:
        op.add_column(
            "notifications",
            sa.Column("action_url", sa.String(length=255), nullable=True),
        )
    if "metadata_json" not in notif_cols:
        op.add_column(
            "notifications",
            sa.Column("metadata_json", sa.JSON(), server_default=sa.text("'{}'"), nullable=False),
        )

    # 3. Create admin_announcements if not present
    if "admin_announcements" not in tables:
        op.create_table(
            "admin_announcements",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("priority", sa.String(length=20), server_default="normal", nullable=False),
            sa.Column("target_audience", sa.String(length=40), server_default="all_students", nullable=False),
            sa.Column("status", sa.String(length=20), server_default="draft", nullable=False),
            sa.Column("publish_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_by_user_id", sa.Integer(), nullable=True),
            sa.Column("published_by_user_id", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["published_by_user_id"], ["users.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_admin_announcements_id", "admin_announcements", ["id"], unique=False)
        op.create_index("ix_admin_announcements_status", "admin_announcements", ["status"], unique=False)
        op.create_index("ix_admin_announcements_publish_at", "admin_announcements", ["publish_at"], unique=False)
        op.create_index("ix_admin_announcements_expires_at", "admin_announcements", ["expires_at"], unique=False)
        op.create_index("ix_admin_announcements_created_by_user_id", "admin_announcements", ["created_by_user_id"], unique=False)
        op.create_index("ix_admin_announcements_status_pub", "admin_announcements", ["status", "published_at"], unique=False)

    # 4. Create admin_audit_logs if not present
    if "admin_audit_logs" not in tables:
        op.create_table(
            "admin_audit_logs",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("admin_user_id", sa.Integer(), nullable=True),
            sa.Column("admin_email", sa.String(length=255), nullable=False),
            sa.Column("action_type", sa.String(length=80), nullable=False),
            sa.Column("target_type", sa.String(length=50), nullable=False),
            sa.Column("target_id", sa.String(length=64), nullable=True),
            sa.Column("summary", sa.String(length=500), nullable=False),
            sa.Column("details_json", sa.JSON(), server_default=sa.text("'{}'"), nullable=False),
            sa.Column("ip_address", sa.String(length=64), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
            sa.ForeignKeyConstraint(["admin_user_id"], ["users.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_admin_audit_logs_id", "admin_audit_logs", ["id"], unique=False)
        op.create_index("ix_admin_audit_logs_admin_user_id", "admin_audit_logs", ["admin_user_id"], unique=False)
        op.create_index("ix_admin_audit_logs_action_type", "admin_audit_logs", ["action_type"], unique=False)
        op.create_index("ix_admin_audit_logs_created_at", "admin_audit_logs", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_table("admin_audit_logs")
    op.drop_table("admin_announcements")
    op.drop_column("notifications", "metadata_json")
    op.drop_column("notifications", "action_url")
    op.drop_column("notifications", "priority")
    op.drop_column("platform_settings", "allowed_upload_extensions")
    op.drop_column("platform_settings", "max_upload_file_size_mb")
