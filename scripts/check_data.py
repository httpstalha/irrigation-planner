"""Validate a weather CSV before planning: python scripts/check_data.py data/sample_weather.csv"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fasalpaani.data import load_weather_csv  # noqa: E402
from fasalpaani.et0 import reference_et0  # noqa: E402


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("usage: check_data.py <weather.csv>", file=sys.stderr)
        return 2
    days = load_weather_csv(argv[1])
    et0_values = [reference_et0(d)[0] for d in days]
    print(f"{len(days)} days OK | ET0 avg {sum(et0_values)/len(et0_values):.2f} mm/day "
          f"| total rain {sum(d.rain_mm for d in days):.1f} mm")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
