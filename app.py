"""CrowdVision dashboard. Run with: streamlit run app.py"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import streamlit as st
from matplotlib.figure import Figure

from crowdvision.model import load_or_train, predict
from crowdvision.operations import (
    BEHAVIOURS,
    DIRECTIVES,
    EVENTS,
    HEAT_SIZE,
    HORIZONS,
    Controls,
    effect_of_actions,
    heatmap,
    risk_score,
    severity,
    starting_zones,
    top_hotspots,
    zone_of,
)
from crowdvision.simulation import simulate
from crowdvision.venue import draw_plan, plan

ROOT = Path(__file__).resolve().parent
PACKAGE = ROOT / "crowdvision"

WELCOME, APP, EMERGENCY = "🏁 Welcome", "🧭 App", "🆘 Emergency"

st.set_page_config(page_title="CrowdVision", page_icon=str(ROOT / "assets/icon.svg"), layout="wide")
st.html(PACKAGE / "style.css")

emergency_guide = st.components.v2.component(
    "crowdvision_emergency",
    html=(PACKAGE / "emergency.html").read_text(encoding="utf-8"),
    css=(PACKAGE / "emergency.css").read_text(encoding="utf-8"),
    js=(PACKAGE / "emergency.js").read_text(encoding="utf-8"),
)


@st.cache_resource(show_spinner="Training the crowd-level model (first run only)...")
def get_model():
    return load_or_train()


def render_welcome() -> None:
    st.html(
        """
        <div class="cv-surface">
          <div>
            <span class="cv-chip">🧭 Digital Twin</span>
            <span class="cv-chip">🔮 Prediction Horizon</span>
            <span class="cv-chip">🚨 Ops Playbooks</span>
            <span class="cv-chip">🗺️ Google Maps / Municipality GIS</span>
            <span class="cv-chip">📡 IoT + Venue Feeds</span>
            <span class="cv-chip">🧪 Concept demo, simulated data</span>
          </div>
          <h1 class="cv-title">CrowdVision</h1>
          <div class="cv-lead">Integrated Smart Crowd Management System</div>
          <div class="cv-sub">
            Predict congestion before it forms and turn live signals into operational decisions —
            balancing security protocols with visitor experience.
          </div>
          <div class="cv-kpis">
            <div class="cv-kpi"><div class="v">5–15 min</div><div class="l">Early-warning horizon</div></div>
            <div class="cv-kpi"><div class="v">0–100</div><div class="l">Explainable risk score</div></div>
            <div class="cv-kpi"><div class="v">Plan A/B/C</div><div class="l">Field-ready directives</div></div>
          </div>
        </div>
        """
    )
    left, right = st.columns([1.25, 0.75], gap="large")
    left.html(
        """
        <div class="cv-mini">
          <p class="t">Demo flow (judge-ready)</p>
          <p class="s">
            Open <b>App</b> → set Horizon to <b>15 min</b> → Behavior to <b>Panic-like</b> →
            run diagnostic → show risk score + hotspot list + directives.
          </p>
          <p class="s">
            Open <b>Emergency</b> → “Get My Location” → nearest gate + bearing + proximity ring +
            mini map.
          </p>
        </div>
        """
    )
    right.html(
        """
        <div class="cv-mini">
          <p class="t">Integration concept</p>
          <p class="s">
            Municipality GIS / Google Maps base layer + IoT sensors + counters (+ optional CCTV
            analytics) + digital twin simulation.
          </p>
        </div>
        """
    )


def read_controls() -> Controls:
    side = st.sidebar
    side.header("📡 Live Sensor Control")
    controls = Controls(
        hour=side.slider("Current Hour", 0, 23, datetime.now().hour),
        weekend=side.toggle("Weekend Mode", True),
        event=side.selectbox("Event Intensity", EVENTS, index=3),
        entry=side.slider("Entry Capacity (%)", 50, 120, 100),
        exit=side.slider("Exit Capacity (%)", 50, 120, 100),
        behaviour=side.selectbox("Crowd Behavior", BEHAVIOURS, index=0),
        horizon=side.selectbox("Prediction Horizon", list(HORIZONS), index=2),
    )
    side.caption("Demo data. These controls feed a simulation; no real sensor is connected.")
    return controls


def overlay(heat) -> Figure:
    fig = Figure(figsize=(10, 6), facecolor="#020617")
    ax = fig.subplots()
    draw_plan(ax, HEAT_SIZE)
    ax.imshow(
        heat, cmap="YlOrRd", vmin=0, vmax=1, alpha=0.50, extent=[0, HEAT_SIZE, 0, HEAT_SIZE],
        origin="lower", interpolation="nearest", aspect="equal", zorder=1,
    )  # fmt: skip
    ax.set(xlim=(0, HEAT_SIZE), ylim=(0, HEAT_SIZE))
    ax.axis("off")
    return fig


def render_dashboard() -> None:
    st.markdown("## 🧭 App — Live Digital Twin Dashboard")
    st.caption(
        "Base layer: demo venue plan • Feeds: simulated IoT sensors + gate counters • "
        "Outputs: risk + directives"
    )
    st.divider()

    controls = read_controls()
    start = starting_zones(controls)
    minutes = HORIZONS[controls.horizon]
    heat = heatmap(simulate(start, minutes))

    analysis, overview = st.columns([1, 2], gap="large")
    with analysis:
        st.markdown("### 🤖 AI Predictive Analysis")
        if st.button("RUN REAL-TIME DIAGNOSTIC"):
            st.session_state.diagnosed = True
        forecast = None
        if st.session_state.get("diagnosed"):
            forecast = predict(
                get_model(), controls.hour, controls.weekend, controls.event != "None"
            )

        risk = risk_score(heat, forecast.chance_of_high if forecast else 0.0, controls)
        level = severity(risk)
        left, right = st.columns(2)
        left.metric("Risk Score", f"{risk}/100")
        right.metric("Severity", level)
        st.metric("Model Confidence", f"{forecast.confidence:.2%}" if forecast else "Not run")

        if level in ("CRITICAL", "HIGH"):
            st.error("🚨 Elevated operational risk")
        elif level == "MEDIUM":
            st.warning("⚠️ Monitor closely")
        else:
            st.success("✅ Normal operations")

        st.markdown("### 📋 Operational Directives (demo)")
        st.markdown("\n\n".join(f"- {directive}" for directive in DIRECTIVES[level]))
        if effect := effect_of_actions(start, minutes):
            st.caption(effect)

    with overview:
        st.markdown("### 📍 Geospatial Risk Overlay")
        st.pyplot(overlay(heat))
        st.markdown("### 🔥 Top Hotspots")
        st.markdown(
            "\n\n".join(
                f"- **#{i}** Grid (row {row}, col {col}, zone {zone_of(row, col)}) — "
                f"intensity **{value:.2f}**"
                for i, (row, col, value) in enumerate(top_hotspots(heat), start=1)
            )
        )


def render_emergency() -> None:
    st.markdown("## 🆘 Emergency Mode")
    st.caption(
        "Nearest safe gate guidance using location + true bearing + proximity ring (demo). "
        "Made-up venue: do not use it in a real emergency."
    )
    # The venue sits in open ocean until the visitor shares a position.
    emergency_guide(
        key="emergency",
        data={
            **plan(),
            "centre": {"lat": 0.0, "lon": 0.0},
            "start": {"east": 130, "north": 110},
        },
    )


page = st.radio(
    "Navigation",
    [WELCOME, APP, EMERGENCY],
    horizontal=True,
    label_visibility="collapsed",
    key="cv_page",
)
if page == WELCOME:
    render_welcome()
elif page == APP:
    render_dashboard()
else:
    render_emergency()
st.html('<div class="cv-foot">© 2026 Faisal Qanaq. Demo data.</div>')
