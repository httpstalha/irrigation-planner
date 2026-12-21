"""Short-horizon weather extension when only recent observations are known.

Uses a damped-trend (Holt-style) extrapolation of temperature and a
persistence assumption for rain, so a farmer with last week's weather can
still get a 14-day irrigation outlook. Clearly labelled as an estimate —
a real forecast feed should replace it when available.
"""
from __future__ import annotations

from .et0 import WeatherDay


def _damped_trend(values: list[float], horizon: int, alpha: float = 0.5, beta: float = 0.2, phi: float = 0.8) -> list[float]:
    if not values:
        raise ValueError("values must not be empty")
    level = values[0]
    trend = (values[-1] - values[0]) / max(1, len(values) - 1)
    for v in values[1:]:
        prev_level = level
        level = alpha * v + (1 - alpha) * (level + phi * trend)
        trend = beta * (level - prev_level) + (1 - beta) * phi * trend
    out, damp = [], 0.0
    for h in range(1, horizon + 1):
        damp += phi ** h
        out.append(level + damp * trend)
    return out


def extend_weather(history: list[WeatherDay], horizon_days: int) -> list[WeatherDay]:
    """Forecast the next `horizon_days` from observed history (no rain assumed)."""
    if len(history) < 2:
        raise ValueError("need at least 2 days of history to extend weather")
    if horizon_days <= 0:
        raise ValueError("horizon_days must be > 0")
    tmin_fc = _damped_trend([d.tmin_c for d in history], horizon_days)
    tmax_fc = _damped_trend([d.tmax_c for d in history], horizon_days)
    last = history[-1]
    out = []
    for i in range(horizon_days):
        tmin, tmax = tmin_fc[i], max(tmax_fc[i], tmin_fc[i] + 1.0)
        out.append(
            WeatherDay(
                tmin_c=round(tmin, 2),
                tmax_c=round(tmax, 2),
                rain_mm=0.0,  # conservative: never plan on rain that is not forecast
                humidity_pct=last.humidity_pct,
                wind_ms=last.wind_ms,
                solar_mj_m2=last.solar_mj_m2,
                day_of_year=((last.day_of_year + i) % 366) + 1,
            )
        )
    return out
