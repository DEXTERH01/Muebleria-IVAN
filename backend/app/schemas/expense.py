"""Pydantic schemas for the auditable expense ledger."""

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator

from app.schemas.common import ApiModel

ExpenseCategory = Literal[
    "materials", "labor", "rent_services", "delivery", "maintenance", "other"
]
ExpenseMethod = Literal["cash", "bank_transfer", "card", "other"]


class ExpenseCreate(ApiModel):
    amount_minor: int = Field(gt=0)
    category: ExpenseCategory
    description: str = Field(min_length=1, max_length=500)
    payment_date: date
    method: ExpenseMethod | None = None
    reference: str | None = Field(default=None, max_length=200)

    @field_validator("description")
    @classmethod
    def nonblank_description(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("La descripción no puede estar vacía.")
        return normalized

    @field_validator("reference")
    @classmethod
    def normalize_reference(cls, value: str | None) -> str | None:
        normalized = value.strip() if value else None
        return normalized or None


class ExpenseVoidRequest(ApiModel):
    reason: str = Field(min_length=5, max_length=500)


class ExpenseOut(ApiModel):
    id: UUID
    category: ExpenseCategory
    description: str
    amount_minor: int
    currency: Literal["PEN"]
    payment_date: date
    method: ExpenseMethod | None
    reference: str | None
    status: Literal["recorded", "voided"]
    reverses_expense_id: UUID | None
    created_at: datetime | None = None


class ExpenseResponse(ApiModel):
    data: ExpenseOut


class ExpenseListResponse(ApiModel):
    data: list[ExpenseOut]
    total: int
    page: int
    page_size: int = Field(alias="pageSize")
