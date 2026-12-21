"""Service layer shared by API, CLI and dashboard."""
from __future__ import annotations

from .crops import CROPS, SOILS
from .et0 import WeatherDay
from .forecast import extend_weather
from .planner import METHOD_EFFICIENCY, FieldInput, fixed_schedule_baseline, plan_irrigation


def catalogue() -> dict:
    return {
        "crops": sorted(CROPS),
        "soils": sorted(SOILS),
        "methods": {k: v for k, v in sorted(METHOD_EFFICIENCY.items())},
    }


def make_plan(field_input: FieldInput, weather: list[WeatherDay], forecast_days: int = 0) -> dict:
    """Plan over observed weather, optionally extended with a damped-trend outlook."""
    horizon = list(weather)
    if forecast_days > 0:
        horizon = horizon + extend_weather(weather, forecast_days)
    result = plan_irrigation(field_input, horizon).as_dict()
    result["forecast_days_added"] = forecast_days
    return result


def compare_with_baseline(
    field_input: FieldInput,
    weather: list[WeatherDay],
    baseline_interval_days: int = 10,
    baseline_depth_mm: float = 75.0,
) -> dict:
    plan = plan_irrigation(field_input, weather)
    baseline = fixed_schedule_baseline(field_input, weather, baseline_interval_days, baseline_depth_mm)
    saved_mm = baseline["total_gross_mm"] - plan.total_gross_mm
    saved_pct = (saved_mm / baseline["total_gross_mm"] * 100.0) if baseline["total_gross_mm"] else 0.0
    return {
        "plan": plan.as_dict(),
        "fixed_schedule_baseline": baseline,
        "water_saved_mm": round(saved_mm, 2),
        "water_saved_pct": round(saved_pct, 2),
        "cost_saved_pkr": round(baseline["total_cost_pkr"] - plan.total_cost_pkr, 2),
        "note": "Baseline = fixed-interval application regardless of soil moisture or rain.",
    }
