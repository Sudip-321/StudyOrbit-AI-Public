"""Phase 10.2: Align legacy study_plans schema constraints and column types with ORM

Revision ID: phase102_study_plans_schema_001
Revises: phase10_kg_survival_focus_001
Create Date: 2026-12-03 15:35:00.000000

Safely resolves Phase 3 -> Phase 6 schema drift on study_plans without resetting
PostgreSQL or deleting any academic records:
- Ensures study_plans.subject_code exists and is nullable (multi-subject plans have NULL;
  single-subject plans store genuine StudentSubject.code without fake placeholder codes).
- Safely converts legacy TIMESTAMPTZ start_date / end_date columns to DATE and makes them nullable.
- Drops restrictive NOT NULL constraints on legacy Phase 3 columns (total_hours_allocated,
  hours_completed) if present, preserving existing rows and defaults.
"""

from typing import Dict, Sequence, Union
from alembic import op
import sqlalchemy as sa


revision: str = "phase102_study_plans_schema_001"
down_revision: Union[str, None] = "phase10_kg_survival_focus_001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _get_study_plans_columns(bind) -> Dict[str, Dict[str, str]]:
    rows = bind.execute(
        sa.text(
            """
            SELECT column_name, data_type, is_nullable
            FROM information_schema.columns
            WHERE table_schema = current_schema() AND table_name = 'study_plans'
            """
        )
    ).fetchall()
    return {
        r[0]: {"data_type": str(r[1]).lower(), "is_nullable": str(r[2]).upper()}
        for r in rows
    }


def upgrade() -> None:
    bind = op.get_bind()
    cols = _get_study_plans_columns(bind)

    # 1. subject_code: add if absent, drop NOT NULL if present from Phase 3
    if "subject_code" not in cols:
        op.add_column("study_plans", sa.Column("subject_code", sa.String(length=50), nullable=True))
    elif cols["subject_code"]["is_nullable"] == "NO":
        op.execute(sa.text("ALTER TABLE study_plans ALTER COLUMN subject_code DROP NOT NULL;"))

    op.execute(
        sa.text("CREATE INDEX IF NOT EXISTS ix_study_plans_subject_code ON study_plans (subject_code);")
    )

    # 2. start_date / end_date: convert TIMESTAMPTZ -> DATE (if needed) and drop NOT NULL
    for col_name in ("start_date", "end_date"):
        if col_name not in cols:
            op.add_column("study_plans", sa.Column(col_name, sa.Date(), nullable=True))
        else:
            if cols[col_name]["data_type"] != "date":
                op.execute(
                    sa.text(
                        f"ALTER TABLE study_plans ALTER COLUMN {col_name} TYPE DATE USING {col_name}::date;"
                    )
                )
            if cols[col_name]["is_nullable"] == "NO":
                op.execute(
                    sa.text(f"ALTER TABLE study_plans ALTER COLUMN {col_name} DROP NOT NULL;")
                )

    # 3. Relax any legacy Phase 3 extra columns so inserts without them never fail
    for legacy_col in ("total_hours_allocated", "hours_completed"):
        if legacy_col in cols and cols[legacy_col]["is_nullable"] == "NO":
            op.execute(
                sa.text(f"ALTER TABLE study_plans ALTER COLUMN {legacy_col} DROP NOT NULL;")
            )


def downgrade() -> None:
    # Non-destructive downgrade: preserve existing plan data and nullable compatibility
    op.execute(sa.text("DROP INDEX IF EXISTS ix_study_plans_subject_code;"))
