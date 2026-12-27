"""Append-only backend evidence and request journal."""

import sqlalchemy as sa
from alembic import op

revision = "p6_backend"
down_revision = "p4_supervision"


def upgrade() -> None:
    op.create_table(
        "backend_journal",
        sa.Column("sequence", sa.Integer, primary_key=True, autoincrement=False),
        sa.Column("entry", sa.Text, nullable=False),
        sa.Column("digest", sa.String(64), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("backend_journal")
