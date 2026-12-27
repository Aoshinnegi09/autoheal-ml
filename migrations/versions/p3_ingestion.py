import sqlalchemy as sa
from alembic import op

revision = "p3_ingestion"
down_revision = "p2_initial"


def upgrade() -> None:
    op.create_table(
        "ingestion_runs",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("source", sa.String(length=64), nullable=False),
        sa.Column("checksum", sa.String(length=64), nullable=False),
        sa.Column("dataset", sa.String(length=64), nullable=False),
        sa.Column("manifest", sa.JSON(), nullable=False),
        sa.Column("policy", sa.String(), nullable=False),
        sa.Column("mode", sa.String(), nullable=False),
        sa.Column("attempt", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("started", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed", sa.DateTime(timezone=True), nullable=True),
        sa.Column("owner", sa.String(), nullable=True),
        sa.Column("expires", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recoveries", sa.Integer(), nullable=False),
        sa.Column("failure", sa.String(), nullable=True),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("prefix", sa.String(length=64), nullable=False),
        sa.Column("quality", sa.String(), nullable=False),
        sa.Column("accepted", sa.Integer(), nullable=False),
        sa.Column("duplicates", sa.Integer(), nullable=False),
        sa.Column("rejected", sa.Integer(), nullable=False),
        sa.Column("conflicts", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "(status='running')=(owner IS NOT NULL) AND (owner IS NULL)=(expires IS NULL) AND (status='complete')=(completed IS NOT NULL)",
            name="run_ownership",
        ),
        sa.CheckConstraint(
            "status IN ('running','failed','complete') AND mode IN ('replay','live') AND quality IN ('pending','pass','blocked')",
            name="run_status",
        ),
        sa.CheckConstraint(
            "accepted>=0 AND duplicates>=0 AND rejected>=0 AND conflicts BETWEEN 0 AND rejected AND position=accepted+duplicates+rejected AND position<=10000 AND recoveries>=0 AND attempt>=0",
            name="run_counts",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_run_dataset", "ingestion_runs", ["dataset", "source"], unique=False)
    op.create_table(
        "ingestion_batches",
        sa.Column("run_id", sa.String(length=64), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("first", sa.Integer(), nullable=False),
        sa.Column("last", sa.Integer(), nullable=False),
        sa.Column("previous", sa.String(length=64), nullable=False),
        sa.Column("digest", sa.String(length=64), nullable=False),
        sa.Column("committed", sa.DateTime(timezone=True), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("accepted", sa.Integer(), nullable=False),
        sa.Column("duplicates", sa.Integer(), nullable=False),
        sa.Column("rejected", sa.Integer(), nullable=False),
        sa.Column("conflicts", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "accepted>=0 AND duplicates>=0 AND rejected>=0 AND conflicts BETWEEN 0 AND rejected AND last-first+1=accepted+duplicates+rejected AND first>0 AND last>=first AND sequence>0 AND duration_ms>=0",
            name="batch_counts",
        ),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["ingestion_runs.id"],
        ),
        sa.PrimaryKeyConstraint("run_id", "sequence"),
    )
    op.create_table(
        "ingestion_quality_reports",
        sa.Column("run_id", sa.String(length=64), nullable=False),
        sa.Column("digest", sa.String(length=64), nullable=False),
        sa.Column("policy", sa.String(), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=False),
        sa.Column("decision", sa.String(), nullable=False),
        sa.Column("evaluated", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted", sa.Integer(), nullable=False),
        sa.Column("duplicates", sa.Integer(), nullable=False),
        sa.Column("rejected", sa.Integer(), nullable=False),
        sa.Column("conflicts", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "accepted>=0 AND duplicates>=0 AND rejected>=0 AND conflicts BETWEEN 0 AND rejected AND decision IN ('pass','blocked')",
            name="quality_counts",
        ),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["ingestion_runs.id"],
        ),
        sa.PrimaryKeyConstraint("run_id"),
    )
    op.create_table(
        "ingestion_records",
        sa.Column("run_id", sa.String(length=64), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("digest", sa.String(length=64), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("event_id", sa.String(), nullable=True),
        sa.Column("revision", sa.Integer(), nullable=True),
        sa.Column("classification", sa.String(), nullable=False),
        sa.Column("reason", sa.String(), nullable=True),
        sa.Column("retryable", sa.Boolean(), nullable=False),
        sa.Column("processed", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "(revision IS NULL OR revision>0) AND (classification='rejected' OR event_id IS NOT NULL)",
            name="line_identity",
        ),
        sa.CheckConstraint(
            "ordinal>0 AND classification IN ('accepted','duplicate','rejected') AND kind IN ('transactions','outcomes') AND (classification='rejected')=(reason IS NOT NULL)",
            name="line_class",
        ),
        sa.ForeignKeyConstraint(
            ["run_id", "sequence"],
            ["ingestion_batches.run_id", "ingestion_batches.sequence"],
        ),
        sa.PrimaryKeyConstraint("run_id", "ordinal"),
    )
    op.create_index(
        "ix_line_lookup", "ingestion_records", ["event_id", "revision", "processed"], unique=False
    )
    op.create_index(
        "ix_quarantine", "ingestion_records", ["run_id", "classification", "ordinal"], unique=False
    )


def downgrade() -> None:
    op.drop_table("ingestion_records")
    op.drop_table("ingestion_quality_reports")
    op.drop_table("ingestion_batches")
    op.drop_table("ingestion_runs")
