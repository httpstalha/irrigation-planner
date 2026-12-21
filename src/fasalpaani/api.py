"""FastAPI application. Run: uvicorn fasalpaani.api:app --reload"""
from __future__ import annotations

from fastapi import FastAPI, HTTPException

from . import __version__
from .et0 import WeatherDay
from .planner import FieldInput
from .schemas import CompareRequest, PlanRequest
from .service import catalogue, compare_with_baseline, make_plan

app = FastAPI(
    title="FasalPaani Irrigation Planner",
    version=__version__,
    description="FAO-56 soil-water-balance irrigation scheduling: when to irrigate, "
                "how much water, pump hours and PKR cost.",
)


def _to_inputs(req: PlanRequest) -> tuple[FieldInput, list[WeatherDay]]:
    field_input = FieldInput(
        crop=req.crop, soil=req.soil, area_acres=req.area_acres,
        day_after_sowing=req.day_after_sowing,
        initial_depletion_mm=req.initial_depletion_mm, method=req.method,
        pump_litres_per_hour=req.pump_litres_per_hour,
        diesel_price_pkr_per_litre=req.diesel_price_pkr_per_litre,
        pump_diesel_litres_per_hour=req.pump_diesel_litres_per_hour,
        latitude_deg=req.latitude_deg, elevation_m=req.elevation_m,
    )
    weather = [WeatherDay(**d.model_dump()) for d in req.weather]
    return field_input, weather


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.get("/catalogue")
def get_catalogue() -> dict:
    return catalogue()


@app.post("/plan")
def plan(req: PlanRequest) -> dict:
    try:
        field_input, weather = _to_inputs(req)
        return make_plan(field_input, weather)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/compare")
def compare(req: CompareRequest) -> dict:
    try:
        field_input, weather = _to_inputs(req)
        return compare_with_baseline(field_input, weather, req.baseline_interval_days, req.baseline_depth_mm)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
