import pytest

from fasalpaani.et0 import WeatherDay
from fasalpaani.planner import (
    FieldInput,
    depth_to_pump_hours,
    fixed_schedule_baseline,
    plan_irrigation,
)


def test_plan_runs_and_reports_totals(wheat_field, mild_weather):
    plan = plan_irrigation(wheat_field, mild_weather)
    assert len(plan.days) == 30
    assert plan.taw_mm > plan.raw_mm > 0
    assert plan.total_etc_mm > 0
    assert plan.advice


def test_irrigation_triggers_when_depletion_reaches_raw(mild_weather):
    field = FieldInput(crop="wheat", soil="loam", area_acres=5, day_after_sowing=45,
                       initial_depletion_mm=90.0)  # RAW for wheat/loam = 88 mm
    plan = plan_irrigation(field, mild_weather)
    assert plan.days[0].irrigate is True
    assert plan.next_irrigation_in_days == 0


def test_no_irrigation_when_soil_is_wet(wheat_field):
    rainy = [WeatherDay(tmin_c=10, tmax_c=20, rain_mm=15, humidity_pct=80,
                        wind_ms=1.0, solar_mj_m2=10, day_of_year=340 + i) for i in range(14)]
    plan = plan_irrigation(wheat_field, rainy)
    assert plan.irrigation_events == 0
    assert plan.next_irrigation_in_days is None
    assert "No irrigation" in plan.advice


def test_depletion_never_exceeds_taw(wheat_field, season_weather):
    plan = plan_irrigation(wheat_field, season_weather)
    assert all(0 <= d.depletion_end_mm <= plan.taw_mm + 1e-9 for d in plan.days)


def test_gross_depth_accounts_for_method_efficiency(mild_weather):
    base = dict(crop="wheat", soil="loam", area_acres=5, day_after_sowing=45,
                initial_depletion_mm=90.0)
    drip = plan_irrigation(FieldInput(method="drip", **base), mild_weather)
    flood = plan_irrigation(FieldInput(method="flood", **base), mild_weather)
    assert drip.days[0].net_depth_mm == pytest.approx(flood.days[0].net_depth_mm)
    assert drip.days[0].gross_depth_mm < flood.days[0].gross_depth_mm


def test_pump_hours_conversion():
    # 10 mm over 1 acre = 40,468.6 litres; at 10,000 L/h -> ~4.05 h
    assert depth_to_pump_hours(10.0, 1.0, 10000.0) == pytest.approx(4.04686, abs=0.001)


def test_cost_scales_with_area(mild_weather):
    base = dict(crop="wheat", soil="loam", day_after_sowing=45, initial_depletion_mm=90.0)
    small = plan_irrigation(FieldInput(area_acres=2, **base), mild_weather)
    big = plan_irrigation(FieldInput(area_acres=10, **base), mild_weather)
    assert big.total_cost_pkr == pytest.approx(small.total_cost_pkr * 5, rel=0.01)


def test_rain_reduces_depletion(wheat_field):
    dry = [WeatherDay(tmin_c=12, tmax_c=26, humidity_pct=55, wind_ms=1.5,
                      solar_mj_m2=17, day_of_year=340 + i) for i in range(10)]
    wet = [WeatherDay(tmin_c=12, tmax_c=26, rain_mm=8, humidity_pct=55, wind_ms=1.5,
                      solar_mj_m2=17, day_of_year=340 + i) for i in range(10)]
    assert (plan_irrigation(wheat_field, wet).days[-1].depletion_end_mm
            < plan_irrigation(wheat_field, dry).days[-1].depletion_end_mm)


def test_initial_depletion_above_taw_rejected(mild_weather):
    field = FieldInput(crop="wheat", soil="sand", area_acres=5, day_after_sowing=45,
                       initial_depletion_mm=500.0)
    with pytest.raises(ValueError):
        plan_irrigation(field, mild_weather)


def test_empty_weather_rejected(wheat_field):
    with pytest.raises(ValueError):
        plan_irrigation(wheat_field, [])


@pytest.mark.parametrize("kwargs", [
    {"crop": "wheat", "soil": "loam", "area_acres": 0, "day_after_sowing": 10},
    {"crop": "wheat", "soil": "loam", "area_acres": 5, "day_after_sowing": -1},
    {"crop": "wheat", "soil": "loam", "area_acres": 5, "day_after_sowing": 10, "method": "bucket"},
    {"crop": "wheat", "soil": "loam", "area_acres": 5, "day_after_sowing": 10, "pump_litres_per_hour": 0},
])
def test_field_input_validation(kwargs):
    with pytest.raises(ValueError):
        FieldInput(**kwargs)


def test_baseline_applies_fixed_depth(wheat_field, season_weather):
    base = fixed_schedule_baseline(wheat_field, season_weather, interval_days=10, depth_mm=75)
    assert base["irrigation_events"] == 8  # days 10,20,...,80 of 90
    assert base["total_gross_mm"] == pytest.approx(600.0)


def test_plan_dict_is_json_friendly(wheat_field, mild_weather):
    import json
    payload = plan_irrigation(wheat_field, mild_weather).as_dict()
    json.dumps(payload)
    assert payload["crop"] == "wheat" and len(payload["days"]) == 30
