"""Pydantic request/response schemas for the API."""
from __future__ import annotations

from pydantic import BaseModel, Field


class WeatherDayIn(BaseModel):
    tmin_c: float
    tmax_c: float
    rain_mm: float = 0.0
    humidity_pct: float | None = None
    wind_ms: float | None = None
    solar_mj_m2: float | None = None
    day_of_year: int = 172


class PlanRequest(BaseModel):
    crop: str = Field(examples=["wheat"])
    soil: str = Field(examples=["loam"])
    area_acres: float = Field(gt=0, examples=[5.0])
    day_after_sowing: int = Field(ge=0, examples=[45])
    initial_depletion_mm: float = Field(default=0.0, ge=0)
    method: str = "furrow"
    pump_litres_per_hour: float = Field(default=30000.0, gt=0)
    diesel_price_pkr_per_litre: float = Field(default=280.0, gt=0)
    pump_diesel_litres_per_hour: float = Field(default=2.5, gt=0)
    latitude_deg: float = 29.4
    elevation_m: float = 120.0
    weather: list[WeatherDayIn] = Field(min_length=1)


class CompareRequest(PlanRequest):
    baseline_interval_days: int = Field(default=10, gt=0)
    baseline_depth_mm: float = Field(default=75.0, gt=0)
