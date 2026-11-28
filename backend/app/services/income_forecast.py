"""Bounded weekly forecasts evaluated on three chronological holdouts."""

from datetime import date, timedelta
from functools import lru_cache
from threading import Lock

import numpy as np

from app.schemas.forecast import ForecastPoint, ForecastScore, IncomeForecastData

MODELS = ("last_value", "recent_mean", "linear", "ets", "arima", "prophet")
FORECAST_LOCK = Lock()


def weekly_history(rows: list[tuple[date, int]], today: date) -> tuple[tuple[date, int], ...]:
    end = today - timedelta(days=today.weekday())
    valid = [(day, amount) for day, amount in rows if day < end]
    if not valid:
        return ()
    first = min(day for day, _ in valid)
    # Omit the initial partial week; absence before the first payment is unknown.
    start = first - timedelta(days=first.weekday()) + timedelta(weeks=1)
    start = max(start, end - timedelta(weeks=104))
    totals = {}
    for day, amount in valid:
        week = day - timedelta(days=day.weekday())
        totals[week] = totals.get(week, 0) + int(amount)
    result = []
    while start < end:
        result.append((start, totals.get(start, 0)))
        start += timedelta(weeks=1)
    return tuple(result)


def predict(model: str, dates: list[date], values: np.ndarray, horizon: int) -> np.ndarray:
    if model == "last_value":
        result = np.repeat(values[-1], horizon)
    elif model == "recent_mean":
        result = np.repeat(np.mean(values[-4:]), horizon)
    elif model == "linear":
        slope, intercept = np.polyfit(np.arange(len(values)), values, 1)
        result = intercept + slope * np.arange(len(values), len(values) + horizon)
    elif model == "ets":
        from statsmodels.tsa.holtwinters import ExponentialSmoothing
        result = ExponentialSmoothing(
            values, trend="add", damped_trend=True, initialization_method="estimated"
        ).fit().forecast(horizon)
    elif model == "arima":
        from statsmodels.tsa.arima.model import ARIMA
        result = ARIMA(values, order=(1, 1, 0)).fit().forecast(horizon)
    elif model == "prophet":
        import pandas as pd
        from prophet import Prophet
        frame = pd.DataFrame({"ds": pd.to_datetime(dates), "y": values})
        fitted = Prophet(
            yearly_seasonality=False, weekly_seasonality=False, daily_seasonality=False,
            uncertainty_samples=0, n_changepoints=5,
        ).fit(frame)
        future = pd.DataFrame({"ds": pd.to_datetime([
            dates[-1] + timedelta(weeks=index + 1) for index in range(horizon)
        ])})
        result = fitted.predict(future)["yhat"].to_numpy()
    else:
        raise ValueError("Modelo desconocido")
    result = np.asarray(result, dtype=float)
    if len(result) != horizon or not np.isfinite(result).all():
        raise ValueError("Pronóstico inválido")
    return np.maximum(0, result)


@lru_cache(maxsize=8)
def compare_forecasts(history: tuple[tuple[date, int], ...], label: str) -> IncomeForecastData:
    data = IncomeForecastData(
        status="insufficient_history",
        message="Se necesitan 30 semanas completas y 8 con cobros para comparar modelos.",
        data_label=label,
        history=[ForecastPoint(date=day, amount_minor=value) for day, value in history],
    )
    if len(history) < 30 or sum(value > 0 for _, value in history) < 8:
        return data
    dates = [day for day, _ in history]
    # Fit in soles for numerical stability; the contract remains integer céntimos.
    values = np.array([value / 100 for _, value in history])
    scores = []
    for model in MODELS:
        errors = []
        try:
            for cutoff in (len(values) - 12, len(values) - 8, len(values) - 4):
                prediction = predict(model, dates[:cutoff], values[:cutoff], 4)
                errors.extend(np.abs(prediction - values[cutoff:cutoff + 4]))
            scores.append(ForecastScore(
                model=model, status="evaluated", mae_minor=round(float(np.mean(errors)) * 100)
            ))
        except Exception:
            # Unavailable dependencies and unstable fits never masquerade as results.
            scores.append(ForecastScore(model=model, status="unavailable"))
    valid = [score for score in scores if score.mae_minor is not None]
    future_by_model = {}
    for score in valid:
        try:
            future_by_model[score.model] = predict(score.model, dates, values, 4)
        except Exception:
            # Keep historical scores separate from models that cannot forecast this history.
            continue
    available = [score for score in valid if score.model in future_by_model]
    baseline = min(
        (score for score in available if score.model in {"last_value", "recent_mean"}),
        key=lambda score: score.mae_minor,
    )
    winner = min(available, key=lambda score: score.mae_minor)
    improved = baseline.mae_minor > 0 and winner.mae_minor <= baseline.mae_minor * 0.95
    selected = winner if improved else baseline
    data.status = "validated" if improved else "baseline"
    data.message = (
        "El modelo reduce el error histórico al menos un 5% frente a la referencia."
        if improved else "Se conserva la referencia: la mejora histórica no alcanza el 5%."
    )
    data.selected_model = selected.model
    data.best_model = winner.model
    data.validation_folds = 3
    data.scores = scores
    data.forecasts = {
        model: [ForecastPoint(
            date=dates[-1] + timedelta(weeks=index + 1),
            amount_minor=round(float(value) * 100),
        ) for index, value in enumerate(future)]
        for model, future in future_by_model.items()
    }
    data.forecast = data.forecasts[selected.model]
    return data
