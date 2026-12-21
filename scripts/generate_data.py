"""Regenerate data/sample_weather.csv (deterministic synthetic demo data)."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fasalpaani.data import synthetic_weather, weather_to_csv  # noqa: E402


def main() -> int:
    out = Path(__file__).resolve().parents[1] / "data" / "sample_weather.csv"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(weather_to_csv(synthetic_weather(days=60, seed=42)), encoding="utf-8")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
