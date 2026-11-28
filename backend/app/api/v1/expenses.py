"""Admin-only cash expense ledger with idempotency and audited reversals."""

from datetime import UTC, date, datetime, time
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.core.security import CurrentUser, require_roles
from app.models.audit_log import AuditLog
from app.models.expense import Expense
from app.schemas.expense import (
    ExpenseCreate,
    ExpenseListResponse,
    ExpenseOut,
    ExpenseResponse,
    ExpenseVoidRequest,
)

router = APIRouter(prefix="/expenses", tags=["expenses"])


def _expense_out(expense: Expense) -> ExpenseOut:
    return ExpenseOut(
        id=expense.id,
        category=expense.category,
        description=expense.description,
        amount_minor=expense.amount_minor,
        currency=expense.currency.strip(),
        payment_date=expense.paid_at.date(),
        method=expense.method,
        reference=expense.reference,
        status=expense.status,
        reverses_expense_id=expense.reverses_expense_id,
        created_at=expense.created_at,
    )


def _matches_request(expense: Expense, payload: ExpenseCreate) -> bool:
    return (
        expense.category == payload.category
        and expense.description == payload.description.strip()
        and expense.amount_minor == payload.amount_minor
        and expense.method == payload.method
        and expense.reference == (payload.reference.strip() if payload.reference else None)
        and expense.paid_at.date() == payload.payment_date
        and expense.reverses_expense_id is None
    )


@router.post(
    "",
    response_model=ExpenseResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        status.HTTP_200_OK: {
            "model": ExpenseResponse,
            "description": "Gasto ya registrado",
        }
    },
    summary="Registrar gasto pagado",
)
def create_expense(
    payload: ExpenseCreate,
    response: Response,
    idempotency_key: str = Header(alias="Idempotency-Key", min_length=8, max_length=128),
    user: CurrentUser = Depends(require_roles("admin")),
    session: Session = Depends(get_session),
) -> ExpenseResponse:
    existing = session.scalar(
        select(Expense).where(Expense.idempotency_key == idempotency_key)
    )
    if existing is not None:
        if _matches_request(existing, payload):
            response.status_code = status.HTTP_200_OK
            return ExpenseResponse(data=_expense_out(existing))
        raise HTTPException(status_code=409, detail="La clave ya se usó para otro gasto.")

    reference = payload.reference.strip() if payload.reference else None
    expense = Expense(
        id=uuid4(),
        category=payload.category,
        description=payload.description.strip(),
        amount_minor=payload.amount_minor,
        currency="PEN",
        method=payload.method,
        reference=reference,
        paid_at=datetime.combine(payload.payment_date, time.min, tzinfo=UTC),
        status="recorded",
        actor_user_id=user.user_id,
        idempotency_key=idempotency_key,
    )
    session.add(expense)
    session.add(AuditLog(
        actor_user_id=user.user_id,
        action="expense.recorded",
        entity_type="expense",
        entity_id=expense.id,
        old_values=None,
        new_values={
            "category": expense.category,
            "amountMinor": expense.amount_minor,
            "paymentDate": payload.payment_date.isoformat(),
        },
    ))
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raced = session.scalar(
            select(Expense).where(Expense.idempotency_key == idempotency_key)
        )
        if raced is not None and _matches_request(raced, payload):
            response.status_code = status.HTTP_200_OK
            return ExpenseResponse(data=_expense_out(raced))
        raise HTTPException(status_code=409, detail="No se pudo registrar el gasto.") from exc
    session.refresh(expense)
    return ExpenseResponse(data=_expense_out(expense))


@router.get("", response_model=ExpenseListResponse, summary="Listar gastos")
def list_expenses(
    start_date: date | None = Query(default=None, alias="startDate"),
    end_date: date | None = Query(default=None, alias="endDate"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, alias="pageSize", ge=1, le=100),
    _user: CurrentUser = Depends(require_roles("admin")),
    session: Session = Depends(get_session),
) -> ExpenseListResponse:
    if (start_date is None) != (end_date is None):
        raise HTTPException(status_code=422, detail="Envía ambas fechas del periodo.")
    if start_date and end_date and end_date < start_date:
        raise HTTPException(status_code=422, detail="La fecha final precede a la inicial.")

    query = select(Expense)
    count_query = select(func.count()).select_from(Expense)
    if start_date and end_date:
        start = datetime.combine(start_date, time.min, tzinfo=UTC)
        stop = datetime.combine(date.fromordinal(end_date.toordinal() + 1), time.min, tzinfo=UTC)
        predicate = Expense.paid_at >= start, Expense.paid_at < stop
        query = query.where(*predicate)
        count_query = count_query.where(*predicate)
    total = session.scalar(count_query) or 0
    rows = session.scalars(
        query.order_by(Expense.paid_at.desc(), Expense.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return ExpenseListResponse(
        data=[_expense_out(expense) for expense in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/{expense_id}/void",
    response_model=ExpenseResponse,
    summary="Revertir gasto",
)
def void_expense(
    expense_id: UUID,
    payload: ExpenseVoidRequest,
    user: CurrentUser = Depends(require_roles("admin")),
    session: Session = Depends(get_session),
) -> ExpenseResponse:
    expense = session.scalars(
        select(Expense).where(Expense.id == expense_id).with_for_update()
    ).one_or_none()
    if expense is None:
        raise HTTPException(status_code=404, detail="No se encontró el gasto.")
    if expense.status != "recorded" or expense.reverses_expense_id is not None:
        raise HTTPException(status_code=409, detail="El gasto ya no se puede revertir.")
    prior = session.scalar(
        select(Expense).where(Expense.reverses_expense_id == expense.id)
    )
    if prior is not None:
        raise HTTPException(status_code=409, detail="El gasto ya tiene una reversión.")

    expense.status = "voided"
    reversal = Expense(
        id=uuid4(),
        category=expense.category,
        description=f"Reversión: {expense.description}",
        amount_minor=expense.amount_minor,
        currency=expense.currency,
        method=expense.method,
        paid_at=datetime.now(UTC),
        status="recorded",
        actor_user_id=user.user_id,
        idempotency_key=f"expense-void:{expense.id}:{uuid4()}",
        reverses_expense_id=expense.id,
    )
    session.add(reversal)
    session.add(AuditLog(
        actor_user_id=user.user_id,
        action="expense.voided",
        entity_type="expense",
        entity_id=expense.id,
        old_values={"status": "recorded"},
        new_values={
            "status": "voided",
            "reversalId": str(reversal.id),
            "reason": payload.reason.strip(),
        },
    ))
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise HTTPException(status_code=409, detail="El gasto ya fue revertido.") from exc
    session.refresh(reversal)
    return ExpenseResponse(data=_expense_out(reversal))
