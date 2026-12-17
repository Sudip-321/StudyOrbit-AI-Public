"""Phase 9: Digital Learning Twin, Academic Event Store, Topic Learning State & Analytics

Revision ID: phase9_learning_twin_001
Revises: phase8_assessment_viva_001
Create Date: 2026-12-02 19:50:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "phase9_learning_twin_001"
down_revision: Union[str, None] = "phase8_assessment_viva_001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. academic_learning_events
    op.create_table(
        "academic_learning_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("subject_id", sa.Integer(), nullable=True),
        sa.Column("unit_id", sa.Integer(), nullable=True),
        sa.Column("topic_id", sa.Integer(), nullable=True),
        sa.Column("event_type", sa.String(length=60), nullable=False),
        sa.Column("source_table", sa.String(length=60), nullable=False),
        sa.Column("source_record_id", sa.String(length=64), nullable=False),
        sa.Column("dedup_key", sa.String(length=180), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("processing_status", sa.String(length=30), server_default="processed", nullable=False),
        sa.Column("algorithm_version", sa.String(length=20), server_default="9.0.0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["subject_id"], ["student_subjects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["topic_id"], ["subject_topics.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["unit_id"], ["subject_units.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "dedup_key", name="uq_learning_event_user_dedup"),
    )
    op.create_index("ix_academic_learning_events_user_id", "academic_learning_events", ["user_id"])
    op.create_index("ix_academic_learning_events_subject_id", "academic_learning_events", ["subject_id"])
    op.create_index("ix_academic_learning_events_topic_id", "academic_learning_events", ["topic_id"])
    op.create_index("ix_academic_learning_events_event_type", "academic_learning_events", ["event_type"])
    op.create_index("ix_academic_learning_events_occurred_at", "academic_learning_events", ["occurred_at"])
    op.create_index(
        "ix_learning_events_user_type_time",
        "academic_learning_events",
        ["user_id", "event_type", "occurred_at"],
    )

    # 2. student_learning_twins
    op.create_table(
        "student_learning_twins",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("algorithm_version", sa.String(length=20), server_default="9.0.0", nullable=False),
        sa.Column("last_recomputed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_event_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("evidence_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("total_recorded_study_minutes", sa.Integer(), server_default="0", nullable=False),
        sa.Column("total_assessment_attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("total_viva_sessions", sa.Integer(), server_default="0", nullable=False),
        sa.Column("total_flashcard_reviews", sa.Integer(), server_default="0", nullable=False),
        sa.Column("total_completed_revisions", sa.Integer(), server_default="0", nullable=False),
        sa.Column("current_streak_days", sa.Integer(), server_default="0", nullable=False),
        sa.Column("longest_streak_days", sa.Integer(), server_default="0", nullable=False),
        sa.Column("active_study_days_30d", sa.Integer(), server_default="0", nullable=False),
        sa.Column("daily_target_completion_rate", sa.Float(), nullable=True),
        sa.Column("weekly_target_completion_rate", sa.Float(), nullable=True),
        sa.Column("overall_readiness_indicator", sa.Float(), nullable=True),
        sa.Column("readiness_status", sa.String(length=40), server_default="insufficient_evidence", nullable=False),
        sa.Column("readiness_factors_json", sa.JSON(), nullable=False),
        sa.Column("workload_summary_json", sa.JSON(), nullable=False),
        sa.Column("profile_summary_json", sa.JSON(), nullable=False),
        sa.Column("ai_narrative_explanation", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )
    op.create_index("ix_student_learning_twins_user_id", "student_learning_twins", ["user_id"])

    # 3. topic_learning_states
    op.create_table(
        "topic_learning_states",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("subject_id", sa.Integer(), nullable=False),
        sa.Column("unit_id", sa.Integer(), nullable=True),
        sa.Column("topic_id", sa.Integer(), nullable=False),
        sa.Column("learning_evidence_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("completed_study_minutes", sa.Integer(), server_default="0", nullable=False),
        sa.Column("assessment_attempts_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("distinct_questions_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("objective_accuracy_percent", sa.Float(), nullable=True),
        sa.Column("subjective_viva_score_percent", sa.Float(), nullable=True),
        sa.Column("flashcard_reviews_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("flashcard_recall_rate_percent", sa.Float(), nullable=True),
        sa.Column("revisions_completed_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("student_confidence_rating", sa.Float(), nullable=True),
        sa.Column("last_reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_activity_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("estimated_mastery_percent", sa.Float(), nullable=True),
        sa.Column("learning_state_category", sa.String(length=40), server_default="Not Started", nullable=False),
        sa.Column("evidence_confidence_level", sa.String(length=40), server_default="Insufficient evidence", nullable=False),
        sa.Column("evidence_confidence_reason", sa.Text(), server_default="", nullable=False),
        sa.Column("strength_gap_label", sa.String(length=40), server_default="Insufficient evidence", nullable=False),
        sa.Column("strength_gap_explanation", sa.Text(), server_default="", nullable=False),
        sa.Column("estimated_retention", sa.Float(), nullable=True),
        sa.Column("memory_stability_days", sa.Float(), nullable=True),
        sa.Column("recommended_next_revision", sa.Date(), nullable=True),
        sa.Column("source_references_json", sa.JSON(), nullable=False),
        sa.Column("algorithm_version", sa.String(length=20), server_default="9.0.0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["subject_id"], ["student_subjects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["topic_id"], ["subject_topics.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["unit_id"], ["subject_units.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "topic_id", name="uq_twin_topic_state"),
    )
    op.create_index("ix_topic_learning_states_user_id", "topic_learning_states", ["user_id"])
    op.create_index("ix_topic_learning_states_subject_id", "topic_learning_states", ["subject_id"])
    op.create_index("ix_topic_learning_states_topic_id", "topic_learning_states", ["topic_id"])
    op.create_index("ix_twin_topic_user_subject", "topic_learning_states", ["user_id", "subject_id"])

    # 4. learning_snapshots
    op.create_table(
        "learning_snapshots",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("trigger_event", sa.String(length=80), nullable=False),
        sa.Column("snapshot_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("total_study_minutes", sa.Integer(), server_default="0", nullable=False),
        sa.Column("topics_completed", sa.Integer(), server_default="0", nullable=False),
        sa.Column("total_topics", sa.Integer(), server_default="0", nullable=False),
        sa.Column("objective_accuracy_percent", sa.Float(), nullable=True),
        sa.Column("readiness_indicator", sa.Float(), nullable=True),
        sa.Column("due_revisions_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("state_delta_json", sa.JSON(), nullable=False),
        sa.Column("summary_json", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_learning_snapshots_user_id", "learning_snapshots", ["user_id"])
    op.create_index("ix_learning_snapshots_snapshot_at", "learning_snapshots", ["snapshot_at"])

    # 5. learning_recommendations
    op.create_table(
        "learning_recommendations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("subject_id", sa.Integer(), nullable=True),
        sa.Column("topic_id", sa.Integer(), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("recommendation_type", sa.String(length=50), nullable=False),
        sa.Column("supporting_evidence", sa.Text(), nullable=False),
        sa.Column("recommended_action", sa.Text(), nullable=False),
        sa.Column("action_target", sa.String(length=40), server_default="planner", nullable=False),
        sa.Column("priority", sa.String(length=20), server_default="medium", nullable=False),
        sa.Column("estimated_duration_minutes", sa.Integer(), nullable=True),
        sa.Column("academic_deadline", sa.Date(), nullable=True),
        sa.Column("status", sa.String(length=20), server_default="active", nullable=False),
        sa.Column("dedup_key", sa.String(length=160), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["subject_id"], ["student_subjects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["topic_id"], ["subject_topics.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_learning_recommendations_user_id", "learning_recommendations", ["user_id"])
    op.create_index("ix_learning_recommendations_subject_id", "learning_recommendations", ["subject_id"])
    op.create_index("ix_learning_recommendations_topic_id", "learning_recommendations", ["topic_id"])
    op.create_index("ix_learning_recommendations_dedup_key", "learning_recommendations", ["dedup_key"])
    op.create_index("ix_learning_rec_user_status", "learning_recommendations", ["user_id", "status"])

    # 6. what_if_simulations
    op.create_table(
        "what_if_simulations",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("label", sa.String(length=150), server_default="What-If Capacity Simulation", nullable=False),
        sa.Column("input_parameters_json", sa.JSON(), nullable=False),
        sa.Column("projected_outcome_json", sa.JSON(), nullable=False),
        sa.Column("is_applied", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_what_if_simulations_user_id", "what_if_simulations", ["user_id"])

    # 7. learning_twin_job_runs
    op.create_table(
        "learning_twin_job_runs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("operation_type", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("duration_ms", sa.Integer(), server_default="0", nullable=False),
        sa.Column("events_processed", sa.Integer(), server_default="0", nullable=False),
        sa.Column("error_category", sa.String(length=100), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_learning_twin_job_runs_op", "learning_twin_job_runs", ["operation_type"])
    op.create_index("ix_learning_twin_job_runs_status", "learning_twin_job_runs", ["status"])
    op.create_index("ix_learning_twin_job_runs_created_at", "learning_twin_job_runs", ["created_at"])


def downgrade() -> None:
    op.drop_table("learning_twin_job_runs")
    op.drop_table("what_if_simulations")
    op.drop_table("learning_recommendations")
    op.drop_table("learning_snapshots")
    op.drop_table("topic_learning_states")
    op.drop_table("student_learning_twins")
    op.drop_table("academic_learning_events")
