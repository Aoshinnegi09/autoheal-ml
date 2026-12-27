"""Bind training evidence to specific immutable feature and outcome sources."""

import sqlalchemy as sa
from alembic import op

revision = "p4_supervision"
down_revision = "p4_lineage"


def upgrade() -> None:
    op.create_table(
        "training_evidence",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column(
            "dataset_id", sa.String(64), sa.ForeignKey("dataset_manifests.id"), nullable=False
        ),
        sa.Column("outcome_run", sa.String(64), sa.ForeignKey("ingestion_runs.id"), nullable=False),
        sa.Column("cutoff", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decision", sa.String(), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=False),
        sa.Column("recorded", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "decision IN ('PASS','BLOCKED','INSUFFICIENT_DATA')", name="training_decision"
        ),
    )
    op.create_index("ix_training_dataset", "training_evidence", ["dataset_id", "recorded"])


def downgrade() -> None:
    op.drop_table("training_evidence")
