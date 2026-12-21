"""Reference evapotranspiration (ET0) following FAO Irrigation & Drainage Paper 56.

Implements the FAO Penman-Monteith equation when radiation / humidity / wind
data are available, and the Hargreaves temperature method as a documented
fallback for stations that only record temperature (common for small farms).
All functions are pure standard-library maths so they are easy to audit.
"""
from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class WeatherDay:
    """One day of weather. Temperatures in °C, rain/radiation as noted."""

    tmin_c: float
    tmax_c: float
    rain_mm: float = 0.0
    humidity_pct: float | None = None      # mean relative humidity, %
    wind_ms: float | None = None           # wind speed at 2 m, m/s
    solar_mj_m2: float | None = None       # incoming solar radiation Rs, MJ/m2/day
    day_of_year: int = 172

    def __post_init__(self) -> None:
        if self.tmax_c < self.tmin_c:
            raise ValueError("tmax_c must be >= tmin_c")
        if self.rain_mm < 0:
            raise ValueError("rain_mm must be >= 0")
        if self.humidity_pct is not None and not 0 <= self.humidity_pct <= 100:
            raise ValueError("humidity_pct must be within 0..100")
        if self.wind_ms is not None and self.wind_ms < 0:
            raise ValueError("wind_ms must be >= 0")
        if self.solar_mj_m2 is not None and self.solar_mj_m2 < 0:
            raise ValueError("solar_mj_m2 must be >= 0")
        if not 1 <= self.day_of_year <= 366:
            raise ValueError("day_of_year must be within 1..366")

    @property
    def tmean_c(self) -> float:
        return (self.tmin_c + self.tmax_c) / 2.0


def saturation_vapour_pressure(temp_c: float) -> float:
    """Saturation vapour pressure e°(T) in kPa (FAO-56 eq. 11)."""
    return 0.6108 * math.exp((17.27 * temp_c) / (temp_c + 237.3))


def slope_vapour_pressure_curve(temp_c: float) -> float:
    """Slope Δ of the saturation vapour pressure curve, kPa/°C (FAO-56 eq. 13)."""
    return (4098.0 * saturation_vapour_pressure(temp_c)) / (temp_c + 237.3) ** 2


def atmospheric_pressure_kpa(elevation_m: float) -> float:
    """Atmospheric pressure at elevation z in metres (FAO-56 eq. 7)."""
    if elevation_m < -500 or elevation_m > 9000:
        raise ValueError("elevation_m out of supported range")
    return 101.3 * ((293.0 - 0.0065 * elevation_m) / 293.0) ** 5.26


def psychrometric_constant_kpa_per_c(elevation_m: float) -> float:
    """Psychrometric constant γ (FAO-56 eq. 8)."""
    return 0.000665 * atmospheric_pressure_kpa(elevation_m)


def extraterrestrial_radiation_mj(latitude_deg: float, day_of_year: int) -> float:
    """Extraterrestrial radiation Ra, MJ/m2/day (FAO-56 eq. 21-24)."""
    if not -66.5 <= latitude_deg <= 66.5:
        raise ValueError("latitude_deg must be within -66.5..66.5")
    phi = math.radians(latitude_deg)
    dr = 1.0 + 0.033 * math.cos(2.0 * math.pi * day_of_year / 365.0)
    decl = 0.409 * math.sin(2.0 * math.pi * day_of_year / 365.0 - 1.39)
    cos_ws = max(-1.0, min(1.0, -math.tan(phi) * math.tan(decl)))
    ws = math.acos(cos_ws)  # sunset hour angle
    ra = (24.0 * 60.0 / math.pi) * 0.0820 * dr * (
        ws * math.sin(phi) * math.sin(decl)
        + math.cos(phi) * math.cos(decl) * math.sin(ws)
    )
    return max(0.0, ra)


def clear_sky_radiation_mj(latitude_deg: float, day_of_year: int, elevation_m: float) -> float:
    """Clear-sky solar radiation Rso (FAO-56 eq. 37)."""
    return (0.75 + 2e-5 * elevation_m) * extraterrestrial_radiation_mj(latitude_deg, day_of_year)


def net_radiation_mj(day: WeatherDay, latitude_deg: float, elevation_m: float) -> float:
    """Net radiation Rn = Rns - Rnl (FAO-56 eq. 38-40). Requires solar data."""
    if day.solar_mj_m2 is None:
        raise ValueError("solar_mj_m2 is required for net radiation")
    rs = day.solar_mj_m2
    rns = (1.0 - 0.23) * rs  # albedo 0.23 for the reference grass surface
    rso = clear_sky_radiation_mj(latitude_deg, day.day_of_year, elevation_m)
    ratio = min(1.0, rs / rso) if rso > 0 else 0.0
    ea = _actual_vapour_pressure(day)
    tmax_k4 = (day.tmax_c + 273.16) ** 4
    tmin_k4 = (day.tmin_c + 273.16) ** 4
    rnl = (
        4.903e-9
        * ((tmax_k4 + tmin_k4) / 2.0)
        * (0.34 - 0.14 * math.sqrt(max(0.0, ea)))
        * (1.35 * ratio - 0.35)
    )
    return rns - max(0.0, rnl)


def _actual_vapour_pressure(day: WeatherDay) -> float:
    """Actual vapour pressure ea, kPa, from mean RH (FAO-56 eq. 17 variant).

    When humidity is missing, ea is estimated from tmin (dewpoint ≈ tmin),
    the standard FAO-56 assumption for arid/semi-arid stations.
    """
    es = (saturation_vapour_pressure(day.tmax_c) + saturation_vapour_pressure(day.tmin_c)) / 2.0
    if day.humidity_pct is None:
        return saturation_vapour_pressure(day.tmin_c)
    return es * day.humidity_pct / 100.0


def penman_monteith_et0(day: WeatherDay, latitude_deg: float = 29.4, elevation_m: float = 120.0) -> float:
    """FAO Penman-Monteith ET0 in mm/day (FAO-56 eq. 6), daily time step (G = 0)."""
    if day.solar_mj_m2 is None:
        raise ValueError("solar_mj_m2 is required for Penman-Monteith; use Hargreaves fallback")
    tmean = day.tmean_c
    delta = slope_vapour_pressure_curve(tmean)
    gamma = psychrometric_constant_kpa_per_c(elevation_m)
    rn = net_radiation_mj(day, latitude_deg, elevation_m)
    es = (saturation_vapour_pressure(day.tmax_c) + saturation_vapour_pressure(day.tmin_c)) / 2.0
    ea = _actual_vapour_pressure(day)
    u2 = day.wind_ms if day.wind_ms is not None else 2.0  # FAO-56 default when missing
    numerator = 0.408 * delta * rn + gamma * (900.0 / (tmean + 273.0)) * u2 * max(0.0, es - ea)
    denominator = delta + gamma * (1.0 + 0.34 * u2)
    return max(0.0, numerator / denominator)


def hargreaves_et0(day: WeatherDay, latitude_deg: float = 29.4) -> float:
    """Hargreaves ET0 in mm/day (FAO-56 eq. 52), temperature-only fallback."""
    ra_mm = extraterrestrial_radiation_mj(latitude_deg, day.day_of_year) / 2.45  # MJ -> mm
    et0 = 0.0023 * (day.tmean_c + 17.8) * math.sqrt(max(0.0, day.tmax_c - day.tmin_c)) * ra_mm
    return max(0.0, et0)


def reference_et0(day: WeatherDay, latitude_deg: float = 29.4, elevation_m: float = 120.0) -> tuple[float, str]:
    """Return (ET0 mm/day, method used). Penman-Monteith if solar data exists."""
    if day.solar_mj_m2 is not None:
        return penman_monteith_et0(day, latitude_deg, elevation_m), "penman-monteith"
    return hargreaves_et0(day, latitude_deg), "hargreaves"
