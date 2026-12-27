import sqlalchemy as sa
from alembic import op

revision = "p4_lineage"
down_revision = "p3_ingestion"


def upgrade() -> None:
    op.create_table(
        "feature_definitions",
        sa.Column("version", sa.String(length=64), nullable=False),
        sa.Column("schema_digest", sa.String(length=64), nullable=False),
        sa.Column("spec", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("version"),
    )
    op.create_table(
        "dataset_manifests",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("run_id", sa.String(length=64), nullable=False),
        sa.Column("version", sa.String(length=64), nullable=False),
        sa.Column("source", sa.String(length=64), nullable=False),
        sa.Column("plan", sa.JSON(), nullable=False),
        sa.Column("created", sa.DateTime(timezone=True), nullable=False),
        sa.Column("samples", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.CheckConstraint(
            "samples BETWEEN 0 AND 10000 AND status IN ('building','blocked','features_only')",
            name="dataset_status",
        ),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["ingestion_runs.id"],
        ),
        sa.ForeignKeyConstraint(
            ["version"],
            ["feature_definitions.version"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "feature_snapshots",
        sa.Column("dataset_id", sa.String(length=64), nullable=False),
        sa.Column("event_id", sa.String(), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("cutoff", sa.DateTime(timezone=True), nullable=False),
        sa.Column("computed", sa.DateTime(timezone=True), nullable=False),
        sa.Column("digest", sa.String(length=64), nullable=False),
        sa.Column("payload", sa.LargeBinary(), nullable=False),
        sa.CheckConstraint("sequence>=0", name="snapshot_sequence"),
        sa.ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_manifests.id"],
        ),
        sa.ForeignKeyConstraint(
            ["event_id"],
            ["transactions.event_id"],
        ),
        sa.PrimaryKeyConstraint("dataset_id", "event_id"),
    )
    op.create_index(
        "ix_snapshot_cutoff",
        "feature_snapshots",
        ["dataset_id", "cutoff", "sequence"],
        unique=False,
    )
    op.create_table(
        "model_transitions",
        sa.Column("model_id", sa.String(length=64), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("dataset_id", sa.String(length=64), nullable=False),
        sa.Column("experiment", sa.String(length=64), nullable=False),
        sa.Column("artifact", sa.String(length=64), nullable=False),
        sa.Column("state", sa.String(), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=False),
        sa.Column("recorded", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "sequence>0 AND state IN ('TRAINED','EVALUATED','REJECTED','CANDIDATE','APPROVED','DEPLOYED','RETIRED','ROLLED_BACK')",
            name="model_state",
        ),
        sa.ForeignKeyConstraint(
            ["dataset_id"],
            ["dataset_manifests.id"],
        ),
        sa.PrimaryKeyConstraint("model_id", "sequence"),
    )


def downgrade() -> None:
    op.drop_table("model_transitions")
    op.drop_table("feature_snapshots")
    op.drop_table("dataset_manifests")
    op.drop_table("feature_definitions")
