"""Phase 10: Knowledge Graph, Learning Paths, Exam Survival Mode, Past Paper Analysis & Advanced Focus Mode

Revision ID: phase10_kg_survival_focus_001
Revises: phase9_learning_twin_001
Create Date: 2026-12-03 14:35:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "phase10_kg_survival_focus_001"
down_revision: Union[str, None] = "phase9_learning_twin_001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. knowledge_graph_nodes
    op.create_table(
        "knowledge_graph_nodes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("node_key", sa.String(length=180), nullable=False),
        sa.Column("node_type", sa.String(length=40), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("subject_id", sa.Integer(), nullable=True),
        sa.Column("unit_id", sa.Integer(), nullable=True),
        sa.Column("topic_id", sa.Integer(), nullable=True),
        sa.Column("source_document_id", sa.Integer(), nullable=True),
        sa.Column("source_page_ref", sa.String(length=100), nullable=True),
        sa.Column("origin", sa.String(length=40), server_default="confirmed_syllabus", nullable=False),
        sa.Column("verification_status", sa.String(length=30), server_default="confirmed", nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("algorithm_version", sa.String(length=20), server_default="10.0.0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["source_document_id"], ["uploaded_documents.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["subject_id"], ["student_subjects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["topic_id"], ["subject_topics.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["unit_id"], ["subject_units.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "node_key", name="uq_kg_node_user_key"),
    )
    op.create_index("ix_knowledge_graph_nodes_user_id", "knowledge_graph_nodes", ["user_id"])
    op.create_index("ix_knowledge_graph_nodes_node_type", "knowledge_graph_nodes", ["node_type"])
    op.create_index("ix_knowledge_graph_nodes_subject_id", "knowledge_graph_nodes", ["subject_id"])
    op.create_index("ix_knowledge_graph_nodes_topic_id", "knowledge_graph_nodes", ["topic_id"])
    op.create_index(
        "ix_kg_nodes_user_type_subject", "knowledge_graph_nodes", ["user_id", "node_type", "subject_id"]
    )

    # 2. knowledge_graph_relationships
    op.create_table(
        "knowledge_graph_relationships",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("source_node_id", sa.Integer(), nullable=False),
        sa.Column("target_node_id", sa.Integer(), nullable=False),
        sa.Column("relationship_type", sa.String(length=50), nullable=False),
        sa.Column("direction", sa.String(length=20), server_default="directed", nullable=False),
        sa.Column("origin", sa.String(length=40), server_default="confirmed_syllabus", nullable=False),
        sa.Column("verification_status", sa.String(length=30), server_default="confirmed", nullable=False),
        sa.Column("source_document_id", sa.Integer(), nullable=True),
        sa.Column("source_page_ref", sa.String(length=100), nullable=True),
        sa.Column("rationale", sa.Text(), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("algorithm_version", sa.String(length=20), server_default="10.0.0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["source_document_id"], ["uploaded_documents.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["source_node_id"], ["knowledge_graph_nodes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["target_node_id"], ["knowledge_graph_nodes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id",
            "source_node_id",
            "target_node_id",
            "relationship_type",
            name="uq_kg_relationship_unique",
        ),
    )
    op.create_index("ix_knowledge_graph_relationships_user_id", "knowledge_graph_relationships", ["user_id"])
    op.create_index("ix_knowledge_graph_relationships_source_node_id", "knowledge_graph_relationships", ["source_node_id"])
    op.create_index("ix_knowledge_graph_relationships_target_node_id", "knowledge_graph_relationships", ["target_node_id"])
    op.create_index(
        "ix_kg_rel_user_type_status",
        "knowledge_graph_relationships",
        ["user_id", "relationship_type", "verification_status"],
    )

    # 3. knowledge_graph_generation_runs
    op.create_table(
        "knowledge_graph_generation_runs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("subject_id", sa.Integer(), nullable=True),
        sa.Column("workflow_id", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=30), server_default="completed", nullable=False),
        sa.Column("nodes_created", sa.Integer(), server_default="0", nullable=False),
        sa.Column("relationships_created", sa.Integer(), server_default="0", nullable=False),
        sa.Column("ai_suggestions_created", sa.Integer(), server_default="0", nullable=False),
        sa.Column("validation_failures_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("validation_errors_json", sa.JSON(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), server_default="0", nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["subject_id"], ["student_subjects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_knowledge_graph_generation_runs_user_id", "knowledge_graph_generation_runs", ["user_id"])

    # 4. learning_path_proposals
    op.create_table(
        "learning_path_proposals",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("subject_id", sa.Integer(), nullable=True),
        sa.Column("target_topic_id", sa.Integer(), nullable=True),
        sa.Column("exam_id", sa.Integer(), nullable=True),
        sa.Column("goal_title", sa.String(length=255), nullable=False),
        sa.Column("target_deadline", sa.Date(), nullable=True),
        sa.Column("include_ai_suggestions", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("ordered_steps_json", sa.JSON(), nullable=False),
        sa.Column("cycles_detected_json", sa.JSON(), nullable=False),
        sa.Column("warnings_json", sa.JSON(), nullable=False),
        sa.Column("total_estimated_minutes", sa.Integer(), server_default="0", nullable=False),
        sa.Column("status", sa.String(length=30), server_default="draft", nullable=False),
        sa.Column("linked_study_plan_id", sa.Integer(), nullable=True),
        sa.Column("algorithm_version", sa.String(length=20), server_default="10.0.0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["exam_id"], ["examinations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["linked_study_plan_id"], ["study_plans.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["subject_id"], ["student_subjects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["target_topic_id"], ["subject_topics.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_learning_path_proposals_user_id", "learning_path_proposals", ["user_id"])

    # 5. exam_survival_plans
    op.create_table(
        "exam_survival_plans",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("examination_id", sa.Integer(), nullable=True),
        sa.Column("study_plan_id", sa.Integer(), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("window_type", sa.String(length=30), server_default="48h", nullable=False),
        sa.Column("is_hypothetical_deadline", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("exam_date", sa.Date(), nullable=False),
        sa.Column("exam_time", sa.String(length=10), nullable=True),
        sa.Column("hours_remaining", sa.Float(), server_default="48.0", nullable=False),
        sa.Column("available_study_hours", sa.Float(), server_default="8.0", nullable=False),
        sa.Column("preferred_language", sa.String(length=30), server_default="english", nullable=False),
        sa.Column("explanation_depth", sa.String(length=30), server_default="exam_focused", nullable=False),
        sa.Column("revision_approach", sa.String(length=40), server_default="balanced", nullable=False),
        sa.Column("subject_ids_json", sa.JSON(), nullable=False),
        sa.Column("unit_ids_json", sa.JSON(), nullable=False),
        sa.Column("priority_topics_json", sa.JSON(), nullable=False),
        sa.Column("proposed_sessions_json", sa.JSON(), nullable=False),
        sa.Column("unscheduled_topics_json", sa.JSON(), nullable=False),
        sa.Column("limitations_json", sa.JSON(), nullable=False),
        sa.Column("past_paper_summary_json", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=30), server_default="pending_review", nullable=False),
        sa.Column("workflow_id", sa.String(length=64), nullable=True),
        sa.Column("algorithm_version", sa.String(length=20), server_default="10.0.0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["examination_id"], ["examinations.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["study_plan_id"], ["study_plans.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_exam_survival_plans_user_id", "exam_survival_plans", ["user_id"])
    op.create_index("ix_exam_survival_plans_exam_date", "exam_survival_plans", ["exam_date"])

    # 6. revision_kits
    op.create_table(
        "revision_kits",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("subject_id", sa.Integer(), nullable=True),
        sa.Column("topic_id", sa.Integer(), nullable=True),
        sa.Column("survival_plan_id", sa.Integer(), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("language", sa.String(length=30), server_default="english", nullable=False),
        sa.Column("kit_type", sa.String(length=40), server_default="comprehensive", nullable=False),
        sa.Column("summary_markdown", sa.Text(), nullable=False),
        sa.Column("definitions_json", sa.JSON(), nullable=False),
        sa.Column("formulas_json", sa.JSON(), nullable=False),
        sa.Column("short_answers_json", sa.JSON(), nullable=False),
        sa.Column("long_answers_json", sa.JSON(), nullable=False),
        sa.Column("worked_examples_json", sa.JSON(), nullable=False),
        sa.Column("diagrams_json", sa.JSON(), nullable=False),
        sa.Column("practice_questions_json", sa.JSON(), nullable=False),
        sa.Column("viva_questions_json", sa.JSON(), nullable=False),
        sa.Column("checklist_json", sa.JSON(), nullable=False),
        sa.Column("citations_json", sa.JSON(), nullable=False),
        sa.Column("saved_note_id", sa.Integer(), nullable=True),
        sa.Column("algorithm_version", sa.String(length=20), server_default="10.0.0", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["saved_note_id"], ["academic_notes.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["subject_id"], ["student_subjects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["survival_plan_id"], ["exam_survival_plans.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["topic_id"], ["subject_topics.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_revision_kits_user_id", "revision_kits", ["user_id"])

    # 7. past_paper_analysis_records
    op.create_table(
        "past_paper_analysis_records",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("document_id", sa.Integer(), nullable=False),
        sa.Column("subject_id", sa.Integer(), nullable=True),
        sa.Column("paper_classification", sa.String(length=40), server_default="university_previous", nullable=False),
        sa.Column("exam_year", sa.String(length=30), server_default="unknown", nullable=False),
        sa.Column("exam_session", sa.String(length=60), server_default="unknown", nullable=False),
        sa.Column("file_hash", sa.String(length=64), nullable=False),
        sa.Column("extraction_status", sa.String(length=30), server_default="completed", nullable=False),
        sa.Column("extraction_note", sa.Text(), nullable=True),
        sa.Column("questions_extracted_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["uploaded_documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["subject_id"], ["student_subjects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "document_id", name="uq_past_paper_user_doc"),
    )
    op.create_index("ix_past_paper_analysis_records_user_id", "past_paper_analysis_records", ["user_id"])
    op.create_index("ix_past_paper_analysis_records_file_hash", "past_paper_analysis_records", ["file_hash"])

    # 8. extracted_past_questions
    op.create_table(
        "extracted_past_questions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("analysis_record_id", sa.Integer(), nullable=False),
        sa.Column("document_id", sa.Integer(), nullable=False),
        sa.Column("subject_id", sa.Integer(), nullable=True),
        sa.Column("topic_id", sa.Integer(), nullable=True),
        sa.Column("question_number", sa.String(length=40), server_default="", nullable=False),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column("normalized_text", sa.Text(), nullable=False),
        sa.Column("marks", sa.Float(), nullable=True),
        sa.Column("marks_display", sa.String(length=40), server_default="unknown", nullable=False),
        sa.Column("exam_year", sa.String(length=30), server_default="unknown", nullable=False),
        sa.Column("topic_label", sa.String(length=255), server_default="General / Unmapped", nullable=False),
        sa.Column("source_page", sa.Integer(), nullable=True),
        sa.Column("similarity_cluster_id", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["analysis_record_id"], ["past_paper_analysis_records.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["document_id"], ["uploaded_documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["subject_id"], ["student_subjects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["topic_id"], ["subject_topics.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_extracted_past_questions_user_id", "extracted_past_questions", ["user_id"])
    op.create_index("ix_extracted_past_q_user_subject", "extracted_past_questions", ["user_id", "subject_id"])

    # 9. advanced_focus_sessions
    op.create_table(
        "advanced_focus_sessions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("focus_timer_log_id", sa.Integer(), nullable=False),
        sa.Column("study_session_id", sa.Integer(), nullable=True),
        sa.Column("subject_id", sa.Integer(), nullable=True),
        sa.Column("topic_id", sa.Integer(), nullable=True),
        sa.Column("session_objective", sa.String(length=255), server_default="", nullable=False),
        sa.Column("quick_notes", sa.Text(), server_default="", nullable=False),
        sa.Column("reflection_text", sa.Text(), server_default="", nullable=False),
        sa.Column("linked_document_ids_json", sa.JSON(), nullable=False),
        sa.Column("paused_total_seconds", sa.Integer(), server_default="0", nullable=False),
        sa.Column("last_paused_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("fullscreen_used", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("saved_note_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["focus_timer_log_id"], ["focus_timer_logs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["saved_note_id"], ["academic_notes.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["study_session_id"], ["study_sessions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["subject_id"], ["student_subjects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["topic_id"], ["subject_topics.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("focus_timer_log_id", name="uq_advanced_focus_timer_log"),
    )
    op.create_index("ix_advanced_focus_sessions_user_id", "advanced_focus_sessions", ["user_id"])


def downgrade() -> None:
    op.drop_table("advanced_focus_sessions")
    op.drop_table("extracted_past_questions")
    op.drop_table("past_paper_analysis_records")
    op.drop_table("revision_kits")
    op.drop_table("exam_survival_plans")
    op.drop_table("learning_path_proposals")
    op.drop_table("knowledge_graph_generation_runs")
    op.drop_table("knowledge_graph_relationships")
    op.drop_table("knowledge_graph_nodes")
