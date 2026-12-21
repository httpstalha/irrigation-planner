"""Streamlit dashboard: streamlit run app.py"""
import streamlit as st

from fasalpaani.data import synthetic_weather
from fasalpaani.planner import FieldInput
from fasalpaani.service import catalogue, compare_with_baseline

st.set_page_config(page_title="FasalPaani Irrigation Planner", page_icon="💧", layout="wide")
st.title("💧 FasalPaani — Irrigation Planner")
st.caption(
    "FAO-56 soil-water-balance scheduling: when to irrigate, how much water, "
    "pump hours and PKR cost. Demo weather is synthetic — plug in real station "
    "data via the API/CLI for field decisions."
)

cat = catalogue()
col1, col2, col3 = st.columns(3)
with col1:
    crop = st.selectbox("Crop", cat["crops"], index=cat["crops"].index("wheat"))
    soil = st.selectbox("Soil", cat["soils"], index=cat["soils"].index("loam"))
with col2:
    area = st.number_input("Area (acres)", min_value=0.5, value=5.0, step=0.5)
    das = st.number_input("Days after sowing", min_value=0, value=45, step=1)
with col3:
    method = st.selectbox("Irrigation method", list(cat["methods"]), index=1)
    depletion = st.number_input("Current soil depletion (mm)", min_value=0.0, value=40.0, step=5.0)

days = st.slider("Planning horizon (days, synthetic weather)", 14, 120, 60)

if st.button("Build irrigation plan", type="primary"):
    field = FieldInput(crop=crop, soil=soil, area_acres=area, day_after_sowing=int(das),
                       initial_depletion_mm=depletion, method=method)
    result = compare_with_baseline(field, synthetic_weather(days=days))
    plan = result["plan"]
    st.success(plan["advice"])
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Irrigation events", plan["irrigation_events"])
    m2.metric("Gross water (mm)", plan["total_gross_mm"])
    m3.metric("Pump hours", plan["total_pump_hours"])
    m4.metric("Estimated cost (PKR)", f"{plan['total_cost_pkr']:,.0f}")
    st.info(
        f"Vs fixed 10-day schedule: saved {result['water_saved_mm']} mm "
        f"({result['water_saved_pct']}%), PKR {result['cost_saved_pkr']:,.0f}."
    )
    st.line_chart(
        {"soil depletion (mm)": [d["depletion_end_mm"] for d in plan["days"]],
         "stress threshold RAW (mm)": [plan["raw_mm"]] * len(plan["days"])}
    )
    st.dataframe([d for d in plan["days"] if d["irrigate"]], use_container_width=True)
