import pytest

from fasalpaani.data import parse_weather_csv, synthetic_weather, weather_to_csv
from fasalpaani.et0 import WeatherDay
from fasalpaani.forecast import extend_weather
from fasalpaani.metrics import mean, pct_saved


def test_synthetic_weather_is_deterministic():
    a, b = synthetic_weather(30, seed=3), synthetic_weather(30, seed=3)
    assert a == b


def test_synthetic_weather_valid_ranges():
    for d in synthetic_weather(120, seed=5):
        assert d.tmax_c >= d.tmin_c and d.rain_mm >= 0 and 1 <= d.day_of_year <= 366


def test_csv_round_trip():
    days = synthetic_weather(10, seed=1)
    parsed = parse_weather_csv(weather_to_csv(days))
    assert len(parsed) == 10
    assert parsed[0].tmax_c == days[0].tmax_c


def test_csv_minimal_columns():
    days = parse_weather_csv("tmin_c,tmax_c\n10,24\n11,25\n")
    assert len(days) == 2 and days[0].rain_mm == 0.0 and days[0].solar_mj_m2 is None


def test_csv_missing_columns_rejected():
    with pytest.raises(ValueError):
        parse_weather_csv("temp,rain\n10,2\n")


def test_csv_bad_row_reports_line():
    with pytest.raises(ValueError, match="line 3"):
        parse_weather_csv("tmin_c,tmax_c\n10,24\nxx,25\n")


def test_extend_weather_horizon_and_no_rain_assumed():
    history = synthetic_weather(14, seed=2)
    future = extend_weather(history, 7)
    assert len(future) == 7
    assert all(d.rain_mm == 0.0 and d.tmax_c > d.tmin_c for d in future)


def test_extend_weather_needs_history():
    with pytest.raises(ValueError):
        extend_weather([WeatherDay(tmin_c=10, tmax_c=20)], 5)


def test_metrics_helpers():
    assert pct_saved(200.0, 150.0) == pytest.approx(25.0)
    assert mean([1.0, 2.0, 3.0]) == pytest.approx(2.0)
    with pytest.raises(ValueError):
        pct_saved(0.0, 1.0)
