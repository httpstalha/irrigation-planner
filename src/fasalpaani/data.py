"""CSV weather loading/validation and synthetic sample weather generation."""
from __future__ import annotations

import csv
import io
import math
import random
from pathlib import Path

from .et0 import WeatherDay

REQUIRED_COLUMNS = {"tmin_c", "tmax_c"}


def _optional_float(row: dict, key: str) -> float | None:
    raw = (row.get(key) or "").strip()
    return float(raw) if raw else None


def parse_weather_csv(text: str) -> list[WeatherDay]:
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None or not REQUIRED_COLUMNS.issubset({c.strip() for c in reader.fieldnames}):
        raise ValueError(f"weather CSV must contain columns {sorted(REQUIRED_COLUMNS)}")
    days: list[WeatherDay] = []
    for i, row in enumerate(reader, start=2):
        try:
            days.append(
                WeatherDay(
                    tmin_c=float(row["tmin_c"]),
                    tmax_c=float(row["tmax_c"]),
                    rain_mm=float(row.get("rain_mm") or 0.0),
                    humidity_pct=_optional_float(row, "humidity_pct"),
                    wind_ms=_optional_float(row, "wind_ms"),
                    solar_mj_m2=_optional_float(row, "solar_mj_m2"),
                    day_of_year=int(float(row.get("day_of_year") or 172)),
                )
            )
        except (TypeError, ValueError) as exc:
            raise ValueError(f"invalid weather row at line {i}: {exc}") from exc
    if not days:
        raise ValueError("weather CSV contains no data rows")
    return days


def load_weather_csv(path: str | Path) -> list[WeatherDay]:
    return parse_weather_csv(Path(path).read_text(encoding="utf-8"))


def weather_to_csv(days: list[WeatherDay]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["day_of_year", "tmin_c", "tmax_c", "rain_mm", "humidity_pct", "wind_ms", "solar_mj_m2"])
    for d in days:
        writer.writerow([
            d.day_of_year, d.tmin_c, d.tmax_c, d.rain_mm,
            "" if d.humidity_pct is None else d.humidity_pct,
            "" if d.wind_ms is None else d.wind_ms,
            "" if d.solar_mj_m2 is None else d.solar_mj_m2,
        ])
    return buf.getvalue()


def synthetic_weather(days: int = 60, seed: int = 42, start_day_of_year: int = 320) -> list[WeatherDay]:
    """Deterministic synthetic Punjab winter-season weather (for demos/eval only).

    Seasonal temperature curve + noise, occasional rain events. This is NOT
    observed data and must never be presented as a real forecast.
    """
    if days <= 0:
        raise ValueError("days must be > 0")
    rng = random.Random(seed)
    out: list[WeatherDay] = []
    for i in range(days):
        doy = ((start_day_of_year + i - 1) % 366) + 1
        seasonal = math.sin(2 * math.pi * (doy - 100) / 365.0)  # peaks in summer
        tmax = 27.0 + 9.0 * seasonal + rng.uniform(-2.5, 2.5)
        tmin = tmax - rng.uniform(9.0, 14.0)
        rain = round(rng.uniform(4.0, 18.0), 1) if rng.random() < 0.08 else 0.0
        solar = max(8.0, 17.0 + 7.0 * seasonal + rng.uniform(-2.0, 2.0) - (4.0 if rain else 0.0))
        out.append(
            WeatherDay(
                tmin_c=round(tmin, 1), tmax_c=round(tmax, 1), rain_mm=rain,
                humidity_pct=round(min(90.0, max(25.0, 55.0 + rng.uniform(-15, 15) + (20 if rain else 0))), 1),
                wind_ms=round(rng.uniform(0.8, 3.2), 2),
                solar_mj_m2=round(solar, 2),
                day_of_year=doy,
            )
        )
    return out
