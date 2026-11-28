from datetime import date, timedelta
from unittest.mock import MagicMock
from uuid import uuid4

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql

from app.api.v1.analytics import income_history_query, router
from app.core.config import Settings, get_settings
from app.core.database import get_session
from app.core.security import CurrentUser, get_current_user
from app.services import income_forecast as service


def history(count=36):
    return tuple((date(2025, 1, 6) + timedelta(weeks=i), 10000 + i * 1000)
                 for i in range(count))


def test_complete_weeks_zero_fill_and_exclude_future():
    rows = [(date(2026, 10, 7), 500), (date(2026, 10, 12), 100),
            (date(2026, 10, 13), 200), (date(2026, 11, 1), 900)]
    assert service.weekly_history(rows, date(2026, 10, 28)) == (
        (date(2026, 10, 12), 300), (date(2026, 10, 19), 0))


def test_insufficient_history_never_fabricates_forecast():
    result = service.compare_forecasts(history(8), "Prueba")
    assert result.status == "insufficient_history"
    assert result.forecast == result.scores == []
    assert result.validation_folds == 0


@pytest.mark.parametrize("model", service.MODELS)
def test_each_real_model_produces_finite_nonnegative_predictions(model):
    records = history()
    predicted = service.predict(model, [day for day, _ in records],
                                np.array([value / 100 for _, value in records]), 4)
    assert len(predicted) == 4
    assert np.isfinite(predicted).all()
    assert (predicted >= 0).all()


def test_chronological_validation_and_baseline_fallback(monkeypatch):
    seen = []

    def predict(model, dates, values, horizon):
        seen.append((len(values), dates[-1]))
        if model == "prophet":
            raise RuntimeError("unavailable")
        return np.repeat(values[-1], horizon)

    monkeypatch.setattr(service, "predict", predict)
    service.compare_forecasts.cache_clear()
    result = service.compare_forecasts(history(), "Prueba")
    assert result.selected_model == "last_value"
    assert result.status == "baseline"
    assert result.validation_folds == 3
    assert {length for length, _ in seen} == {24, 28, 32, 36}
    assert all(day == history()[length - 1][0] for length, day in seen)
    assert result.scores[-1].mae_minor is None
    assert result.forecast[0].date == history()[-1][0] + timedelta(weeks=1)
    service.compare_forecasts.cache_clear()


def test_better_linear_model_is_selected(monkeypatch):
    monkeypatch.setattr(service, "MODELS", ("last_value", "recent_mean", "linear"))
    service.compare_forecasts.cache_clear()
    result = service.compare_forecasts(history(), "Prueba")
    assert result.selected_model == "linear"
    assert result.status == "validated"
    assert result.scores[-1].mae_minor == 0
    assert result.forecast[0].amount_minor == 46000
    assert result.best_model == "linear"
    assert result.forecasts["linear"] == result.forecast
    service.compare_forecasts.cache_clear()


def test_forecasts_include_each_available_model_prediction(monkeypatch):
    def predict(model, dates, values, horizon):
        if model == "linear":
            return values[-1] + np.arange(1, horizon + 1) * 25
        return np.repeat(np.mean(values[-4:]), horizon)

    monkeypatch.setattr(service, "MODELS", ("recent_mean", "linear"))
    monkeypatch.setattr(service, "predict", predict)
    service.compare_forecasts.cache_clear()
    result = service.compare_forecasts(history(), "Prueba")
    assert set(result.forecasts) == {"recent_mean", "linear"}
    assert len({point.amount_minor for point in result.forecasts["recent_mean"]}) == 1
    assert len({point.amount_minor for point in result.forecasts["linear"]}) == 4
    service.compare_forecasts.cache_clear()


@pytest.mark.parametrize("role,code", [("admin", 200), ("operator", 403), ("customer", 403)])
def test_endpoint_permissions_and_empty_data(role, code):
    app = FastAPI()
    app.include_router(router)
    session = MagicMock()
    session.execute.return_value.all.return_value = []
    app.dependency_overrides[get_current_user] = lambda: CurrentUser(
        user_id=uuid4(), role=role, full_name="Prueba")
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_settings] = lambda: Settings(_env_file=None, environment="demo")
    response = TestClient(app).get("/analytics/income-forecast")
    assert response.status_code == code
    if code == 200:
        assert response.json()["data"]["dataLabel"] == "Datos de demostración"
        assert response.json()["data"]["forecast"] == []
    else:
        session.execute.assert_not_called()


def test_income_query_excludes_voids_reversals_and_other_currency():
    sql = str(income_history_query().compile(dialect=postgresql.dialect(),
                                           compile_kwargs={"literal_binds": True}))
    assert "status = 'recorded'" in sql
    assert "reverses_payment_id IS NULL" in sql
    assert "currency = 'PEN'" in sql
    assert "timezone('UTC'" in sql
