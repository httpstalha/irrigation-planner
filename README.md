# 💧 FasalPaani — Irrigation Planner

[![CI](https://github.com/httpstalha/irrigation-planner/actions/workflows/ci.yml/badge.svg)](https://github.com/httpstalha/irrigation-planner/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.12-blue)
![License](https://img.shields.io/badge/license-MIT-green)

**When should you irrigate, how much water should you apply, and what will it cost?**
FasalPaani answers all three for smallholder farms using the FAO-56 soil-water-balance
method — the same standard agronomists use — instead of fixed "every 10 days" flooding
that wastes water, diesel and electricity.

## The problem

Across Pakistan's canal-and-tubewell belt, most fields are irrigated on a fixed
rotation or by habit, not by soil moisture. Over-irrigation leaches fertiliser,
waterlogs roots and burns expensive diesel; under-irrigation at a sensitive growth
stage quietly cuts yield. The information needed to do better — crop water use,
soil storage, weather — is well understood but rarely turned into a simple,
actionable schedule for a 5-acre farmer.

## What it does

- **Reference evapotranspiration (ET0)** via the FAO Penman-Monteith equation when
  solar/humidity/wind data exist, with the Hargreaves temperature method as a
  documented fallback for basic weather stations.
- **Crop coefficients (Kc)** for 10 regional crops (wheat, cotton, maize, rice,
  sugarcane, potato, tomato, onion, sunflower, mustard) interpolated across the
  four FAO growth stages.
- **Daily soil-water balance** for 5 soil types: total/readily available water
  (TAW/RAW), water-stress coefficient (Ks), effective rainfall, and depletion
  tracking day by day.
- **Actionable recommendations**: irrigate today or in N days, net vs gross depth
  for flood/furrow/sprinkler/drip efficiency, **pump hours** for your tubewell
  discharge, and **estimated cost in PKR**.
- **Fixed-schedule comparison** so the water and money saved versus traditional
  interval flooding is explicit.
- **Weather outlook extension** (damped-trend) when only recent observations are
  available — clearly labelled, and it never assumes rain that isn't forecast.

## Quick start

```bash
pip install -r requirements.txt

# CLI — synthetic demo weather, wheat on loam, with baseline comparison
PYTHONPATH=src python -m fasalpaani.cli plan --crop wheat --soil loam --compare

# CLI — your own weather CSV (tmin_c,tmax_c[,rain_mm,humidity_pct,wind_ms,solar_mj_m2])
PYTHONPATH=src python -m fasalpaani.cli plan --crop cotton --soil sandy_loam \
    --area-acres 8 --day-after-sowing 60 --method drip \
    --weather-csv data/sample_weather.csv --json

# API
PYTHONPATH=src uvicorn fasalpaani.api:app --reload   # http://127.0.0.1:8000/docs

# Dashboard
PYTHONPATH=src streamlit run app.py
```

Or with Docker:

```bash
docker compose up --build   # API on :8000, dashboard on :8501
```

## API

| Endpoint | Description |
|---|---|
| `GET /health` | Service status and version |
| `GET /catalogue` | Supported crops, soils and irrigation methods |
| `POST /plan` | Irrigation plan for a field + daily weather series |
| `POST /compare` | Plan plus fixed-schedule baseline and savings |

Example request:

```json
{
  "crop": "wheat", "soil": "loam", "area_acres": 5.0,
  "day_after_sowing": 45, "initial_depletion_mm": 60.0, "method": "furrow",
  "weather": [
    {"tmin_c": 12, "tmax_c": 26, "humidity_pct": 55, "wind_ms": 1.5,
     "solar_mj_m2": 17, "day_of_year": 340}
  ]
}
```

## How it works

```
weather ──► ET0 (Penman-Monteith / Hargreaves) ──► ETc = Ks · Kc · ET0
                                                        │
crop Kc curve ──────────────────────────────────────────┤
soil TAW/RAW ──► daily water balance:  Dr = Dr − rain + ETc
                                                        │
                              Dr ≥ RAW ? ──► irrigate: net = Dr,
                              gross = net / method efficiency,
                              pump hours + PKR cost from discharge & diesel price
```

Irrigation triggers the morning depletion reaches readily available water (RAW) —
the point where the crop would start to feel stress — and refills the root zone to
field capacity. All core maths is pure standard-library Python in `src/fasalpaani/`
(`et0.py`, `crops.py`, `planner.py`), so every number can be audited against FAO-56.

## Evaluation (synthetic, honest scope)

`python eval/run_eval.py` runs 36 scenarios (4 crops × 3 soils × 3 methods) over a
deterministic synthetic spring-into-summer season and compares against a fixed
75 mm-every-10-days schedule:

- **Average water saved: 23.7 %** versus the fixed schedule
- **Stress days under the planned schedule: 0** in every scenario

This is a logic sanity check on synthetic weather, **not a field trial** — real
savings depend on actual weather, soil and canal/tubewell availability.

## Tests

```bash
python -m pytest -q   # 94 tests
```

Coverage includes FAO-56 reference values (e.g. saturation vapour pressure at
25 °C), Kc curve behaviour for every crop, water-balance invariants (depletion
never exceeds TAW), method-efficiency and cost scaling, CSV validation, and the
API/CLI surface.

## Project layout

```
src/fasalpaani/
  et0.py       FAO-56 Penman-Monteith + Hargreaves ET0
  crops.py     Kc tables, soil water-holding properties, Ks
  planner.py   Daily water balance, recommendations, fixed-schedule baseline
  forecast.py  Damped-trend weather outlook extension
  data.py      Weather CSV parsing/validation, synthetic demo weather
  service.py   Shared service layer (API/CLI/dashboard)
  api.py       FastAPI app        cli.py    Command-line interface
app.py         Streamlit dashboard
eval/          Offline synthetic evaluation
scripts/       Sample-data generation and weather-CSV checking
data/          Synthetic sample weather (demo only)
```

## Limitations

- Kc/soil parameters are FAO-56 defaults; local calibration (actual soil tests,
  variety, salinity) improves accuracy.
- Canal rotation constraints (warabandi turns) are not modelled yet — the plan
  says when water is *needed*, the farmer maps it to their turn.
- Demo/sample weather is synthetic and must not be used for real field decisions;
  feed the API/CLI real station or forecast data.

## License

MIT — see [LICENSE](LICENSE).

Built by [Muhammad Talha Mazhar](https://github.com/httpstalha).
