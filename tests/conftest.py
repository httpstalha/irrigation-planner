import pytest

from fasalpaani.data import synthetic_weather
from fasalpaani.et0 import WeatherDay
from fasalpaani.planner import FieldInput


@pytest.fixture
def hot_day() -> WeatherDay:
    return WeatherDay(tmin_c=22.0, tmax_c=38.0, humidity_pct=35.0, wind_ms=2.0,
                      solar_mj_m2=24.0, day_of_year=172)


@pytest.fixture
def mild_weather() -> list[WeatherDay]:
    return [WeatherDay(tmin_c=12.0, tmax_c=26.0, humidity_pct=55.0, wind_ms=1.5,
                       solar_mj_m2=17.0, day_of_year=((339 + i) % 366) + 1) for i in range(30)]


@pytest.fixture
def wheat_field() -> FieldInput:
    return FieldInput(crop="wheat", soil="loam", area_acres=5.0, day_after_sowing=45)


@pytest.fixture
def season_weather() -> list[WeatherDay]:
    return synthetic_weather(days=90, seed=7)
