"""Command-line interface: `fasalpaani plan --crop wheat --soil loam ...`"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .data import load_weather_csv, synthetic_weather
from .planner import FieldInput
from .service import catalogue, compare_with_baseline, make_plan


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="fasalpaani", description="FAO-56 irrigation planner")
    sub = parser.add_subparsers(dest="command", required=True)

    plan = sub.add_parser("plan", help="build an irrigation plan")
    plan.add_argument("--crop", default="wheat")
    plan.add_argument("--soil", default="loam")
    plan.add_argument("--area-acres", type=float, default=5.0)
    plan.add_argument("--day-after-sowing", type=int, default=45)
    plan.add_argument("--initial-depletion-mm", type=float, default=0.0)
    plan.add_argument("--method", default="furrow", choices=["flood", "furrow", "sprinkler", "drip"])
    plan.add_argument("--pump-litres-per-hour", type=float, default=30000.0)
    plan.add_argument("--weather-csv", default=None, help="CSV with tmin_c,tmax_c[,rain_mm,...]")
    plan.add_argument("--demo-days", type=int, default=60, help="synthetic weather days when no CSV is given")
    plan.add_argument("--forecast-days", type=int, default=0)
    plan.add_argument("--compare", action="store_true", help="also compare with fixed-schedule baseline")
    plan.add_argument("--json", action="store_true", help="print full JSON instead of a summary")

    sub.add_parser("catalogue", help="list supported crops, soils and methods")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "catalogue":
        print(json.dumps(catalogue(), indent=2))
        return 0

    try:
        weather = (
            load_weather_csv(Path(args.weather_csv))
            if args.weather_csv
            else synthetic_weather(days=args.demo_days)
        )
        field_input = FieldInput(
            crop=args.crop, soil=args.soil, area_acres=args.area_acres,
            day_after_sowing=args.day_after_sowing,
            initial_depletion_mm=args.initial_depletion_mm, method=args.method,
            pump_litres_per_hour=args.pump_litres_per_hour,
        )
        if args.compare:
            result = compare_with_baseline(field_input, weather)
            summary = result["plan"]
        else:
            result = make_plan(field_input, weather, forecast_days=args.forecast_days)
            summary = result
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(summary["advice"])
        print(
            f"Events: {summary['irrigation_events']} | Gross water: {summary['total_gross_mm']} mm | "
            f"Pump: {summary['total_pump_hours']} h | Cost: PKR {summary['total_cost_pkr']:,.0f} | "
            f"Stress days: {summary['stress_days']}"
        )
        if args.compare:
            print(
                f"Vs fixed schedule: saved {result['water_saved_mm']} mm "
                f"({result['water_saved_pct']}%), PKR {result['cost_saved_pkr']:,.0f}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
