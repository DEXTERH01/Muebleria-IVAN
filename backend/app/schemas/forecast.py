from datetime import date

from app.schemas.common import ApiModel


class ForecastPoint(ApiModel):
    date: date
    amount_minor: int


class ForecastScore(ApiModel):
    model: str
    status: str
    mae_minor: int | None = None


class IncomeForecastData(ApiModel):
    status: str
    message: str
    data_label: str
    selected_model: str | None = None
    best_model: str | None = None
    history: list[ForecastPoint]
    forecast: list[ForecastPoint] = []
    forecasts: dict[str, list[ForecastPoint]] = {}
    scores: list[ForecastScore] = []
    horizon_weeks: int = 4
    validation_folds: int = 0


class IncomeForecastResponse(ApiModel):
    data: IncomeForecastData
