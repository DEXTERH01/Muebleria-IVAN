"""API schemas for calculated financial summaries."""

from datetime import date
from typing import Literal

from app.schemas.common import ApiModel


class IncomeMethodTotal(ApiModel):
    method: Literal["cash", "bank_transfer", "card", "other"]
    amount_minor: int
    count: int


class ExpenseCategoryTotal(ApiModel):
    category: Literal[
        "materials", "labor", "rent_services", "delivery", "maintenance", "other"
    ]
    amount_minor: int
    count: int


class IncomeDailyPoint(ApiModel):
    date: date
    collected_minor: int
    expenses_minor: int
    net_cash_minor: int


class IncomeSummaryData(ApiModel):
    start_date: date
    end_date: date
    collected_minor: int
    expenses_minor: int
    net_cash_minor: int
    payment_count: int
    expense_count: int
    payments_by_method: list[IncomeMethodTotal]
    expenses_by_category: list[ExpenseCategoryTotal]
    daily: list[IncomeDailyPoint]
    data_label: str


class IncomeSummaryResponse(ApiModel):
    data: IncomeSummaryData


class OrderCategoryCount(ApiModel):
    category: str
    order_count: int


class OrderCategoryResponse(ApiModel):
    data: list[OrderCategoryCount]
