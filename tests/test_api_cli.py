import json

import pytest
from fastapi.testclient import TestClient

from fasalpaani.api import app
from fasalpaani.cli import main
from fasalpaani.planner import FieldInput
from fasalpaani.service import catalogue, compare_with_baseline, make_plan

client = TestClient(app)

PAYLOAD = {
    "crop": "wheat", "soil": "loam", "area_acres": 5.0, "day_after_sowing": 45,
    "initial_depletion_mm": 60.0,
    "weather": [
        {"tmin_c": 12, "tmax_c": 26, "humidity_pct": 55, "wind_ms": 1.5,
         "solar_mj_m2": 17, "day_of_year": 340 + i}
        for i in range(21)
    ],
}


def test_health():
    body = client.get("/health").json()
    assert body["status"] == "ok"


def test_catalogue_lists_crops_soils_methods():
    body = client.get("/catalogue").json()
    assert "wheat" in body["crops"] and "loam" in body["soils"] and "drip" in body["methods"]
    assert catalogue()["crops"] == body["crops"]


def test_plan_endpoint():
    resp = client.post("/plan", json=PAYLOAD)
    assert resp.status_code == 200
    body = resp.json()
    assert body["crop"] == "wheat" and len(body["days"]) == 21 and body["advice"]


def test_compare_endpoint():
    resp = client.post("/compare", json=PAYLOAD)
    assert resp.status_code == 200
    body = resp.json()
    assert "water_saved_pct" in body and "fixed_schedule_baseline" in body


def test_plan_unknown_crop_is_422():
    bad = dict(PAYLOAD, crop="quinoa")
    assert client.post("/plan", json=bad).status_code == 422


def test_plan_invalid_area_is_422():
    bad = dict(PAYLOAD, area_acres=-1)
    assert client.post("/plan", json=bad).status_code == 422


def test_service_forecast_extension(mild_weather, wheat_field):
    result = make_plan(wheat_field, mild_weather, forecast_days=7)
    assert len(result["days"]) == 37 and result["forecast_days_added"] == 7


def test_compare_service_numbers_consistent(wheat_field, season_weather):
    result = compare_with_baseline(wheat_field, season_weather)
    assert result["water_saved_mm"] == pytest.approx(
        result["fixed_schedule_baseline"]["total_gross_mm"] - result["plan"]["total_gross_mm"], abs=0.02
    )


def test_cli_plan_summary(capsys):
    assert main(["plan", "--crop", "wheat", "--demo-days", "45"]) == 0
    out = capsys.readouterr().out
    assert "Events:" in out and "PKR" in out


def test_cli_plan_json(capsys):
    assert main(["plan", "--json", "--demo-days", "30"]) == 0
    body = json.loads(capsys.readouterr().out)
    assert body["crop"] == "wheat"


def test_cli_compare(capsys):
    assert main(["plan", "--compare", "--demo-days", "60"]) == 0
    assert "fixed schedule" in capsys.readouterr().out


def test_cli_catalogue(capsys):
    assert main(["catalogue"]) == 0
    assert "cotton" in capsys.readouterr().out


def test_cli_bad_crop_returns_error_code(capsys):
    assert main(["plan", "--crop", "quinoa"]) == 2
    assert "error" in capsys.readouterr().err


def test_cli_weather_csv(tmp_path, capsys):
    csv_file = tmp_path / "weather.csv"
    csv_file.write_text("tmin_c,tmax_c,rain_mm\n10,24,0\n11,25,5\n12,26,0\n", encoding="utf-8")
    assert main(["plan", "--weather-csv", str(csv_file)]) == 0
    assert "Events:" in capsys.readouterr().out
