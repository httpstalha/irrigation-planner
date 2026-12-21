"""Crop coefficients and soil water-holding properties (FAO-56 tables).

Kc values follow the FAO-56 single crop-coefficient approach: Kc ini / mid /
end with stage lengths (initial, development, mid-season, late season).
Soil available-water capacity (AWC) is in mm of water per metre of soil.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Crop:
    name: str
    kc_ini: float
    kc_mid: float
    kc_end: float
    stage_days: tuple[int, int, int, int]  # ini, development, mid, late
    root_depth_m: float
    depletion_fraction: float  # p: fraction of TAW that can be depleted before stress

    @property
    def total_days(self) -> int:
        return sum(self.stage_days)


CROPS: dict[str, Crop] = {
    "wheat": Crop("wheat", 0.30, 1.15, 0.25, (20, 30, 60, 30), 1.0, 0.55),
    "cotton": Crop("cotton", 0.35, 1.18, 0.60, (30, 50, 55, 45), 1.2, 0.65),
    "maize": Crop("maize", 0.30, 1.20, 0.35, (20, 35, 40, 30), 1.1, 0.55),
    "rice": Crop("rice", 1.05, 1.20, 0.90, (30, 30, 60, 30), 0.6, 0.20),
    "sugarcane": Crop("sugarcane", 0.40, 1.25, 0.75, (35, 60, 190, 80), 1.4, 0.65),
    "potato": Crop("potato", 0.50, 1.15, 0.75, (25, 30, 45, 30), 0.6, 0.35),
    "tomato": Crop("tomato", 0.60, 1.15, 0.80, (30, 40, 45, 30), 0.8, 0.40),
    "onion": Crop("onion", 0.70, 1.05, 0.75, (15, 25, 70, 40), 0.5, 0.30),
    "sunflower": Crop("sunflower", 0.35, 1.15, 0.35, (25, 35, 45, 25), 1.1, 0.45),
    "mustard": Crop("mustard", 0.35, 1.05, 0.35, (20, 30, 40, 25), 0.9, 0.50),
}


@dataclass(frozen=True)
class Soil:
    name: str
    awc_mm_per_m: float          # available water capacity
    infiltration_mm_per_hour: float


SOILS: dict[str, Soil] = {
    "sand": Soil("sand", 70.0, 25.0),
    "sandy_loam": Soil("sandy_loam", 120.0, 15.0),
    "loam": Soil("loam", 160.0, 10.0),
    "clay_loam": Soil("clay_loam", 180.0, 6.0),
    "clay": Soil("clay", 200.0, 3.0),
}


def get_crop(name: str) -> Crop:
    key = name.strip().lower()
    if key not in CROPS:
        raise ValueError(f"unknown crop '{name}'; choose from {sorted(CROPS)}")
    return CROPS[key]


def get_soil(name: str) -> Soil:
    key = name.strip().lower().replace(" ", "_").replace("-", "_")
    if key not in SOILS:
        raise ValueError(f"unknown soil '{name}'; choose from {sorted(SOILS)}")
    return SOILS[key]


def crop_coefficient(crop: Crop, day_after_sowing: int) -> float:
    """Kc on a given day after sowing, linearly interpolated between stages."""
    if day_after_sowing < 0:
        raise ValueError("day_after_sowing must be >= 0")
    ini, dev, mid, late = crop.stage_days
    d = day_after_sowing
    if d < ini:
        return crop.kc_ini
    if d < ini + dev:
        frac = (d - ini) / dev
        return crop.kc_ini + frac * (crop.kc_mid - crop.kc_ini)
    if d < ini + dev + mid:
        return crop.kc_mid
    if d < ini + dev + mid + late:
        frac = (d - ini - dev - mid) / late
        return crop.kc_mid + frac * (crop.kc_end - crop.kc_mid)
    return crop.kc_end


def growth_stage(crop: Crop, day_after_sowing: int) -> str:
    ini, dev, mid, late = crop.stage_days
    d = day_after_sowing
    if d < ini:
        return "initial"
    if d < ini + dev:
        return "development"
    if d < ini + dev + mid:
        return "mid-season"
    if d < ini + dev + mid + late:
        return "late-season"
    return "mature"


def total_available_water_mm(crop: Crop, soil: Soil) -> float:
    """TAW = AWC x root depth (FAO-56 eq. 82)."""
    return soil.awc_mm_per_m * crop.root_depth_m


def readily_available_water_mm(crop: Crop, soil: Soil) -> float:
    """RAW = p x TAW: depletion allowed before water stress starts (FAO-56 eq. 83)."""
    return crop.depletion_fraction * total_available_water_mm(crop, soil)


def stress_coefficient(depletion_mm: float, crop: Crop, soil: Soil) -> float:
    """Water-stress coefficient Ks (FAO-56 eq. 84): 1 until RAW, then linear to 0 at TAW."""
    taw = total_available_water_mm(crop, soil)
    raw = readily_available_water_mm(crop, soil)
    if depletion_mm <= raw:
        return 1.0
    if depletion_mm >= taw:
        return 0.0
    return (taw - depletion_mm) / (taw - raw)
