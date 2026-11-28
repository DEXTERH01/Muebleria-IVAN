"""SQLAlchemy model for immutable, auditable cash expenses."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, DateTime, ForeignKey, Text, text
from sqlalchemy.dialects.postgresql import CHAR, ENUM
from sqlalchemy.dialects.postgresql import UUID as PgUUID
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.models.base import Base


class Expense(Base):
    """Maps to app.expenses; corrections are linked reversal records."""

    __tablename__ = "expenses"
    __table_args__ = {"schema": "app"}

    id: Mapped[UUID] = mapped_column(
        PgUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    category: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    amount_minor: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(CHAR(3), nullable=False, server_default="'PEN'")
    method: Mapped[str | None] = mapped_column(
        ENUM("cash", "bank_transfer", "card", "other", name="payment_method",
             schema="app", create_type=False),
        nullable=True,
    )
    reference: Mapped[str | None] = mapped_column(Text, nullable=True)
    paid_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(
        ENUM("recorded", "voided", name="payment_status", schema="app", create_type=False),
        nullable=False,
        server_default=text("'recorded'::app.payment_status"),
    )
    actor_user_id: Mapped[UUID | None] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey("app.profiles.user_id", ondelete="SET NULL")
    )
    idempotency_key: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    reverses_expense_id: Mapped[UUID | None] = mapped_column(
        PgUUID(as_uuid=True),
        ForeignKey("app.expenses.id", ondelete="RESTRICT"),
        nullable=True,
        unique=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
