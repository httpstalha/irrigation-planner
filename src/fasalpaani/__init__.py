"""FasalPaani — FAO-56 irrigation scheduling for smallholder farms."""

__version__ = "0.1.0"

from .planner import FieldInput, IrrigationPlan, plan_irrigation
from .et0 import WeatherDay, reference_et0

__all__ = ["FieldInput", "IrrigationPlan", "plan_irrigation", "WeatherDay", "reference_et0", "__version__"]
