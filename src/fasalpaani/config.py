"""Environment-driven defaults (no secrets required)."""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    latitude_deg: float = 29.4
    elevation_m: float = 120.0
    diesel_price_pkr_per_litre: float = 280.0

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            latitude_deg=float(os.getenv("FASALPAANI_LATITUDE", "29.4")),
            elevation_m=float(os.getenv("FASALPAANI_ELEVATION_M", "120")),
            diesel_price_pkr_per_litre=float(os.getenv("FASALPAANI_DIESEL_PKR", "280")),
        )
