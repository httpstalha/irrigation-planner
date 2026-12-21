"""Offline synthetic evaluation: planned vs fixed-schedule irrigation.

Runs the planner across crops/soils/methods on deterministic synthetic
weather and reports water/cost savings and stress days. Synthetic data only —
this checks the scheduling logic behaves sensibly, it is not a field trial.
Writes eval/results.json and exits non-zero if sanity checks fail.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fasalpaani.data import synthetic_weather  # noqa: E402
from fasalpaani.planner import FieldInput  # noqa: E402
from fasalpaani.service import compare_with_baseline  # noqa: E402


def main() -> int:
    # Spring-into-summer synthetic season (day 60 onwards), when evaporative
    # demand rises and fixed-interval flooding wastes the most water.
    weather = synthetic_weather(days=120, seed=42, start_day_of_year=60)
    scenarios = []
    for crop in ["wheat", "cotton", "maize", "potato"]:
        for soil in ["sandy_loam", "loam", "clay_loam"]:
            for method in ["flood", "furrow", "drip"]:
                field = FieldInput(crop=crop, soil=soil, area_acres=5.0,
                                   day_after_sowing=20, method=method)
                result = compare_with_baseline(field, weather)
                scenarios.append({
                    "crop": crop, "soil": soil, "method": method,
                    "planned_gross_mm": result["plan"]["total_gross_mm"],
                    "baseline_gross_mm": result["fixed_schedule_baseline"]["total_gross_mm"],
                    "water_saved_pct": result["water_saved_pct"],
                    "planned_stress_days": result["plan"]["stress_days"],
                    "baseline_stress_days": result["fixed_schedule_baseline"]["stress_days"],
                })
    avg_saved = sum(s["water_saved_pct"] for s in scenarios) / len(scenarios)
    summary = {
        "scenarios": len(scenarios),
        "avg_water_saved_pct_vs_fixed_schedule": round(avg_saved, 2),
        "max_planned_stress_days": max(s["planned_stress_days"] for s in scenarios),
        "note": "Deterministic synthetic weather; logic sanity check, not a field trial.",
        "details": scenarios,
    }
    out = Path(__file__).with_name("results.json")
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "details"}, indent=2))
    # Sanity: planner should not use more water than fixed flooding on average,
    # and should keep stress days low because it irrigates at RAW.
    assert avg_saved > 0, "planner used more water than fixed schedule on average"
    assert summary["max_planned_stress_days"] <= 5, "too many stress days under planned schedule"
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
