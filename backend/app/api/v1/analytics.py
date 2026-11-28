"""Income forecasting and reserved endpoints for future analytics services."""

from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy import Date, cast, func, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_session
from app.core.security import require_roles
from app.models.payment import Payment
from app.schemas.forecast import IncomeForecastResponse
from app.services.income_forecast import FORECAST_LOCK, compare_forecasts, weekly_history

router = APIRouter(tags=["analytics"])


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
