"""Create financial events and separate outcome revisions."""

from alembic import op
from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    func,
)

revision = "p2_initial"
down_revision = None


def upgrade() -> None:
    op.create_table(
        "transactions",
        Column("event_id", String, primary_key=True),
        Column("account_id", String, nullable=False),
        Column("merchant_id", String, nullable=False),
        Column("category", String, nullable=False),
        Column("currency", String, nullable=False),
        Column("channel", String, nullable=False),
        Column("schema_version", Integer, nullable=False),
        Column("amount_minor", BigInteger, nullable=False),
        Column("event_at", DateTime(timezone=True), nullable=False),
        Column("arrival_at", DateTime(timezone=True), nullable=False),
        Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
        CheckConstraint("amount_minor > 0", name="ck_amount"),
        CheckConstraint("currency = 'INR'", name="ck_currency"),
        CheckConstraint("channel IN ('web','mobile','pos')", name="ck_channel"),
        CheckConstraint("category IN ('food','travel','retail','utilities')", name="ck_category"),
        CheckConstraint("arrival_at >= event_at", name="ck_arrival"),
        CheckConstraint("schema_version = 1", name="ck_version"),
        CheckConstraint("event_id ~ '^[a-zA-Z0-9_-]{1,64}$'", name="ck_event"),
        CheckConstraint("account_id ~ '^a[0-9]{1,10}$'", name="ck_account"),
        CheckConstraint("merchant_id ~ '^m[0-9]{1,10}$'", name="ck_merchant"),
    )
    op.create_index("ix_account_time", "transactions", ["account_id", "event_at"])
    op.create_index("ix_merchant_time", "transactions", ["merchant_id", "event_at"])
    op.create_index("ix_arrival", "transactions", ["arrival_at"])
    op.create_table(
        "outcomes",
        Column("event_id", String, ForeignKey("transactions.event_id"), primary_key=True),
        Column("revision", Integer, primary_key=True),
        Column("fraud", Boolean, nullable=False),
        Column("source", String, nullable=False),
        Column("observed_at", DateTime(timezone=True), nullable=False),
        Column("available_at", DateTime(timezone=True), nullable=False),
        CheckConstraint("revision > 0", name="ck_revision"),
        CheckConstraint("source IN ('review','synthetic')", name="ck_source"),
        CheckConstraint("available_at >= observed_at", name="ck_availability"),
    )
    op.create_index("ix_availability", "outcomes", ["available_at"])


def downgrade() -> None:
    op.drop_table("outcomes")
    op.drop_table("transactions")
