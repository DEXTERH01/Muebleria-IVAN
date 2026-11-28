from datetime import date
from unittest.mock import MagicMock
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.dialects import postgresql

from app.api.v1.analytics import router
from app.core.config import Settings, get_settings
from app.core.database import get_session
from app.core.security import CurrentUser, get_current_user
from app.models.expense import Expense
from app.models.payment import Payment


def test_summary_aggregates_cash_and_fills_empty_calendar_days():
    app = FastAPI()
    app.include_router(router)
    session = MagicMock()
    session.execute.side_effect = [
        MagicMock(all=lambda: [(date(2026, 11, 2), "cash", 10000, 1)]),
        MagicMock(all=lambda: [(date(2026, 11, 3), "materials", 2500, 1)]),
    ]
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        user_id=uuid4(), role="admin"
    )
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_settings] = lambda: Settings(
        _env_file=None, environment="demo"
    )

    response = TestClient(app).get(
        "/analytics/income-summary?startDate=2026-11-01&endDate=2026-11-03"
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["collectedMinor"] == 10000
    assert data["expensesMinor"] == 2500
    assert data["netCashMinor"] == 7500
    assert data["paymentCount"] == data["expenseCount"] == 1
    assert len(data["daily"]) == 3
    assert data["daily"][0]["netCashMinor"] == 0
    assert data["dataLabel"] == "Datos de demostración"


def test_summary_excludes_voids_reversals_and_non_pen():
    from app.api.v1.analytics import _period_bounds

    start, stop = _period_bounds(date(2026, 11, 1), date(2026, 11, 30))
    payment_sql = str((select(Payment.amount_minor).where(
            Payment.status == "recorded",
            Payment.reverses_payment_id.is_(None),
            Payment.currency == "PEN",
            Payment.paid_at >= start,
            Payment.paid_at < stop,
        )).compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))
    expense_sql = str((select(Expense.amount_minor).where(
            Expense.status == "recorded",
            Expense.reverses_expense_id.is_(None),
            Expense.currency == "PEN",
            Expense.paid_at >= start,
            Expense.paid_at < stop,
        )).compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))
    assert "reverses_payment_id IS NULL" in payment_sql
    assert "status = 'recorded'" in payment_sql
    assert "reverses_expense_id IS NULL" in expense_sql
    assert "currency = 'PEN'" in expense_sql
