"""Daily soil-water-balance irrigation planner.

Simulates root-zone depletion day by day (FAO-56 water balance):
    Dr,i = Dr,i-1 - effective rain - irrigation + crop evapotranspiration
Irrigation is recommended when depletion reaches readily available water
(RAW), refilling the root zone to field capacity. Depths are converted to
pump runtime and cost so a farmer gets an actionable answer, not just mm.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .crops import (
    Crop,
    Soil,
    crop_coefficient,
    get_crop,
    get_soil,
    growth_stage,
    readily_available_water_mm,
    stress_coefficient,
    total_available_water_mm,
)
from .et0 import WeatherDay, reference_et0

# Irrigation method efficiencies (fraction of applied water stored in root zone).
METHOD_EFFICIENCY = {
    "flood": 0.55,
    "furrow": 0.65,
    "sprinkler": 0.75,
    "drip": 0.90,
}

ACRE_M2 = 4046.86


@dataclass(frozen=True)
class FieldInput:
    crop: str
    soil: str
    area_acres: float
    day_after_sowing: int
    initial_depletion_mm: float = 0.0
    method: str = "furrow"
    pump_litres_per_hour: float = 30000.0
    diesel_price_pkr_per_litre: float = 280.0
    pump_diesel_litres_per_hour: float = 2.5
    latitude_deg: float = 29.4     # Bahawalpur, Punjab
    elevation_m: float = 120.0
    rain_effectiveness: float = 0.8  # share of rain stored in the root zone

    def __post_init__(self) -> None:
        if self.area_acres <= 0:
            raise ValueError("area_acres must be > 0")
        if self.day_after_sowing < 0:
            raise ValueError("day_after_sowing must be >= 0")
        if self.initial_depletion_mm < 0:
            raise ValueError("initial_depletion_mm must be >= 0")
        if self.method not in METHOD_EFFICIENCY:
            raise ValueError(f"method must be one of {sorted(METHOD_EFFICIENCY)}")
        if self.pump_litres_per_hour <= 0:
            raise ValueError("pump_litres_per_hour must be > 0")
        if not 0 < self.rain_effectiveness <= 1:
            raise ValueError("rain_effectiveness must be within (0, 1]")


@dataclass
class DayRecord:
    day_offset: int
    day_after_sowing: int
    stage: str
    et0_mm: float
    etc_mm: float
    kc: float
    ks: float
    rain_mm: float
    effective_rain_mm: float
    depletion_start_mm: float
    depletion_end_mm: float
    irrigate: bool
    net_depth_mm: float = 0.0
    gross_depth_mm: float = 0.0
    pump_hours: float = 0.0
    cost_pkr: float = 0.0
    stress: bool = False


@dataclass
class IrrigationPlan:
    crop: str
    soil: str
    method: str
    taw_mm: float
    raw_mm: float
    et0_method: str
    days: list[DayRecord] = field(default_factory=list)
    irrigation_events: int = 0
    total_net_mm: float = 0.0
    total_gross_mm: float = 0.0
    total_pump_hours: float = 0.0
    total_cost_pkr: float = 0.0
    total_etc_mm: float = 0.0
    total_effective_rain_mm: float = 0.0
    stress_days: int = 0
    next_irrigation_in_days: int | None = None
    advice: str = ""

    def as_dict(self) -> dict:
        return {
            "crop": self.crop,
            "soil": self.soil,
            "method": self.method,
            "taw_mm": round(self.taw_mm, 2),
            "raw_mm": round(self.raw_mm, 2),
            "et0_method": self.et0_method,
            "irrigation_events": self.irrigation_events,
            "total_net_mm": round(self.total_net_mm, 2),
            "total_gross_mm": round(self.total_gross_mm, 2),
            "total_pump_hours": round(self.total_pump_hours, 2),
            "total_cost_pkr": round(self.total_cost_pkr, 2),
            "total_etc_mm": round(self.total_etc_mm, 2),
            "total_effective_rain_mm": round(self.total_effective_rain_mm, 2),
            "stress_days": self.stress_days,
            "next_irrigation_in_days": self.next_irrigation_in_days,
            "advice": self.advice,
            "days": [
                {
                    "day_offset": d.day_offset,
                    "day_after_sowing": d.day_after_sowing,
                    "stage": d.stage,
                    "et0_mm": round(d.et0_mm, 3),
                    "etc_mm": round(d.etc_mm, 3),
                    "kc": round(d.kc, 3),
                    "ks": round(d.ks, 3),
                    "rain_mm": d.rain_mm,
                    "effective_rain_mm": round(d.effective_rain_mm, 3),
                    "depletion_start_mm": round(d.depletion_start_mm, 2),
                    "depletion_end_mm": round(d.depletion_end_mm, 2),
                    "irrigate": d.irrigate,
                    "net_depth_mm": round(d.net_depth_mm, 2),
                    "gross_depth_mm": round(d.gross_depth_mm, 2),
                    "pump_hours": round(d.pump_hours, 2),
                    "cost_pkr": round(d.cost_pkr, 2),
                    "stress": d.stress,
                }
                for d in self.days
            ],
        }


def depth_to_pump_hours(gross_depth_mm: float, area_acres: float, pump_litres_per_hour: float) -> float:
    """1 mm over 1 m2 = 1 litre, so volume = depth x area."""
    litres = gross_depth_mm * area_acres * ACRE_M2
    return litres / pump_litres_per_hour


def plan_irrigation(field_input: FieldInput, weather: list[WeatherDay]) -> IrrigationPlan:
    """Simulate the water balance over the supplied weather horizon.

    Irrigation triggers at the start of a day when depletion has reached RAW;
    the recommended net depth refills depletion back to zero (field capacity).
    """
    if not weather:
        raise ValueError("weather must contain at least one day")
    crop: Crop = get_crop(field_input.crop)
    soil: Soil = get_soil(field_input.soil)
    taw = total_available_water_mm(crop, soil)
    raw = readily_available_water_mm(crop, soil)
    if field_input.initial_depletion_mm > taw:
        raise ValueError(f"initial_depletion_mm exceeds total available water ({taw:.1f} mm)")
    efficiency = METHOD_EFFICIENCY[field_input.method]

    plan = IrrigationPlan(
        crop=crop.name, soil=soil.name, method=field_input.method,
        taw_mm=taw, raw_mm=raw, et0_method="",
    )
    depletion = field_input.initial_depletion_mm
    methods_seen: list[str] = []

    for offset, day in enumerate(weather):
        das = field_input.day_after_sowing + offset
        kc = crop_coefficient(crop, das)
        et0, method = reference_et0(day, field_input.latitude_deg, field_input.elevation_m)
        methods_seen.append(method)
        record = DayRecord(
            day_offset=offset,
            day_after_sowing=das,
            stage=growth_stage(crop, das),
            et0_mm=et0, etc_mm=0.0, kc=kc, ks=1.0,
            rain_mm=day.rain_mm, effective_rain_mm=0.0,
            depletion_start_mm=depletion, depletion_end_mm=depletion,
            irrigate=False, stress=False,
        )

        # Irrigate first thing in the morning once RAW is reached, so the
        # crop spends the day unstressed (Ks is computed after irrigation).
        if depletion >= raw:
            net = depletion
            gross = net / efficiency
            hours = depth_to_pump_hours(gross, field_input.area_acres, field_input.pump_litres_per_hour)
            record.irrigate = True
            record.net_depth_mm = net
            record.gross_depth_mm = gross
            record.pump_hours = hours
            record.cost_pkr = hours * field_input.pump_diesel_litres_per_hour * field_input.diesel_price_pkr_per_litre
            depletion = 0.0
            plan.irrigation_events += 1
            plan.total_net_mm += net
            plan.total_gross_mm += gross
            plan.total_pump_hours += hours
            plan.total_cost_pkr += record.cost_pkr
            if plan.next_irrigation_in_days is None:
                plan.next_irrigation_in_days = offset

        ks = stress_coefficient(depletion, crop, soil)
        etc = ks * kc * et0
        effective_rain = min(depletion + etc, day.rain_mm * field_input.rain_effectiveness)
        record.ks, record.etc_mm = ks, etc
        record.effective_rain_mm = effective_rain
        record.stress = ks < 1.0
        depletion = min(taw, max(0.0, depletion - effective_rain + etc))
        record.depletion_end_mm = depletion
        plan.days.append(record)
        plan.total_etc_mm += etc
        plan.total_effective_rain_mm += effective_rain
        if record.stress:
            plan.stress_days += 1

    plan.et0_method = methods_seen[0] if len(set(methods_seen)) == 1 else "mixed"
    plan.advice = _advice(plan, raw)
    return plan


def _advice(plan: IrrigationPlan, raw_mm: float) -> str:
    if plan.next_irrigation_in_days is None:
        return (
            f"No irrigation needed in the next {len(plan.days)} days — soil moisture stays "
            f"above the stress threshold (RAW {raw_mm:.0f} mm). Check again with fresh weather."
        )
    when = "today" if plan.next_irrigation_in_days == 0 else f"in {plan.next_irrigation_in_days} day(s)"
    first = next(d for d in plan.days if d.irrigate)
    return (
        f"Irrigate {when}: apply about {first.gross_depth_mm:.0f} mm gross "
        f"({first.net_depth_mm:.0f} mm net) with {plan.method} irrigation, "
        f"roughly {first.pump_hours:.1f} pump-hours, estimated cost PKR {first.cost_pkr:,.0f}. "
        f"{plan.irrigation_events} irrigation(s) planned over {len(plan.days)} days."
    )


def fixed_schedule_baseline(
    field_input: FieldInput, weather: list[WeatherDay], interval_days: int = 10, depth_mm: float = 75.0
) -> dict:
    """Traditional fixed-interval flooding baseline, for water-saving comparison.

    Applies `depth_mm` gross every `interval_days` regardless of soil moisture
    or rain — the common practice this planner is compared against.
    """
    if interval_days <= 0 or depth_mm <= 0:
        raise ValueError("interval_days and depth_mm must be > 0")
    crop = get_crop(field_input.crop)
    soil = get_soil(field_input.soil)
    taw = total_available_water_mm(crop, soil)
    efficiency = METHOD_EFFICIENCY[field_input.method]
    depletion = field_input.initial_depletion_mm
    events = 0
    gross_total = 0.0
    stress_days = 0
    deep_percolation = 0.0
    for offset, day in enumerate(weather):
        das = field_input.day_after_sowing + offset
        kc = crop_coefficient(crop, das)
        et0, _ = reference_et0(day, field_input.latitude_deg, field_input.elevation_m)
        ks = stress_coefficient(depletion, crop, soil)
        if ks < 1.0:
            stress_days += 1
        etc = ks * kc * et0
        if offset > 0 and offset % interval_days == 0:
            net = depth_mm * efficiency
            stored = min(net, depletion)
            deep_percolation += net - stored  # water lost below the root zone
            depletion -= stored
            events += 1
            gross_total += depth_mm
        effective_rain = min(depletion + etc, day.rain_mm * field_input.rain_effectiveness)
        depletion = min(taw, max(0.0, depletion - effective_rain + etc))
    hours = depth_to_pump_hours(gross_total, field_input.area_acres, field_input.pump_litres_per_hour)
    return {
        "irrigation_events": events,
        "total_gross_mm": round(gross_total, 2),
        "total_pump_hours": round(hours, 2),
        "total_cost_pkr": round(
            hours * field_input.pump_diesel_litres_per_hour * field_input.diesel_price_pkr_per_litre, 2
        ),
        "stress_days": stress_days,
        "deep_percolation_mm": round(deep_percolation, 2),
    }
