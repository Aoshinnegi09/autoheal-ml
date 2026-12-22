"""Immutable event history and separately revisioned labels."""

from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Index, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Shared migration metadata."""


class TransactionRow(Base):
    __tablename__ = "transactions"
    event_id: Mapped[str] = mapped_column(primary_key=True)
    account_id: Mapped[str]
    merchant_id: Mapped[str]
    category: Mapped[str]
    amount_minor: Mapped[int] = mapped_column(BigInteger)
    currency: Mapped[str]
    channel: Mapped[str]
    schema_version: Mapped[int]
    event_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    arrival_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (
        CheckConstraint("amount_minor > 0", name="ck_amount"),
        CheckConstraint("currency = 'INR'", name="ck_currency"),
        CheckConstraint("channel IN ('web','mobile','pos')", name="ck_channel"),
        CheckConstraint("category IN ('food','travel','retail','utilities')", name="ck_category"),
        CheckConstraint("arrival_at >= event_at", name="ck_arrival"),
        CheckConstraint("schema_version = 1", name="ck_version"),
        CheckConstraint("event_id ~ '^[a-zA-Z0-9_-]{1,64}$'", name="ck_event"),
        CheckConstraint("account_id ~ '^a[0-9]{1,10}$'", name="ck_account"),
        CheckConstraint("merchant_id ~ '^m[0-9]{1,10}$'", name="ck_merchant"),
        Index("ix_account_time", "account_id", "event_at"),
        Index("ix_merchant_time", "merchant_id", "event_at"),
        Index("ix_arrival", "arrival_at"),
    )


class OutcomeRow(Base):
    __tablename__ = "outcomes"
    event_id: Mapped[str] = mapped_column(ForeignKey("transactions.event_id"), primary_key=True)
    revision: Mapped[int] = mapped_column(primary_key=True)
    fraud: Mapped[bool]
    source: Mapped[str]
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        CheckConstraint("revision > 0", name="ck_revision"),
        CheckConstraint("source IN ('review','synthetic')", name="ck_source"),
        CheckConstraint("available_at >= observed_at", name="ck_availability"),
        Index("ix_availability", "available_at"),
    )
