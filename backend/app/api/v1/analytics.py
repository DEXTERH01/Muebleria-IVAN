"""Income forecasting and reserved endpoints for future analytics services."""

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from sqlalchemy import Date, cast, func, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_session
from app.core.security import require_roles
from app.models.catalog import Product
from app.models.expense import Expense
from app.models.order import Order
from app.models.order_item import OrderItem
from app.models.payment import Payment
from app.schemas.analytics import (
    ExpenseCategoryTotal,
    IncomeDailyPoint,
    IncomeMethodTotal,
    IncomeSummaryData,
    IncomeSummaryResponse,
    OrderCategoryCount,
    OrderCategoryResponse,
)
from app.schemas.forecast import IncomeForecastResponse
from app.services.income_forecast import FORECAST_LOCK, compare_forecasts, weekly_history

router = APIRouter(tags=["analytics"])


def _period_bounds(start_date: date, end_date: date) -> tuple[datetime, datetime]:
    if end_date < start_date:
        raise HTTPException(422, "La fecha final precede a la inicial.")
    return (
        datetime.combine(start_date, time.min, tzinfo=UTC),
        datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=UTC),
    )


@router.get(
    "/analytics/income-summary",
    response_model=IncomeSummaryResponse,
    summary="Consultar ingresos y gastos por periodo",
)
def income_summary(
    start_date: date = Query(alias="startDate"),
    end_date: date = Query(alias="endDate"),
    user=Depends(require_roles("admin")),
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> IncomeSummaryResponse:
    del user
    start, stop = _period_bounds(start_date, end_date)
    payment_day = cast(func.timezone("UTC", Payment.paid_at), Date)
    expense_day = cast(func.timezone("UTC", Expense.paid_at), Date)
    payment_filter = (
        Payment.status == "recorded",
        Payment.reverses_payment_id.is_(None),
        Payment.currency == "PEN",
        Payment.paid_at >= start,
        Payment.paid_at < stop,
    )
    expense_filter = (
        Expense.status == "recorded",
        Expense.reverses_expense_id.is_(None),
        Expense.currency == "PEN",
        Expense.paid_at >= start,
        Expense.paid_at < stop,
    )

    payment_rows = session.execute(
        select(payment_day, Payment.method, func.sum(Payment.amount_minor), func.count())
        .where(*payment_filter)
        .group_by(payment_day, Payment.method)
        .order_by(payment_day, Payment.method)
    ).all()
    expense_rows = session.execute(
        select(expense_day, Expense.category, func.sum(Expense.amount_minor), func.count())
        .where(*expense_filter)
        .group_by(expense_day, Expense.category)
        .order_by(expense_day, Expense.category)
    ).all()

    payment_methods: dict[str, list[int]] = {}
    expense_categories: dict[str, list[int]] = {}
    daily: dict[date, list[int]] = {}
    for day, method, amount, count in payment_rows:
        amount_value = int(amount or 0)
        payment_methods.setdefault(method, [0, 0])
        payment_methods[method][0] += amount_value
        payment_methods[method][1] += int(count)
        daily.setdefault(day, [0, 0])[0] += amount_value
    for day, category, amount, count in expense_rows:
        amount_value = int(amount or 0)
        expense_categories.setdefault(category, [0, 0])
        expense_categories[category][0] += amount_value
        expense_categories[category][1] += int(count)
        daily.setdefault(day, [0, 0])[1] += amount_value

    collected = sum(value[0] for value in payment_methods.values())
    expenses = sum(value[0] for value in expense_categories.values())
    day_count = (end_date - start_date).days + 1
    daily_points = [
        IncomeDailyPoint(
            date=start_date + timedelta(days=offset),
            collected_minor=daily.get(start_date + timedelta(days=offset), [0, 0])[0],
            expenses_minor=daily.get(start_date + timedelta(days=offset), [0, 0])[1],
            net_cash_minor=(daily.get(start_date + timedelta(days=offset), [0, 0])[0]
                            - daily.get(start_date + timedelta(days=offset), [0, 0])[1]),
        )
        for offset in range(day_count)
    ]
    label = (
        "Datos de demostración"
        if settings.environment == "demo"
        else "Movimientos registrados; pueden incluir datos de prueba"
    )
    return IncomeSummaryResponse(data=IncomeSummaryData(
        start_date=start_date,
        end_date=end_date,
        collected_minor=collected,
        expenses_minor=expenses,
        net_cash_minor=collected - expenses,
        payment_count=sum(value[1] for value in payment_methods.values()),
        expense_count=sum(value[1] for value in expense_categories.values()),
        payments_by_method=[
            IncomeMethodTotal(method=method, amount_minor=value[0], count=value[1])
            for method, value in sorted(payment_methods.items())
        ],
        expenses_by_category=[
            ExpenseCategoryTotal(category=category, amount_minor=value[0], count=value[1])
            for category, value in sorted(expense_categories.items())
        ],
        daily=daily_points,
        data_label=label,
    ))


def orders_by_category_query():
    return (
        select(Product.category, func.count(func.distinct(Order.id)))
        .select_from(Product)
        .outerjoin(OrderItem, OrderItem.product_id == Product.id)
        .outerjoin(
            Order,
            (Order.id == OrderItem.order_id) & (Order.status != "cancelled"),
        )
        .group_by(Product.category)
        .order_by(Product.category)
    )


def order_category_summary(session: Session) -> OrderCategoryResponse:
    rows = session.execute(orders_by_category_query()).all()
    return OrderCategoryResponse(data=[
        OrderCategoryCount(category=category, order_count=int(count or 0))
        for category, count in rows
    ])


@router.get(
    "/analytics/orders-by-category",
    response_model=OrderCategoryResponse,
    summary="Contar pedidos activos por categoría de producto",
)
def analytics_orders_by_category(
    _user=Depends(require_roles("operator", "admin")),
    session: Session = Depends(get_session),
) -> OrderCategoryResponse:
    return order_category_summary(session)


def income_history_query():
    # Payment dates are persisted at UTC midnight; preserve that business date.
    day = cast(func.timezone("UTC", Payment.paid_at), Date)
    return select(day, func.sum(Payment.amount_minor)).where(
        Payment.status == "recorded",
        Payment.reverses_payment_id.is_(None),
        Payment.currency == "PEN",
    ).group_by(day).order_by(day)


@router.get("/analytics/income-forecast", response_model=IncomeForecastResponse,
            summary="Comparar pronósticos semanales de cobros")
def income_forecast(
    _user=Depends(require_roles("admin")),
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
):
    if not FORECAST_LOCK.acquire(blocking=False):
        raise HTTPException(429, "Hay un cálculo en curso. Reintenta en unos segundos.")
    try:
        rows = session.execute(income_history_query()).all()
        history = weekly_history(rows, datetime.now(ZoneInfo("America/Lima")).date())
        label = ("Datos de demostración" if settings.environment == "demo"
                 else "Cobros registrados; pueden incluir datos de prueba")
        return IncomeForecastResponse(data=compare_forecasts(history, label))
    finally:
        FORECAST_LOCK.release()


_NOT_IMPLEMENTED = JSONResponse(
    status_code=501,
    content={"error": {"code": "NOT_IMPLEMENTED", "message": "Pendiente implementación"}},
)


@router.get("/analytics/overview", summary="Indicadores del dashboard", status_code=501)
def analytics_overview(
    _user=Depends(require_roles("operator", "admin")),
):
    """Return real-time KPIs from PostgreSQL.

    Includes: active orders by status, revenue this month, overdue orders,
    top products, average production days, payment recovery rate.
    All values computed from app schema — no hardcoded numbers.
    """
    return _NOT_IMPLEMENTED


@router.get("/analytics/ml/models", summary="Versiones y métricas de modelos ML", status_code=501)
def ml_model_list(
    _user=Depends(require_roles("admin")),
):
    """Return all model versions with their metrics and activation status.

    Metrics are stored in app.model_versions.metrics (JSON) — never hardcoded.
    """
    return _NOT_IMPLEMENTED
