import pytest

from fasalpaani.et0 import (
    WeatherDay,
    atmospheric_pressure_kpa,
    extraterrestrial_radiation_mj,
    hargreaves_et0,
    penman_monteith_et0,
    psychrometric_constant_kpa_per_c,
    reference_et0,
    saturation_vapour_pressure,
    slope_vapour_pressure_curve,
)


def test_saturation_vapour_pressure_known_value():
    # FAO-56 table: e°(25°C) = 3.17 kPa
    assert saturation_vapour_pressure(25.0) == pytest.approx(3.17, abs=0.02)


@pytest.mark.parametrize("temp", [0, 10, 20, 30, 40])
def test_svp_increases_with_temperature(temp):
    assert saturation_vapour_pressure(temp + 5) > saturation_vapour_pressure(temp)


def test_slope_positive_and_rising():
    assert 0 < slope_vapour_pressure_curve(15) < slope_vapour_pressure_curve(30)


def test_pressure_at_sea_level():
    assert atmospheric_pressure_kpa(0) == pytest.approx(101.3, abs=0.1)


def test_pressure_drops_with_elevation():
    assert atmospheric_pressure_kpa(2000) < atmospheric_pressure_kpa(0)


def test_psychrometric_constant_sea_level():
    assert psychrometric_constant_kpa_per_c(0) == pytest.approx(0.0674, abs=0.001)


def test_extraterrestrial_radiation_summer_higher_than_winter():
    summer = extraterrestrial_radiation_mj(29.4, 172)
    winter = extraterrestrial_radiation_mj(29.4, 355)
    assert summer > winter > 0


def test_penman_monteith_hot_day_reasonable(hot_day):
    et0 = penman_monteith_et0(hot_day)
    assert 4.0 < et0 < 10.0  # typical hot, dry Punjab summer day


def test_penman_monteith_requires_solar():
    with pytest.raises(ValueError):
        penman_monteith_et0(WeatherDay(tmin_c=20, tmax_c=35))


def test_hargreaves_reasonable(hot_day):
    assert 3.0 < hargreaves_et0(hot_day) < 11.0


def test_reference_et0_picks_penman_when_solar_present(hot_day):
    _, method = reference_et0(hot_day)
    assert method == "penman-monteith"


def test_reference_et0_falls_back_to_hargreaves():
    value, method = reference_et0(WeatherDay(tmin_c=20, tmax_c=35, day_of_year=172))
    assert method == "hargreaves" and value > 0


def test_higher_wind_increases_et0(hot_day):
    windy = WeatherDay(tmin_c=22, tmax_c=38, humidity_pct=35, wind_ms=5.0,
                       solar_mj_m2=24.0, day_of_year=172)
    assert penman_monteith_et0(windy) > penman_monteith_et0(hot_day)


def test_higher_humidity_lowers_et0(hot_day):
    humid = WeatherDay(tmin_c=22, tmax_c=38, humidity_pct=85, wind_ms=2.0,
                       solar_mj_m2=24.0, day_of_year=172)
    assert penman_monteith_et0(humid) < penman_monteith_et0(hot_day)


@pytest.mark.parametrize("kwargs", [
    {"tmin_c": 30, "tmax_c": 20},
    {"tmin_c": 10, "tmax_c": 20, "rain_mm": -1},
    {"tmin_c": 10, "tmax_c": 20, "humidity_pct": 140},
    {"tmin_c": 10, "tmax_c": 20, "wind_ms": -2},
    {"tmin_c": 10, "tmax_c": 20, "day_of_year": 400},
])
def test_weather_validation(kwargs):
    with pytest.raises(ValueError):
        WeatherDay(**kwargs)
