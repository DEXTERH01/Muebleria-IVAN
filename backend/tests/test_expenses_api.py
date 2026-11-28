from datetime import UTC, date, datetime
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi import FastAPI, Response
from fastapi.testclient import TestClient

from app.api.v1.expenses import create_expense, list_expenses, router, void_expense
from app.core.database import get_session
from app.core.security import CurrentUser, get_current_user
from app.models.expense import Expense
from app.schemas.expense import ExpenseCreate, ExpenseVoidRequest


def make_expense(**overrides):
    values = {
        "id": uuid4(),
        "category": "materials",
        "description": "Compra de tableros",
        "amount_minor": 12500,
        "currency": "PEN",
        "method": "bank_transfer",
        "reference": "FAC-100",
        "paid_at": datetime(2026, 11, 20, tzinfo=UTC),
        "status": "recorded",
        "actor_user_id": uuid4(),
        "idempotency_key": "expense-key-1",
        "reverses_expense_id": None,
        "created_at": datetime(2026, 11, 20, tzinfo=UTC),
    }
    values.update(overrides)
    return Expense(**values)


def test_create_expense_persists_integer_minor_units_and_audit_log():
    session = MagicMock()
    session.scalar.return_value = None
    user = CurrentUser(user_id=uuid4(), role="admin")
    payload = ExpenseCreate(
        category="materials",
        description="  Compra de tableros  ",
        amountMinor=12500,
        paymentDate=date(2026, 11, 20),
        method="bank_transfer",
        reference=" FAC-100 ",
    )

    result = create_expense(payload, Response(), "expense-key-1", user, session)

    assert result.data.amount_minor == 12500
    assert result.data.description == "Compra de tableros"
    expense = next(item for item in session.add.call_args_list[0].args
                   if isinstance(item, Expense))
    assert expense.paid_at == datetime(2026, 11, 20, tzinfo=UTC)
    assert session.commit.called
    assert session.add.call_count == 2


def test_create_expense_idempotency_returns_same_record():
    session = MagicMock()
    expense = make_expense()
    session.scalar.return_value = expense
    payload = ExpenseCreate(
        category="materials", description="Compra de tableros", amountMinor=12500,
        paymentDate=date(2026, 11, 20), method="bank_transfer", reference="FAC-100",
    )

    result = create_expense(
        payload, Response(), "expense-key-1", CurrentUser(user_id=uuid4(), role="admin"), session
    )

    assert result.data.id == expense.id
    session.commit.assert_not_called()


def test_create_expense_rejects_reused_key_with_different_data():
    from fastapi import HTTPException

    session = MagicMock()
    session.scalar.return_value = make_expense()
    payload = ExpenseCreate(
        category="labor", description="Pago de taller", amountMinor=12500,
        paymentDate=date(2026, 11, 20), method="bank_transfer", reference="FAC-100",
    )
    with pytest.raises(HTTPException) as exc:
        create_expense(
            payload,
            Response(),
            "expense-key-1",
            CurrentUser(user_id=uuid4(), role="admin"),
            session,
        )
    assert exc.value.status_code == 409


def test_list_expenses_filters_inclusive_business_dates():
    session = MagicMock()
    expense = make_expense()
    session.scalar.return_value = 1
    session.scalars.return_value.all.return_value = [expense]
    result = list_expenses(
        date(2026, 11, 1), date(2026, 11, 30), 1, 20,
        CurrentUser(user_id=uuid4(), role="admin"), session,
    )
    assert result.total == 1
    assert result.data[0].payment_date == date(2026, 11, 20)


def test_void_expense_creates_linked_reversal_and_audit_log():
    session = MagicMock()
    original = make_expense()
    session.scalars.return_value.one_or_none.return_value = original
    session.scalar.return_value = None
    user = CurrentUser(user_id=uuid4(), role="admin")

    result = void_expense(
        original.id, ExpenseVoidRequest(reason="  Factura duplicada  "), user, session
    )

    assert original.status == "voided"
    assert result.data.reverses_expense_id == original.id
    reversal = next(item for item in session.add.call_args_list[0].args
                    if isinstance(item, Expense))
    assert reversal.amount_minor == original.amount_minor
    assert reversal.reverses_expense_id == original.id
    assert session.commit.called


@pytest.mark.parametrize("role,expected", [("admin", 200), ("operator", 403), ("customer", 403)])
def test_expense_ledger_is_admin_only(role, expected):
    app = FastAPI()
    app.include_router(router)
    session = MagicMock()
    session.scalar.return_value = 0
    session.scalars.return_value.all.return_value = []
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        user_id=uuid4(), role=role
    )
    app.dependency_overrides[get_session] = lambda: session

    response = TestClient(app).get("/expenses")

    assert response.status_code == expected
    if expected == 403:
        session.scalar.assert_not_called()


def test_expense_create_requires_idempotency_key():
    app = FastAPI()
    app.include_router(router)
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        user_id=uuid4(), role="admin"
    )
    app.dependency_overrides[get_session] = lambda: MagicMock()
    response = TestClient(app).post("/expenses", json={
        "category": "materials", "description": "Tableros", "amountMinor": 1200,
        "paymentDate": "2026-11-20",
    })
    assert response.status_code == 422

\n