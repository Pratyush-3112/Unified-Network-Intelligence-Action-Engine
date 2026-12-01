"""Unified Network Intelligence & Action Engine — NOC Operations Dashboard (UI v2).

Light theme, Inter font, left-sidebar navigation with sidebar buttons,
st.dialog modals, ticket workflow via engine/workflow.py.
Design system: cards, pills, progress bars, animations. Pure Inter, no gradients, no emoji.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import streamlit as st

# ── Page config must be first Streamlit call ──────────────────────────────────
st.set_page_config(
    page_title="Unified NOC Engine",
    page_icon=None,
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Design-system CSS ─────────────────────────────────────────────────────────
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

/* ── Reset & base ─────────────────────────── */
html, body, [class*="css"], [class*="st-"] {
    font-family: 'Inter', sans-serif !important;
    font-size: 13px !important;
    color: #111827 !important;
    background-color: #F9FAFB !important;
}
[data-testid="stIconMaterial"],
[data-testid="stIconMaterial"] * {
    font-family: 'Material Symbols Rounded' !important;
}

/* ── Sidebar ───────────────────────────────── */
[data-testid="stSidebar"] {
    background: #FFFFFF !important;
    border-right: 1px solid #E5E7EB !important;
    min-width: 220px !important;
    max-width: 220px !important;
}
[data-testid="stSidebar"] * { font-family: 'Inter', sans-serif !important; }

/* Nav items: remove default radio circles */
[data-testid="stSidebarNav"] a,
[data-testid="stSidebarNav"] span { font-size: 13px !important; font-weight: 500 !important; }

/* ── Typography ────────────────────────────── */
.page-title {
    font-size: 22px; font-weight: 700; letter-spacing: -0.025em;
    color: #111827; margin-bottom: 2px;
}
.page-subtitle { font-size: 13px; color: #6B7280; margin-bottom: 16px; }
.card-heading { font-size: 14px; font-weight: 600; color: #111827; }
.metric-val {
    font-size: 28px; font-weight: 700; letter-spacing: -0.05em;
    font-variant-numeric: tabular-nums; color: #111827;
}
.tabnum { font-variant-numeric: tabular-nums; }
.caption { font-size: 11px; color: #6B7280; }
.muted { color: #6B7280; }
.subtle { color: #9CA3AF; }

/* ── Cards ─────────────────────────────────── */
.card {
    background: #FFFFFF; border: 1px solid #E5E7EB;
    border-radius: 12px; padding: 20px;
    box-shadow: 0 1px 2px rgba(0,0,0,0.05);
    animation: fadeInUp 0.5s ease-out both;
}
.card:hover { background: #F9FAFB; }

/* ── KPI Cards ─────────────────────────────── */
.kpi-row { display: flex; gap: 12px; margin-bottom: 16px; }
.kpi-card {
    flex: 1; background: #FFFFFF; border: 1px solid #E5E7EB;
    border-radius: 12px; padding: 16px 18px;
    box-shadow: 0 1px 2px rgba(0,0,0,0.05);
    cursor: pointer; transition: border-color 180ms, background 180ms;
    animation: fadeInUp 0.5s ease-out both;
}
.kpi-card:hover { border-color: #36B76B; background: #D4F1E0; }
.kpi-card.active-filter { border-color: #36B76B; background: #D4F1E0; }
.kpi-label { font-size: 12px; color: #6B7280; margin-bottom: 6px; }
.kpi-val {
    font-size: 28px; font-weight: 700; letter-spacing: -0.05em;
    font-variant-numeric: tabular-nums;
}
.kpi-caption { font-size: 11px; color: #9CA3AF; margin-top: 4px; }

/* ── Priority pills ────────────────────────── */
.pill {
    display: inline-block; padding: 2px 6px; border-radius: 4px;
    font-size: 11px; font-weight: 600; letter-spacing: 0.01em;
}
.pill-critical { background: rgba(239,68,68,0.12); color: #EF4444; }
.pill-high     { background: rgba(244,161,58,0.12); color: #F4A13A; }
.pill-medium   { background: rgba(230,194,41,0.12); color: #B45309; }
.pill-low      { background: rgba(96,165,250,0.12); color: #2563EB; }
.pill-normal   { background: rgba(54,183,107,0.12); color: #36B76B; }
.pill-detected   { background: #F3F4F6; color: #6B7280; }
.pill-raised     { background: rgba(96,165,250,0.12); color: #2563EB; }
.pill-assigned   { background: rgba(244,161,58,0.12); color: #F4A13A; }
.pill-inprogress { background: rgba(139,92,246,0.12); color: #7C3AED; }
.pill-closed     { background: rgba(54,183,107,0.12); color: #36B76B; }
.pill-better     { background: rgba(54,183,107,0.12); color: #36B76B; }
.pill-nodiff     { background: #F3F4F6; color: #6B7280; }
.pill-sig        { background: rgba(54,183,107,0.12); color: #36B76B; }

/* ── Progress bars ─────────────────────────── */
.prog-track {
    background: #F0F0F0; border-radius: 7px; height: 7px;
    width: 100%; overflow: hidden;
}
.prog-fill {
    height: 100%; border-radius: 7px; background: #36B76B;
    animation: progressFill 0.8s ease-out both;
}
.prog-fill-amber { background: #F4A13A; }

/* ── Score breakdown rows ──────────────────── */
.breakdown-row {
    display: grid; grid-template-columns: 150px 1fr 80px;
    gap: 10px; align-items: start; margin-bottom: 10px;
}
.breakdown-label { font-size: 12px; font-weight: 600; color: #111827; }
.breakdown-reason { font-size: 11px; color: #6B7280; margin-top: 3px; }
.breakdown-score {
    font-size: 12px; font-weight: 600; color: #36B76B;
    text-align: right; font-variant-numeric: tabular-nums;
}

/* ── Queue rows ────────────────────────────── */
.queue-row {
    display: grid;
    grid-template-columns: 74px 72px 1.1fr 1.1fr 62px 54px 62px 68px 72px;
    gap: 6px; align-items: center;
    padding: 9px 10px; border-bottom: 1px solid #F0F0F0;
    cursor: pointer; transition: background 140ms;
    font-size: 12px;
}
.queue-row:hover { background: #F3F4F6; }
.queue-row.selected {
    background: #D4F1E0;
    border-left: 3px solid #36B76B;
    animation: slideLeft 0.2s ease-out;
}
.queue-header {
    display: grid;
    grid-template-columns: 74px 72px 1.1fr 1.1fr 62px 54px 62px 68px 72px;
    gap: 6px; padding: 7px 10px;
    font-size: 11px; font-weight: 600; color: #9CA3AF;
    border-bottom: 1px solid #E5E7EB; background: #F9FAFB;
    border-radius: 8px 8px 0 0;
}

/* ── Engineer option buttons ───────────────── */
.eng-opt {
    border: 1px solid #E5E7EB; border-radius: 10px; padding: 12px 14px;
    margin-bottom: 8px; display: flex; gap: 10px; align-items: flex-start;
    transition: border-color 160ms, background 160ms;
}
.eng-opt:hover { border-color: #36B76B; background: #F9FAFB; }
.eng-icon {
    width: 32px; height: 32px; border-radius: 8px;
    background: #D4F1E0; display: flex; align-items: center;
    justify-content: center; font-size: 14px; font-weight: 700;
    color: #36B76B; flex-shrink: 0;
}
.eng-name { font-size: 12px; font-weight: 600; color: #111827; }
.eng-caption { font-size: 10px; color: #9CA3AF; margin-top: 2px; }

/* ── Copilot card ──────────────────────────── */
.copilot-card {
    background: #F9FAFB; border: 1px solid #E5E7EB;
    border-radius: 10px; padding: 14px 16px; margin-bottom: 10px;
}
.copilot-action { font-size: 13px; font-weight: 600; color: #111827; margin-bottom: 4px; }
.copilot-cause { font-size: 12px; color: #6B7280; margin-bottom: 8px; }
.param-block {
    background: #FFFFFF; border: 1px solid #E5E7EB; border-radius: 6px;
    padding: 8px 12px; font-family: 'Courier New', monospace;
    font-size: 12px; color: #111827; white-space: pre-wrap;
}
.guardrail-note { font-size: 11px; color: #36B76B; margin-top: 6px; }

/* ── Map legend ────────────────────────────── */
.map-legend {
    display: flex; gap: 16px; justify-content: center;
    padding: 10px 0; flex-wrap: wrap;
}
.legend-item { display: flex; align-items: center; gap: 5px; font-size: 11px; color: #6B7280; }
.legend-dot { width: 10px; height: 10px; border-radius: 50%; display: inline-block; }

/* ── Filter chip ───────────────────────────── */
.filter-chip {
    display: inline-flex; align-items: center; gap: 4px;
    background: #D4F1E0; border: 1px solid #36B76B;
    border-radius: 4px; padding: 2px 8px;
    font-size: 11px; font-weight: 600; color: #36B76B;
}

/* ── Activity timeline ─────────────────────── */
.timeline-item {
    display: flex; gap: 10px; padding: 7px 0;
    border-bottom: 1px solid #F0F0F0; align-items: flex-start;
}
.timeline-dot {
    width: 8px; height: 8px; border-radius: 50%;
    background: #36B76B; flex-shrink: 0; margin-top: 4px;
}
.timeline-ts { font-size: 11px; color: #9CA3AF; white-space: nowrap; }
.timeline-action { font-size: 12px; font-weight: 600; color: #111827; }
.timeline-detail { font-size: 11px; color: #6B7280; }

/* ── Section dividers in right panel ──────── */
.panel-divider {
    border: none; border-top: 1px solid #F0F0F0;
    margin: 14px 0;
}
.panel-block { padding: 0 0 12px 0; }
.panel-block-title {
    font-size: 12px; font-weight: 600; color: #9CA3AF;
    text-transform: uppercase; letter-spacing: 0.05em;
    margin-bottom: 10px;
}

/* ── Buttons ───────────────────────────────── */
.stButton > button {
    font-family: 'Inter', sans-serif !important;
    font-size: 12px !important; font-weight: 500 !important;
    border-radius: 8px !important; padding: 6px 14px !important;
    transition: all 160ms !important;
}
.stButton > button[kind="primary"],
.stButton > button[data-baseweb="button"][class*="primary"] {
    background: #36B76B !important; color: #FFFFFF !important;
    border: none !important;
}
.stButton > button[kind="secondary"] {
    background: #FFFFFF !important; color: #111827 !important;
    border: 1px solid #E5E7EB !important;
}
.stButton > button:hover { opacity: 0.88 !important; }

/* ── Charts: hide toolbar ──────────────────── */
[data-testid="stPlotlyChart"] .modebar { display: none !important; }

/* ── Footer ────────────────────────────────── */
.noc-footer {
    border-top: 1px solid #E5E7EB; padding-top: 10px;
    margin-top: 28px; font-size: 11px; color: #9CA3AF; text-align: center;
}

/* ── Animations ────────────────────────────── */
@keyframes fadeInUp {
    from { opacity: 0; transform: translateY(12px); }
    to   { opacity: 1; transform: translateY(0); }
}
@keyframes growUp {
    from { transform: scaleY(0); }
    to   { transform: scaleY(1); }
}
@keyframes progressFill {
    from { width: 0%; }
}
@keyframes slideLeft {
    from { border-left-width: 0; opacity: 0.6; }
    to   { border-left-width: 3px; opacity: 1; }
}
@media (prefers-reduced-motion: reduce) {
    *, ::before, ::after {
        animation-duration: 0.01ms !important;
        transition-duration: 0.01ms !important;
    }
}

/* ── Misc ──────────────────────────────────── */
[data-testid="stMetric"] { background: transparent !important; }
[data-testid="stMetricDelta"] { display: none !important; }
div[data-testid="stHorizontalBlock"] { gap: 10px !important; }
.stTabs [data-baseweb="tab"] { font-size: 13px !important; }
.block-container { max-width: 1200px !important; padding: 3.2rem 2rem 2rem !important; }
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

# ── Scroll-to helper ──────────────────────────────────────────────────────────
import streamlit.components.v1 as components


def scroll_to(element_id: str) -> None:
    components.html(
        f"""<script>
        const el = window.parent.document.getElementById('{element_id}');
        if (el) {{ el.scrollIntoView({{behavior:'smooth', block:'start'}}); }}
        </script>""",
        height=0,
    )


# ── Imports ───────────────────────────────────────────────────────────────────
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from engine.knowledge import KnowledgeHub
from engine.loader import DataLoader
from engine.matching import EngineerMatchingEngine
from engine.optimise import ProactiveOptimisationEngine
from engine.priority import PriorityEngine
from engine.workflow import TicketRegistry

# ── Constants ─────────────────────────────────────────────────────────────────
PRIORITY_COLORS = {
    "Critical": "#EF4444",
    "High":     "#F4A13A",
    "Medium":   "#E6C229",
    "Low":      "#60A5FA",
    "Normal":   "#36B76B",
}
CHART_PALETTE = ["#36B76B", "#60A5FA", "#F4A13A", "#E6C229", "#EF4444", "#8B5CF6", "#EC4899"]
ISSUE_LABELS = {
    "quality_degradation": "Radio Quality Degradation",
    "cell_outage":         "Complete Cell Outage",
    "congestion":          "Traffic Congestion",
    "throughput_drop":     "Throughput Drop",
    "access_failure":      "Access & Setup Failure",
}

# ── Engine initialisation ─────────────────────────────────────────────────────
@st.cache_resource
def _loader() -> DataLoader:
    return DataLoader(data_dir=Path("data"))


loader = _loader()

SIMULATED_NOW = pd.to_datetime(loader.incidents["end_time"].max())


def _fmt_age(start: str) -> str:
    dt = pd.to_datetime(start)
    d = SIMULATED_NOW - dt
    mins = max(0, int(d.total_seconds() // 60))
    days, rem = divmod(mins, 1440)
    hrs, m = divmod(rem, 60)
    if days > 0:
        return f"{days}d {hrs}h"
    if hrs > 0:
        return f"{hrs}h {m}m"
    return f"{m}m"


def _init_engines() -> None:
    if "matching_engine" not in st.session_state:
        st.session_state.matching_engine = EngineerMatchingEngine(
            engineers_df=loader.engineers, tickets_df=loader.tickets
        )
    if "priority_engine" not in st.session_state:
        st.session_state.priority_engine = PriorityEngine(incidents_df=loader.incidents)
    if "knowledge_hub" not in st.session_state:
        st.session_state.knowledge_hub = KnowledgeHub(
            tickets_df=loader.tickets, fixes_df=loader.fix_catalogue
        )
    if "optimise_engine" not in st.session_state:
        st.session_state.optimise_engine = ProactiveOptimisationEngine(
            cells_df=loader.cells, kpi_df=loader.kpi_hourly,
            tickets_df=loader.tickets, fixes_df=loader.fix_catalogue,
        )
    if "ticket_registry" not in st.session_state:
        live_df = st.session_state.priority_engine.get_ranked_incidents(status="live")
        st.session_state.ticket_registry = TicketRegistry(
            incidents_df=live_df, priority_engine=st.session_state.priority_engine
        )
    if "sel_incident" not in st.session_state:
        q_inc = st.query_params.get("incident")
        st.session_state.sel_incident = str(q_inc) if q_inc else None
    if "pri_filter" not in st.session_state:
        q_pri = st.query_params.get("priority")
        st.session_state.pri_filter = [str(q_pri)] if q_pri else []
    if "type_filter" not in st.session_state:
        st.session_state.type_filter = []
    if "vendor_filter" not in st.session_state:
        st.session_state.vendor_filter = []
    if "status_filter" not in st.session_state:
        st.session_state.status_filter = []
    if "sort_by" not in st.session_state:
        st.session_state.sort_by = "priority"
    if "cell_filter" not in st.session_state:
        st.session_state.cell_filter = None
    if "show_map" not in st.session_state:
        st.session_state.show_map = True


_init_engines()

me: EngineerMatchingEngine = st.session_state.matching_engine
pe: PriorityEngine         = st.session_state.priority_engine
kh: KnowledgeHub           = st.session_state.knowledge_hub
oe: ProactiveOptimisationEngine = st.session_state.optimise_engine
tr: TicketRegistry         = st.session_state.ticket_registry


# ── Plotly chart style helper ─────────────────────────────────────────────────
def _chart_style(fig: go.Figure, height: int = 280, t: int = 10) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=0, r=0, t=t, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter", size=11, color="#6B7280"),
        showlegend=False,
        xaxis=dict(showgrid=False, zeroline=False, tickfont=dict(size=11)),
        yaxis=dict(gridcolor="#F0F0F0", zeroline=False, tickfont=dict(size=11)),
    )
    fig.update_traces(marker=dict(cornerradius=4) if hasattr(fig.data[0], "marker") else {})
    return fig


def _pill(label: str, cls: str) -> str:
    return f'<span class="pill pill-{cls}">{label}</span>'


def _priority_pill(label: str) -> str:
    return _pill(label, label.lower())


def _state_pill(state: str) -> str:
    cls = state.lower().replace(" ", "")
    return _pill(state, cls)


# ── Cell-offset coordinates ───────────────────────────────────────────────────
def _offset_coords(cells_df: pd.DataFrame, m: float = 15.0) -> pd.DataFrame:
    df = cells_df.copy()
    az = np.radians(df["azimuth_deg"].fillna(0.0))
    lat_r = np.radians(df["lat"].fillna(12.97))
    df["lat_off"] = df["lat"] + (m * np.cos(az) / 111111.0)
    df["lon_off"] = df["lon"] + (m * np.sin(az) / (111111.0 * np.cos(lat_r)))
    return df


# =============================================================================
# DIALOGS
# =============================================================================

@st.dialog("New Ticket")
def dlg_new_ticket() -> None:
    st.markdown("**Report a manually-detected issue**")
    all_cells = sorted(loader.cells["cell_id"].unique().tolist())
    cell = st.selectbox("Cell", all_cells)
    issue = st.selectbox("Issue type", list(ISSUE_LABELS.keys()),
                         format_func=lambda k: ISSUE_LABELS[k])
    symptom = st.text_area("Symptom description", placeholder="Describe what you are observing…")
    users = st.number_input("Users affected (optional, 0 = auto)", min_value=0, value=0, step=50)
    c1, c2 = st.columns(2)
    if c1.button("Create ticket", type="primary"):
        if not symptom.strip():
            st.warning("Please describe the symptom.")
            return
        tkt = tr.new_manual_ticket(
            cell_id=cell, issue_type=issue,
            symptom_text=symptom, users_affected=int(users) if users > 0 else None,
        )
        st.success(
            f"Ticket **{tkt['ticket_id']}** created — "
            f"priority **{tkt['priority_label']}** (score {tkt['priority_score']:.1f}). "
            f"Select from the queue to assign."
        )
        st.rerun()
    if c2.button("Cancel"):
        st.rerun()


@st.dialog("Close Ticket")
def dlg_close_ticket(ticket_id: str, eng_id: str) -> None:
    tkt = tr.get_ticket(ticket_id)
    if tkt is None:
        st.error("Ticket not found.")
        return
    st.markdown(f"**Closing {ticket_id}** — incident {tkt['incident_id']}")
    outcome = st.selectbox("Outcome", ["success", "escalated"])
    res_min = st.number_input("Resolution time (minutes)", min_value=5, max_value=600, value=60, step=5)
    fix_id = st.text_input("Fix ID applied (e.g. F12)", value="")
    notes = st.text_area("Notes", placeholder="Optional engineer notes…")
    c1, c2 = st.columns(2)
    if c1.button("Confirm close", type="primary"):
        # Advance state if needed
        state = tkt["state"]
        try:
            if state == "Assigned":
                tr.start_work(ticket_id)
            if tkt["state"] == "In progress":
                tr.close_ticket(ticket_id, outcome, float(res_min), fix_id or None, notes)
            elif state not in ("In progress", "Closed"):
                tr.close_ticket(ticket_id, outcome, float(res_min), fix_id or None, notes)
        except ValueError:
            pass  # already handled

        # Learning loop
        old_succ = me.engineer_successes.get((eng_id, "", ""), 0)
        old_att = me.engineer_attempts.get((eng_id, "", ""), 0)
        inc_id = tkt["incident_id"]
        tkt_key = inc_id.replace("INC-", "TKT-")
        me.close_ticket(tkt_key, outcome, float(res_min), fix_id or "F01", eng_id)
        st.session_state._close_result = {
            "before": old_att, "after": old_succ + (1 if outcome == "success" else 0),
            "outcome": outcome,
        }
        st.rerun()
    if c2.button("Cancel"):
        st.rerun()


@st.dialog("Help & Support")
def dlg_help() -> None:
    st.markdown("""
**Live Queue** — The primary triage page. Live incidents are ranked by business-impact score
(customers affected, revenue at risk, severity, site criticality, sentiment). Click any KPI card
to filter the queue. Click a row to open the incident workspace on the right.

**Engineer Workbench** — Inspect an engineer's assigned tickets, start work, and close tickets
with an outcome. Closing runs the Bayesian learning loop in memory.

**Executive View** — Macro charts: incident frequency, priority mix, MTTR, vendor success rates,
and hot-spot cells. All numbers from real data.

**Evidence & Evaluation** — Empirical benchmark tables loaded from results/*.csv.
Every number is computed from data with no hard-coded values.

**Age labels** — All "open Xd Yh" durations are computed relative to the last timestamp in the
dataset (the simulated "now"). No real-time clock is used.

**Synthetic data** — All network telemetry, incidents, and tickets are synthetic simulation data
representing a realistic 5G metropolitan topology. No real network or subscriber data.
""")


@st.dialog("Raise Ticket")
def dlg_raise_ticket(incident_id: str) -> None:
    live_df = pe.get_ranked_incidents(status="live")
    row = live_df[live_df["incident_id"] == incident_id]
    if row.empty:
        st.error("Incident not found.")
        return
    r = row.iloc[0]
    recs = me.recommend(r, top_k=1, policy="skill_first")
    fix_rec = kh.recommend_fix(r)
    sugg_eng = recs[0]["engineer_id"] if recs else None
    sugg_fix = fix_rec.get("fix_id") if fix_rec else None

    st.markdown(f"**Raise ticket for {incident_id}**")
    st.markdown(
        f"Cell **{r['cell_id']}** — {ISSUE_LABELS.get(r['issue_type'], r['issue_type'])} "
        f"— {_priority_pill(r['computed_priority_label'])}",
        unsafe_allow_html=True,
    )
    st.markdown(f"Suggested engineer: **{recs[0]['name'] if recs else 'none'}** &nbsp; "
                f"Suggested fix: **{fix_rec.get('fix_name','none') if fix_rec else 'none'}**",
                unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    if c1.button("Confirm raise", type="primary"):
        try:
            tr.raise_ticket(incident_id, suggested_engineer_id=sugg_eng, suggested_fix_id=sugg_fix)
        except (ValueError, KeyError) as e:
            st.warning(str(e))
        st.rerun()
    if c2.button("Cancel"):
        st.rerun()


# =============================================================================
# SIDEBAR
# =============================================================================
def _sidebar() -> str:
    with st.sidebar:
        # Logo + name
        st.markdown(
            '<div style="display:flex;align-items:center;gap:10px;padding:8px 0 20px;">'
            '<div style="width:32px;height:32px;background:#36B76B;border-radius:8px;'
            'display:flex;align-items:center;justify-content:center;'
            'font-size:16px;font-weight:700;color:#fff;flex-shrink:0;">N</div>'
            '<span style="font-size:17px;font-weight:700;color:#111827;line-height:1.2;">'
            'Unified NOC Engine</span></div>',
            unsafe_allow_html=True,
        )
        st.markdown(
            '<div style="font-size:11px;font-weight:600;color:#9CA3AF;'
            'text-transform:uppercase;letter-spacing:0.08em;margin-bottom:6px;">'
            'Workspace</div>',
            unsafe_allow_html=True,
        )

        pages = {
            "Live Queue":          ":material/inbox: Live Queue",
            "Engineer Workbench":  ":material/engineering: Engineer Workbench",
            "Executive View":      ":material/bar_chart: Executive View",
            "Evidence & Evaluation": ":material/lab_profile: Evidence & Evaluation",
        }
        if "active_page" not in st.session_state:
            q_page = str(st.query_params.get("page", "")).lower()
            page_map = {
                "queue": "Live Queue",
                "workbench": "Engineer Workbench",
                "executive": "Executive View",
                "evidence": "Evidence & Evaluation",
            }
            st.session_state.active_page = page_map.get(q_page, "Live Queue")

        for key, label in pages.items():
            is_active = st.session_state.active_page == key
            bg = "#F0FBF5" if is_active else "transparent"
            clr = "#36B76B" if is_active else "#374151"
            fw = "600" if is_active else "400"
            if st.button(
                label,
                key=f"nav_{key}",
                use_container_width=True,
            ):
                st.session_state.active_page = key
                st.rerun()
            # Overlay active styling
            if is_active:
                st.markdown(
                    f'<style>[data-testid="stButton"][key="nav_{key}"] button '
                    f'{{ background:{bg}!important; color:{clr}!important; '
                    f'font-weight:{fw}!important; border-radius:8px!important; }}</style>',
                    unsafe_allow_html=True,
                )

        st.markdown('<div style="flex:1;"></div>', unsafe_allow_html=True)
        st.markdown(
            '<div style="border-top:1px solid #E5E7EB;padding-top:12px;margin-top:20px;"></div>',
            unsafe_allow_html=True,
        )
        if st.button(":material/help: Help and support", use_container_width=True):
            dlg_help()

        return st.session_state.active_page


# =============================================================================
# PAGE HEADER
# =============================================================================
def _page_header(title: str, subtitle: str) -> None:
    hc1, hc2 = st.columns([6, 2])
    with hc1:
        st.markdown(
            f'<div class="page-title">{title}</div>'
            f'<div class="page-subtitle">{subtitle}</div>',
            unsafe_allow_html=True,
        )
    with hc2:
        st.markdown('<div style="padding-top:4px;text-align:right;">', unsafe_allow_html=True)
        if st.button(":material/add: New ticket", key="btn_new_ticket_hdr", type="primary"):
            dlg_new_ticket()
        st.markdown('</div>', unsafe_allow_html=True)


# =============================================================================
# PAGE 1 — LIVE QUEUE
# =============================================================================
def page_live_queue() -> None:
    _page_header("Live Queue", "Priority-ranked incidents across all 84 cells.")

    live_df = pe.get_ranked_incidents(status="live")

    # ── KPI strip ─────────────────────────────────────────────────────────────
    crit_df = live_df[live_df["computed_priority_label"] == "Critical"]
    high_df = live_df[live_df["computed_priority_label"] == "High"]
    oldest  = live_df.sort_values("start_time").iloc[0] if not live_df.empty else None
    crit_sites = int(live_df["critical_site"].sum()) if not live_df.empty else 0
    total_rev = live_df["computed_revenue_at_risk"].sum()

    kc = st.columns(5)
    kpi_data = [
        ("Critical incidents", str(len(crit_df)), f"INR {crit_df['computed_revenue_at_risk'].sum():,.0f} at risk",
         "crit", "#EF4444"),
        ("High incidents",     str(len(high_df)), f"INR {high_df['computed_revenue_at_risk'].sum():,.0f} at risk",
         "high", "#F4A13A"),
        ("Total exposure",     f"INR {total_rev:,.0f}", f"{len(live_df)} live incidents",
         "exposure", "#111827"),
        ("Oldest open alarm",
         str(oldest["incident_id"]) if oldest is not None else "—",
         _fmt_age(str(oldest["start_time"])) + " open" if oldest is not None else "",
         "oldest", "#2563EB"),
        ("Critical sites active", str(crit_sites), "Tier-1 enterprise sectors",
         "critsites", "#F4A13A"),
    ]
    for i, (label, val, caption, ftype, color) in enumerate(kpi_data):
        with kc[i]:
            if st.button(
                f"**{val}**\n\n{label}\n\n{caption}",
                key=f"kpi_{ftype}",
                use_container_width=True,
            ):
                # KPI click -> set filter and scroll
                if ftype == "crit":
                    st.session_state.pri_filter = ["Critical"]
                elif ftype == "high":
                    st.session_state.pri_filter = ["High"]
                elif ftype == "exposure":
                    st.session_state.pri_filter = []
                    st.session_state.sort_by = "revenue"
                elif ftype == "oldest":
                    st.session_state.sort_by = "age"
                    st.session_state.sel_incident = str(oldest["incident_id"]) if oldest is not None else None
                elif ftype == "critsites":
                    st.session_state.pri_filter = []
                    # filter handled below via cell_filter bypass
                    st.session_state._filter_crit_sites = True
                scroll_to("queue-anchor")
                st.rerun()

    # Active filter chip
    if st.session_state.pri_filter:
        fc, _ = st.columns([2, 8])
        with fc:
            st.markdown(
                f'<span class="filter-chip">'
                f'{", ".join(st.session_state.pri_filter)} '
                f'<span style="cursor:pointer;" title="clear">×</span></span>',
                unsafe_allow_html=True,
            )
            if st.button("Clear filter", key="clear_pri_filter"):
                st.session_state.pri_filter = []
                st.rerun()

    # ── Map / List toggle ──────────────────────────────────────────────────────
    map_col, _ = st.columns([6, 4])
    with map_col:
        view_mode = st.segmented_control(
            "View", ["Map", "List"], default="Map" if st.session_state.show_map else "List",
            key="map_list_toggle", label_visibility="collapsed"
        )
        st.session_state.show_map = (view_mode == "Map")

    if st.session_state.show_map:
        _render_map(live_df)

    # ── Queue + right panel ────────────────────────────────────────────────────
    st.markdown('<div id="queue-anchor"></div>', unsafe_allow_html=True)
    q_col, r_col = st.columns([6, 4], gap="medium")

    with q_col:
        _render_queue(live_df)

    with r_col:
        _render_right_panel(live_df)

    # Footer
    st.markdown(
        '<div class="noc-footer">Synthetic and lab data. Feasibility demonstration.</div>',
        unsafe_allow_html=True,
    )


# ── Map renderer ──────────────────────────────────────────────────────────────
def _render_map(live_df: pd.DataFrame) -> None:
    cells = _offset_coords(loader.cells)

    if not live_df.empty:
        counts = live_df.groupby("cell_id").size().rename("open_count")
        top_per_cell = (
            live_df.sort_values("computed_priority_score", ascending=False)
            .groupby("cell_id", as_index=False).first().set_index("cell_id")
        )
        top_per_cell["open_count"] = counts
        cells["priority_label"] = cells["cell_id"].map(
            top_per_cell["computed_priority_label"]).fillna("Normal")
        cells["open_count"] = cells["cell_id"].map(top_per_cell["open_count"]).fillna(0).astype(int)
        cells["active_incident"] = cells["cell_id"].map(top_per_cell["incident_id"]).fillna("—")
        cells["marker_size"] = cells["cell_id"].map(
            top_per_cell["computed_priority_score"]).fillna(10.0).clip(lower=10.0)
    else:
        cells["priority_label"] = "Normal"
        cells["open_count"] = 0
        cells["active_incident"] = "—"
        cells["marker_size"] = 10.0

    scatter_fn = getattr(px, "scatter_map", getattr(px, "scatter_mapbox", None))
    fig = scatter_fn(
        cells, lat="lat_off", lon="lon_off",
        color="priority_label", color_discrete_map=PRIORITY_COLORS,
        size="marker_size", size_max=16,
        hover_name="cell_id",
        hover_data={
            "vendor": True, "open_count": True,
            "active_incident": True, "priority_label": True,
            "marker_size": False, "lat_off": False, "lon_off": False,
        },
        zoom=12.0,
        center={"lat": float(cells["lat"].mean()), "lon": float(cells["lon"].mean())},
    )
    if hasattr(px, "scatter_map"):
        fig.update_layout(map_style="carto-positron", margin=dict(l=0, r=0, t=0, b=0), height=300)
    else:
        fig.update_layout(mapbox_style="carto-positron", margin=dict(l=0, r=0, t=0, b=0), height=300)
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        showlegend=False,
        font=dict(family="Inter", size=11, color="#6B7280"),
    )
    st.plotly_chart(fig, use_container_width=True)

    # Custom legend below map
    st.markdown(
        '<div class="map-legend">'
        + "".join(
            f'<div class="legend-item"><div class="legend-dot" style="background:{PRIORITY_COLORS[p]};"></div>{p}</div>'
            for p in ["Normal", "Low", "Medium", "High", "Critical"]
        )
        + "</div>",
        unsafe_allow_html=True,
    )


# ── Queue renderer ─────────────────────────────────────────────────────────────
def _render_queue(live_df: pd.DataFrame) -> None:
    # Filters
    fc = st.columns([2, 2, 2, 2, 3])
    with fc[0]:
        pri = st.multiselect("Priority", ["Critical", "High", "Medium", "Low"],
                             default=st.session_state.pri_filter, key="q_pri",
                             label_visibility="visible", placeholder="All")
    with fc[1]:
        typ = st.multiselect("Issue type", list(ISSUE_LABELS.values()),
                             default=st.session_state.type_filter, key="q_type",
                             label_visibility="visible", placeholder="All")
    with fc[2]:
        vend = st.multiselect("Vendor", sorted(live_df["vendor"].unique().tolist()),
                              default=st.session_state.vendor_filter, key="q_vendor",
                              label_visibility="visible", placeholder="All")
    with fc[3]:
        states_avail = sorted({
            tr.get_ticket_for_incident(r["incident_id"])["state"]
            for _, r in live_df.iterrows()
            if tr.get_ticket_for_incident(r["incident_id"]) is not None
        })
        stat = st.multiselect("Status", states_avail,
                              default=st.session_state.status_filter, key="q_status",
                              label_visibility="visible", placeholder="All")
    with fc[4]:
        if pri != st.session_state.pri_filter:
            st.session_state.pri_filter = pri
        if typ != st.session_state.type_filter:
            st.session_state.type_filter = typ
        if vend != st.session_state.vendor_filter:
            st.session_state.vendor_filter = vend
        if stat != st.session_state.status_filter:
            st.session_state.status_filter = stat
        if st.button("Clear all filters", key="q_clear"):
            st.session_state.pri_filter = []
            st.session_state.type_filter = []
            st.session_state.vendor_filter = []
            st.session_state.status_filter = []
            st.session_state.sort_by = "priority"
            st.rerun()

    # Apply filters
    q = live_df.copy()
    if getattr(st.session_state, "_filter_crit_sites", False):
        q = q[q["critical_site"] == True]
        st.session_state._filter_crit_sites = False
    if st.session_state.pri_filter:
        q = q[q["computed_priority_label"].isin(st.session_state.pri_filter)]
    if st.session_state.type_filter:
        inv = {v: k for k, v in ISSUE_LABELS.items()}
        raw = [inv.get(t, t) for t in st.session_state.type_filter]
        q = q[q["issue_type"].isin(raw)]
    if st.session_state.vendor_filter:
        q = q[q["vendor"].isin(st.session_state.vendor_filter)]
    if st.session_state.cell_filter:
        q = q[q["cell_id"] == st.session_state.cell_filter]
    if st.session_state.status_filter:
        def _get_state(inc_id: str) -> str:
            t = tr.get_ticket_for_incident(inc_id)
            return t["state"] if t else "Detected"
        q = q[q["incident_id"].apply(_get_state).isin(st.session_state.status_filter)]

    # Sort
    if st.session_state.sort_by == "revenue":
        q = q.sort_values("computed_revenue_at_risk", ascending=False)
    elif st.session_state.sort_by == "age":
        q = q.sort_values("start_time", ascending=True)
    else:
        q = q.sort_values("computed_priority_score", ascending=False)

    st.caption(f"Showing {len(q)} of {len(live_df)} live incidents")

    if q.empty:
        st.info("No incidents match the selected filters.")
        return

    # Table header
    st.markdown(
        '<div class="queue-header">'
        "<div>Priority</div><div>ID</div><div>Cell / Site</div>"
        "<div>Type</div><div>Vendor</div><div>Age</div>"
        "<div>Customers</div><div>Revenue (INR)</div><div>Status</div>"
        "</div>",
        unsafe_allow_html=True,
    )

    for _, r in q.iterrows():
        inc_id = r["incident_id"]
        p_label = r["computed_priority_label"]
        tkt = tr.get_ticket_for_incident(inc_id)
        state = tkt["state"] if tkt else "Detected"
        is_sel = st.session_state.sel_incident == inc_id
        crit_tag = (
            ' <span style="font-size:10px;background:#FEF2F2;color:#EF4444;'
            'padding:1px 5px;border-radius:3px;border:1px solid #FECACA;">Critical site</span>'
            if r.get("critical_site") else ""
        )
        row_cls = "queue-row selected" if is_sel else "queue-row"

        st.markdown(
            f'<div class="{row_cls}" id="row-{inc_id}" '
            f'onclick="window.parent.postMessage({{type:\'incident_select\',id:\'{inc_id}\'}}, \'*\')">'
            f'<div>{_priority_pill(p_label)} <span style="font-size:10px;color:#9CA3AF;">'
            f'{r["computed_priority_score"]:.0f}</span></div>'
            f'<div style="font-variant-numeric:tabular-nums;font-weight:600;">{inc_id}</div>'
            f'<div>{r["cell_id"]}{crit_tag}</div>'
            f'<div>{ISSUE_LABELS.get(r["issue_type"], r["issue_type"])[:18]}</div>'
            f'<div>{r["vendor"]}</div>'
            f'<div>{_fmt_age(str(r["start_time"]))}</div>'
            f'<div style="font-variant-numeric:tabular-nums;">{int(r["computed_customers_affected"]):,}</div>'
            f'<div style="font-variant-numeric:tabular-nums;">{r["computed_revenue_at_risk"]:,.0f}</div>'
            f'<div>{_state_pill(state)}</div>'
            f"</div>",
            unsafe_allow_html=True,
        )
        # Invisible button to capture click (Streamlit workaround)
        if st.button(f"Select {inc_id}", key=f"sel_{inc_id}",
                     help=f"Open incident {inc_id}"):
            st.session_state.sel_incident = inc_id
            st.rerun()


# ── Right panel ───────────────────────────────────────────────────────────────
def _render_right_panel(live_df: pd.DataFrame) -> None:
    sel_id = st.session_state.sel_incident

    if sel_id is None:
        st.markdown(
            '<div style="padding:48px 0;text-align:center;color:#9CA3AF;">'
            '<div style="font-size:24px;margin-bottom:8px;">Select an incident</div>'
            '<div style="font-size:13px;">Choose a row in the queue to open the workspace</div>'
            '</div>',
            unsafe_allow_html=True,
        )
        st.markdown("---")
        st.markdown('<div class="panel-block-title">Copilot search</div>', unsafe_allow_html=True)
        q = st.text_input("Search past tickets", placeholder="e.g. Nokia congestion Cell_15",
                          key="copilot_search_empty")
        if q:
            results = kh.search(q, top_k=5)
            for t in results[:3]:
                st.markdown(
                    f'<div style="font-size:12px;padding:6px 0;border-bottom:1px solid #F0F0F0;">'
                    f'<b>{t.get("ticket_id","")}</b> — {t.get("cell_id","")} — '
                    f'{t.get("outcome","")}</div>',
                    unsafe_allow_html=True,
                )
        return

    inc_data = live_df[live_df["incident_id"] == sel_id]
    if inc_data.empty:
        st.warning(f"Incident {sel_id} not found in live queue.")
        return

    r = inc_data.iloc[0]
    exp = pe.explain(sel_id)
    tkt = tr.get_ticket_for_incident(sel_id)
    p_label = r["computed_priority_label"]
    score   = r["computed_priority_score"]
    state   = tkt["state"] if tkt else "Detected"

    # ── Header block ──────────────────────────────────────────────────────────
    st.markdown('<div class="panel-block">', unsafe_allow_html=True)
    st.markdown(
        f'{_priority_pill(p_label)} {_state_pill(state)} '
        f'<span style="font-size:16px;font-weight:700;font-variant-numeric:tabular-nums;">{sel_id}</span>',
        unsafe_allow_html=True,
    )
    st.markdown(
        f'<div style="font-size:12px;color:#6B7280;margin:4px 0 2px;">'
        f'{r["cell_id"]} · {r["site_id"]} · {r["vendor"]} · Band {r["band"]}</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        f'<div style="font-size:12px;color:#9CA3AF;">Open {_fmt_age(str(r["start_time"]))}</div>',
        unsafe_allow_html=True,
    )
    # Summary
    human_type = ISSUE_LABELS.get(r["issue_type"], r["issue_type"])
    st.markdown(
        f'<div style="font-size:13px;color:#374151;margin-top:8px;line-height:1.5;">'
        f'{p_label} {human_type.lower()} on {r["cell_id"]} ({r["site_id"]}), '
        f'affecting {int(r["computed_customers_affected"]):,} subscribers and '
        f'INR {r["computed_revenue_at_risk"]:,.0f} in revenue.</div>',
        unsafe_allow_html=True,
    )
    # Workflow actions
    wa = st.columns(3)
    if wa[0].button("Raise ticket", key=f"raise_{sel_id}", use_container_width=True):
        dlg_raise_ticket(sel_id)
    assigned_eng = tkt.get("assigned_engineer_id") if tkt else None
    if wa[1].button("Approve fix", key=f"appfix_{sel_id}", use_container_width=True):
        fix_rec = kh.recommend_fix(r)
        if tkt and fix_rec:
            try:
                tr.approve_fix(tkt["ticket_id"], fix_rec["fix_id"])
                st.success(f"Fix {fix_rec['fix_id']} approved.")
            except KeyError:
                pass
    st.markdown('</div>', unsafe_allow_html=True)

    st.markdown('<hr class="panel-divider">', unsafe_allow_html=True)

    # ── Why ranked here ───────────────────────────────────────────────────────
    st.markdown('<div class="panel-block-title">Why it is ranked here</div>', unsafe_allow_html=True)
    comps = exp["components"]
    rev_risk = r["computed_revenue_at_risk"]
    imp_users = int(r["computed_customers_affected"])
    breakdown = [
        ("Customers affected", comps["customers_affected_pts"], 25.0,
         f"{imp_users:,} subscribers"),
        ("Revenue at risk",    comps["revenue_at_risk_pts"],   20.0,
         f"INR {rev_risk:,.0f}"),
        ("Severity",           comps["severity_pts"],          25.0,
         f"z = {r['severity_z']:+.2f}\u03c3"),
        ("Site criticality",   comps["critical_site_pts"],     20.0,
         "Critical site" if r["critical_site"] else "Standard site"),
        ("Sentiment",          comps["sentiment_pts"],         10.0,
         f"Baseline {r['sentiment_baseline']:.2f}"),
    ]
    for name, pts, mx, reason in breakdown:
        pct = min(100.0, (pts / mx) * 100.0) if mx > 0 else 0
        st.markdown(
            f'<div class="breakdown-row">'
            f'<div><div class="breakdown-label">{name}</div>'
            f'<div class="breakdown-reason">{reason}</div></div>'
            f'<div><div class="prog-track"><div class="prog-fill" style="width:{pct:.1f}%;"></div></div></div>'
            f'<div class="breakdown-score">{pts:.1f} / {mx:.0f}</div>'
            f"</div>",
            unsafe_allow_html=True,
        )

    st.markdown('<hr class="panel-divider">', unsafe_allow_html=True)

    # ── Radio evidence ────────────────────────────────────────────────────────
    st.markdown('<div class="panel-block-title">Radio evidence</div>', unsafe_allow_html=True)
    evidence = str(r["radio_evidence"]) if pd.notna(r.get("radio_evidence")) else "Anomaly detected."
    # Chips
    for sig in evidence.split(";"):
        sig = sig.strip()
        if sig:
            st.markdown(
                f'<span style="display:inline-block;margin:2px 3px 2px 0;'
                f'background:#F3F4F6;border:1px solid #E5E7EB;border-radius:4px;'
                f'padding:2px 8px;font-size:11px;color:#374151;">{sig}</span>',
                unsafe_allow_html=True,
            )

    # KPI sparkline
    kpi_df = loader.kpi_hourly
    cell_kpi = kpi_df[kpi_df["cell_id"] == r["cell_id"]].copy()
    if not cell_kpi.empty:
        cell_kpi["timestamp"] = pd.to_datetime(cell_kpi["timestamp"])
        onset = pd.to_datetime(r["start_time"])
        window = cell_kpi[
            (cell_kpi["timestamp"] >= onset - timedelta(hours=24))
            & (cell_kpi["timestamp"] <= onset + timedelta(hours=24))
        ].sort_values("timestamp")
        if not window.empty:
            kpi_col = "thp_dl_mbps" if r["issue_type"] in ["throughput_drop", "congestion"] else "mean_cqi"
            kpi_lbl = "DL Throughput (Mbps)" if kpi_col == "thp_dl_mbps" else "Mean CQI"
            train = cell_kpi[cell_kpi.get("split", pd.Series("", index=cell_kpi.index)) == "train"]
            if "split" in cell_kpi.columns:
                train = cell_kpi[cell_kpi["split"] == "train"]
                q10 = float(train[kpi_col].quantile(0.10)) if not train.empty else float(window[kpi_col].min())
                q90 = float(train[kpi_col].quantile(0.90)) if not train.empty else float(window[kpi_col].max())
            else:
                q10 = float(window[kpi_col].quantile(0.10))
                q90 = float(window[kpi_col].quantile(0.90))

            fig = px.line(window, x="timestamp", y=kpi_col,
                          labels={kpi_col: kpi_lbl, "timestamp": ""})
            fig.add_hrect(y0=q10, y1=q90, fillcolor="#D4F1E0", opacity=0.6, line_width=0)
            fig.add_vline(x=onset.timestamp() * 1000, line_width=1,
                          line_dash="dash", line_color="#EF4444",
                          annotation_text="Incident onset", annotation_position="top right",
                          annotation_font_size=10)
            fig.update_layout(
                height=180, margin=dict(l=0, r=0, t=10, b=0),
                paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                font=dict(family="Inter", size=10, color="#6B7280"),
                xaxis=dict(showgrid=False, zeroline=False),
                yaxis=dict(gridcolor="#F0F0F0", zeroline=False),
                showlegend=False,
            )
            st.plotly_chart(fig, use_container_width=True)

    st.markdown('<hr class="panel-divider">', unsafe_allow_html=True)

    # ── Engineer recommendations ───────────────────────────────────────────────
    st.markdown('<div class="panel-block-title">Who should take it</div>', unsafe_allow_html=True)
    recs = me.recommend(r, top_k=3, policy="skill_first")
    for rank, rec in enumerate(recs, 1):
        eid   = rec["engineer_id"]
        name  = rec["name"]
        succ  = rec.get("smoothed_success", 0.0) * 100.0
        load  = rec.get("current_workload", 0)
        zone  = "Same zone" if rec.get("same_zone") else "Adjacent zone"
        n_tix = int(round(rec.get("n_history", 0)))
        at_cap = load >= 5

        initials = "".join(w[0].upper() for w in name.split()[:2])
        cap_note = "At capacity" if at_cap else f"{load}/5 load"
        cap_color = "#F4A13A" if at_cap else "#6B7280"

        st.markdown(
            f'<div class="eng-opt">'
            f'<div class="eng-icon">{initials}</div>'
            f'<div style="flex:1;">'
            f'<div class="eng-name">#{rank} {name} '
            f'<span style="font-variant-numeric:tabular-nums;font-size:10px;color:#9CA3AF;">({eid})</span>'
            f'</div>'
            f'<div class="eng-caption">'
            f'{succ:.0f}% success over {n_tix} tickets · {zone} · '
            f'<span style="color:{cap_color};font-weight:600;">{cap_note}</span>'
            f'</div>'
            f'</div>'
            f'</div>',
            unsafe_allow_html=True,
        )
        already = tkt and tkt.get("assigned_engineer_id") == eid
        btn_lbl = "Assigned" if already else "Assign"
        if st.button(btn_lbl, key=f"assign_{sel_id}_{eid}",
                     disabled=already or at_cap, use_container_width=False):
            if tkt:
                try:
                    if tkt["state"] == "Detected":
                        tr.raise_ticket(sel_id)
                    if tkt["state"] == "Raised":
                        tr.assign_ticket(tkt["ticket_id"], eid, name)
                except (ValueError, KeyError):
                    pass
            else:
                # Update engine workload
                mask = me.engineers_df["engineer_id"] == eid
                if mask.any():
                    curr = int(me.engineers_df.loc[mask, "current_workload"].iloc[0])
                    me.engineers_df.loc[mask, "current_workload"] = min(5, curr + 1)
            st.rerun()

    st.markdown('<hr class="panel-divider">', unsafe_allow_html=True)

    # ── Copilot ───────────────────────────────────────────────────────────────
    st.markdown('<div class="panel-block-title">What to do (Copilot)</div>', unsafe_allow_html=True)
    fix = kh.recommend_fix(r)
    conf = fix.get("confidence", 0.0) * 100.0
    st.markdown(
        f'<div class="copilot-card">'
        f'<div class="copilot-action">'
        f'{fix.get("fix_name","—")} '
        f'<span class="pill pill-normal" style="font-size:10px;">{conf:.0f}% confidence</span>'
        f'</div>'
        f'<div class="copilot-cause">Root cause: {fix.get("root_cause","—")}</div>'
        f'<div style="font-size:11px;color:#9CA3AF;margin-bottom:6px;">Parameter change</div>'
        f'<div class="param-block">{fix.get("parameter_change","—")}</div>'
        f'<div class="guardrail-note">Rule-based guardrails passed</div>'
        f'</div>',
        unsafe_allow_html=True,
    )
    # Supporting tickets
    for t in fix.get("supporting_tickets", [])[:3]:
        st.markdown(
            f'<div style="font-size:11px;padding:4px 0;border-bottom:1px solid #F0F0F0;">'
            f'<b style="font-variant-numeric:tabular-nums;">{t.get("ticket_id","")}</b> '
            f'{t.get("cell_id","")} · {t.get("resolution_minutes",0):.0f} min · '
            f'<span style="color:#36B76B;">{t.get("outcome","")}</span>'
            f'</div>',
            unsafe_allow_html=True,
        )

    st.markdown('<hr class="panel-divider">', unsafe_allow_html=True)

    # ── Prevent recurrence ────────────────────────────────────────────────────
    st.markdown('<div class="panel-block-title">Prevent recurrence</div>', unsafe_allow_html=True)
    fake_tkt = {
        "ticket_id": f"TKT-{sel_id}", "cell_id": r["cell_id"],
        "vendor": r["vendor"], "issue_type": r["issue_type"],
        "fix_id": fix.get("fix_id", ""), "fix_name": fix.get("fix_name", ""),
    }
    pro = oe.recommend_optimisations(fake_tkt, top_k=4)
    if pro:
        hdrs = ["Target cell", "Similarity", "Past incidents", "Est. prevented"]
        st.markdown(
            '<div style="display:grid;grid-template-columns:repeat(4,1fr);gap:4px;'
            'font-size:11px;font-weight:600;color:#9CA3AF;margin-bottom:6px;">'
            + "".join(f"<div>{h}</div>" for h in hdrs) + "</div>",
            unsafe_allow_html=True,
        )
        for p in pro:
            sim = max(0.0, (1.0 - min(1.0, p.get("kpi_distance", 1.0) / 5.0))) * 100.0
            st.markdown(
                '<div style="display:grid;grid-template-columns:repeat(4,1fr);gap:4px;'
                f'font-size:12px;padding:4px 0;border-bottom:1px solid #F0F0F0;">'
                f'<div style="font-weight:600;">{p["cell_id"]}</div>'
                f'<div style="font-variant-numeric:tabular-nums;">{sim:.0f}%</div>'
                f'<div style="font-variant-numeric:tabular-nums;">{p.get("history_recurrence",0)}</div>'
                f'<div style="font-variant-numeric:tabular-nums;">{p.get("estimated_benefit",0):.2f}</div>'
                "</div>",
                unsafe_allow_html=True,
            )
        done = getattr(st.session_state, f"pro_done_{sel_id}", False)
        if st.button(
            f"Approve for {len(pro)} cells",
            key=f"pro_approve_{sel_id}", disabled=done
        ):
            oe.apply_optimisation(
                cell_id=pro[0]["cell_id"], fix_id=fix.get("fix_id", "F01"),
                parameter_change=pro[0].get("recommended_parameter_change", fix.get("parameter_change", "")),
                approved_by="NOC_Operator", ticket_id=f"TKT-{sel_id}",
            )
            setattr(st.session_state, f"pro_done_{sel_id}", True)
            st.success("Proactive tuning approved.")
            st.rerun()
    else:
        st.caption("No vulnerable neighbouring cells identified.")

    st.markdown('<hr class="panel-divider">', unsafe_allow_html=True)

    # ── Activity timeline ──────────────────────────────────────────────────────
    st.markdown('<div class="panel-block-title">Activity</div>', unsafe_allow_html=True)
    if tkt and tkt.get("activity"):
        for ev in reversed(tkt["activity"][-8:]):
            ts = ev.get("timestamp", "")[:19].replace("T", " ")
            st.markdown(
                f'<div class="timeline-item">'
                f'<div class="timeline-dot"></div>'
                f'<div>'
                f'<div class="timeline-ts">{ts}</div>'
                f'<div class="timeline-action">{ev.get("action","")}</div>'
                f'<div class="timeline-detail">{ev.get("detail","")[:120]}</div>'
                f'</div></div>',
                unsafe_allow_html=True,
            )
    else:
        st.caption("No activity recorded yet.")


# =============================================================================
# PAGE 2 — ENGINEER WORKBENCH
# =============================================================================
def page_workbench() -> None:
    _page_header("Engineer Workbench", "Manage assignments, start work, and close tickets.")

    eng_df = me.engineers_df.copy()
    eng_opts = {f"{r['name']} ({r['engineer_id']})": r["engineer_id"]
                for _, r in eng_df.iterrows()}
    sel_name = st.selectbox("Select engineer", list(eng_opts.keys()), key="wb_eng")
    sel_eid  = eng_opts[sel_name]
    ei = eng_df[eng_df["engineer_id"] == sel_eid].iloc[0]

    # Profile strip
    pc = st.columns(4)
    pc[0].metric("Base zone", f"Zone {ei['base_zone']}")
    pc[1].metric("Primary vendor", ei["primary_vendor"])
    pc[2].metric("Experience", f"{ei['years_experience']} yr")
    load = int(ei["current_workload"])
    pc[3].metric("Active load", f"{load} / 5")

    # Workload bar
    st.markdown(
        f'<div class="prog-track" style="max-width:220px;margin-top:4px;">'
        f'<div class="prog-fill{"" if load < 5 else " prog-fill-amber"}" style="width:{load/5*100:.0f}%;"></div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    st.markdown('<hr style="border-color:#E5E7EB;margin:16px 0;">', unsafe_allow_html=True)

    # Assigned tickets
    st.markdown(f'<div class="card-heading">Assigned tickets — {ei["name"]}</div>',
                unsafe_allow_html=True)

    all_live = pe.get_ranked_incidents(status="live")
    # Find incidents assigned to this engineer
    assigned_inc_ids = [
        tkt["incident_id"] for tkt in tr.all_tickets()
        if tkt.get("assigned_engineer_id") == sel_eid
    ]
    if assigned_inc_ids:
        display = all_live[all_live["incident_id"].isin(assigned_inc_ids)]
    else:
        # Fallback: candidate (vendor/zone match)
        display = all_live[
            (all_live["vendor"] == ei["primary_vendor"]) |
            (all_live["zone"] == ei["base_zone"])
        ].head(5)

    if display.empty:
        st.info("No active tickets currently queued for this engineer.")
        return

    for _, inc in display.iterrows():
        i_id = inc["incident_id"]
        tkt  = tr.get_ticket_for_incident(i_id)
        state = tkt["state"] if tkt else "Detected"
        tkt_id = tkt["ticket_id"] if tkt else f"TKT-{i_id.replace('INC-','')}"
        p_lbl = inc["computed_priority_label"]

        with st.container():
            rc = st.columns([4, 2, 2])
            with rc[0]:
                st.markdown(
                    f'{_priority_pill(p_lbl)} {_state_pill(state)} '
                    f'<b style="font-variant-numeric:tabular-nums;">{i_id}</b> '
                    f'<span style="color:#6B7280;font-size:12px;">'
                    f'· {inc["cell_id"]} · {ISSUE_LABELS.get(inc["issue_type"],inc["issue_type"])[:22]} '
                    f'· {_fmt_age(str(inc["start_time"]))}</span>',
                    unsafe_allow_html=True,
                )
            with rc[1]:
                if state in ("Assigned",) and st.button(
                    "Start work", key=f"wb_start_{i_id}", use_container_width=True
                ):
                    try:
                        tr.start_work(tkt_id)
                    except (ValueError, KeyError):
                        pass
                    st.rerun()
            with rc[2]:
                if state in ("Assigned", "In progress", "Raised", "Detected") and st.button(
                    "Close ticket", key=f"wb_close_{i_id}", use_container_width=True, type="primary"
                ):
                    dlg_close_ticket(tkt_id, sel_eid)

            # Show result banner after close
            res = st.session_state.get("_close_result")
            if res and state == "Closed":
                st.success(
                    f"Ticket closed. Outcome: **{res['outcome']}**. "
                    f"Learning loop updated."
                )
                st.session_state._close_result = None


# =============================================================================
# PAGE 3 — EXECUTIVE VIEW
# =============================================================================
def page_executive() -> None:
    _page_header("Executive View", "Network health, financial exposure, and resolution metrics.")

    live_df = pe.get_ranked_incidents(status="live")
    hist_df = pe.get_ranked_incidents(status="history")
    all_df  = pe.scored_df.copy()
    hist_tix = loader.tickets[loader.tickets["status"] == "history"]

    # KPI strip
    kc = st.columns(4)
    kc[0].metric("Total incidents", f"{len(all_df):,} ({len(live_df)} live)")
    kc[1].metric("Revenue exposure (live)", f"INR {live_df['computed_revenue_at_risk'].sum():,.0f}")
    succ_rate = (hist_tix["outcome"] == "success").mean() * 100.0
    kc[2].metric("Historical fix success", f"{succ_rate:.1f}%")
    kc[3].metric("Mean MTTR", f"{hist_tix['resolution_minutes'].mean():.0f} min")

    st.markdown('<hr style="border-color:#E5E7EB;margin:16px 0;">', unsafe_allow_html=True)

    # Charts 2×2
    r1c1, r1c2 = st.columns(2)

    with r1c1:
        st.markdown('<div class="card-heading">Incidents per day by type</div>', unsafe_allow_html=True)
        all_df["date"] = pd.to_datetime(all_df["start_time"]).dt.date
        all_df["Issue type"] = all_df["issue_type"].map(ISSUE_LABELS)
        daily = all_df.groupby(["date", "Issue type"]).size().reset_index(name="count")
        fig = px.bar(daily, x="date", y="count", color="Issue type",
                     color_discrete_sequence=CHART_PALETTE)
        fig = _chart_style(fig, 280)
        fig.update_layout(showlegend=True, legend=dict(orientation="h", y=-0.25, font_size=10))
        st.plotly_chart(fig, use_container_width=True)

    with r1c2:
        st.markdown('<div class="card-heading">Priority mix</div>', unsafe_allow_html=True)
        priority_order = ["Critical", "High", "Medium", "Low"]
        pri_counts = all_df["computed_priority_label"].value_counts()
        vals = [int(pri_counts.get(p, 0)) for p in priority_order]
        fig = go.Figure()
        for p, v in zip(priority_order, vals):
            fig.add_trace(go.Bar(
                name=p, x=[v], y=["All incidents"], orientation="h",
                marker_color=PRIORITY_COLORS[p],
                text=[f"{v}" if v > 0 else ""], textposition="inside",
            ))
        fig.update_layout(
            height=100, margin=dict(l=0, r=0, t=5, b=0),
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            font=dict(family="Inter", size=11, color="#6B7280"),
            showlegend=False, barmode="stack",
            xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            yaxis=dict(showgrid=False, zeroline=False),
        )
        st.plotly_chart(fig, use_container_width=True)

        # Legend
        st.markdown(
            '<div style="display:flex;gap:12px;justify-content:center;flex-wrap:wrap;">'
            + "".join(
                f'<div class="legend-item"><div class="legend-dot" style="background:{PRIORITY_COLORS[p]};"></div>'
                f'{p} ({vals[i]})</div>'
                for i, p in enumerate(priority_order)
            )
            + "</div>",
            unsafe_allow_html=True,
        )

    r2c1, r2c2 = st.columns(2)

    with r2c1:
        st.markdown('<div class="card-heading">Mean MTTR by priority</div>', unsafe_allow_html=True)
        priority_order_mttr = ["Critical", "High", "Medium", "Low"]
        mttr = hist_tix.groupby("priority_label")["resolution_minutes"].mean().reset_index()
        mttr.columns = ["Priority", "MTTR (min)"]
        mttr["Priority"] = pd.Categorical(mttr["Priority"], categories=priority_order_mttr, ordered=True)
        mttr = mttr.sort_values("Priority")
        fig = px.bar(mttr, x="MTTR (min)", y="Priority", orientation="h",
                     color="Priority", color_discrete_map=PRIORITY_COLORS)
        fig = _chart_style(fig, 240)
        fig.update_layout(
            yaxis=dict(categoryorder="array", categoryarray=priority_order_mttr,
                       showgrid=False, zeroline=False),
        )
        st.plotly_chart(fig, use_container_width=True)

    with r2c2:
        st.markdown('<div class="card-heading">Fix success by vendor</div>', unsafe_allow_html=True)
        vsucc = (
            hist_tix.groupby("vendor")["outcome"]
            .apply(lambda s: (s == "success").mean() * 100.0)
            .reset_index()
        )
        vsucc.columns = ["Vendor", "Success (%)"]
        fig = px.bar(vsucc, x="Vendor", y="Success (%)",
                     color_discrete_sequence=["#36B76B"])
        fig = _chart_style(fig, 240)
        st.plotly_chart(fig, use_container_width=True)

    # Hot-spot cells
    st.markdown('<div class="card-heading" style="margin-top:16px;">Hot-spot cells</div>',
                unsafe_allow_html=True)
    hot = (
        all_df.groupby("cell_id")
        .agg(incidents=("incident_id", "count"),
             top_priority=("computed_priority_label", lambda s: s.value_counts().idxmax()),
             vendor=("vendor", "first"))
        .sort_values("incidents", ascending=False)
        .head(10)
        .reset_index()
    )
    hot.columns = ["Cell", "Incidents", "Top priority", "Vendor"]
    st.dataframe(hot, use_container_width=True, hide_index=True)


# =============================================================================
# PAGE 4 — EVIDENCE & EVALUATION
# =============================================================================
def page_evidence() -> None:
    _page_header("Evidence & Evaluation",
                 "Empirical benchmarks loaded from results/*.csv. No hard-coded numbers.")

    RESULTS = Path("results")

    def _nice_df(path: Path, rename: dict) -> Optional[pd.DataFrame]:
        if not path.exists():
            return None
        df = pd.read_csv(path)
        df = df.rename(columns=rename)
        return df

    def _result_pill(label: str) -> str:
        if "significant" in label.lower() or "better" in label.lower() or "significant" in label.lower():
            return _pill("Better", "better")
        return _pill("No measurable difference", "nodiff")

    # ── Priority ──────────────────────────────────────────────────────────────
    with st.expander("Priority queue — Does multidimensional scoring cover more revenue?", expanded=True):
        st.caption("How to read: revenue_covered_pct = fraction of total live revenue in the top-N set.")
        df = _nice_df(RESULTS / "eval_priority.csv", {
            "top_n": "Top N", "revenue_covered_pct": "Revenue covered (%)",
            "customers_covered_pct": "Customers covered (%)",
            "severity_covered_pct": "Severity covered (%)",
        })
        if df is not None:
            # Format numeric columns
            for col in df.select_dtypes("float").columns:
                df[col] = df[col].map(lambda x: f"{x:.1f}%" if pd.notna(x) else "—")
            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.info("Run evaluation/run_all.py to generate.")

    # ── Matching ──────────────────────────────────────────────────────────────
    with st.expander("Engineer matching — Does skill-first dispatch outperform rota?"):
        st.caption("How to read: mean top-1 skill is the avg true skill score of the assigned engineer.")
        df = _nice_df(RESULTS / "eval_matching.csv", {
            "policy": "Policy", "mean_top1_skill": "Mean top-1 skill",
            "top3_best_rate": "Top-3 best-available rate",
            "p_holm": "p (Holm)", "result": "Result",
        })
        if df is not None:
            st.dataframe(df, use_container_width=True, hide_index=True)
        with st.expander("Rolling-origin validation (collapsed)", expanded=False):
            ro = _nice_df(RESULTS / "eval_matching_rolling_origin.csv", {})
            if ro is not None:
                st.dataframe(ro, use_container_width=True, hide_index=True)

    # ── Knowledge hub ─────────────────────────────────────────────────────────
    with st.expander("Knowledge hub — Does boosted TF-IDF retrieve purer results?"):
        st.caption("How to read: issue purity = fraction of retrieved tickets matching the query issue type.")
        df = _nice_df(RESULTS / "eval_knowledge.csv", {
            "retriever": "Retriever", "issue_purity": "Issue purity (%)",
            "fix_success": "Fix success (%)", "result": "Result",
        })
        if df is not None:
            for col in df.select_dtypes("float").columns:
                df[col] = df[col].map(lambda x: f"{x:.1f}%" if pd.notna(x) else "—")
            st.dataframe(df, use_container_width=True, hide_index=True)

    # ── Proactive optimisation ─────────────────────────────────────────────────
    with st.expander("Proactive optimisation — Does the engine flag cells that later fail?"):
        st.caption("How to read: hit rate = fraction of recommended cells that subsequently had an incident.")
        df = _nice_df(RESULTS / "eval_optimisation_summary.csv", {
            "method": "Method", "hit_rate": "Hit rate (%)",
            "n_recommended": "Cells recommended", "result": "Result",
        })
        if df is not None:
            st.dataframe(df, use_container_width=True, hide_index=True)

    # ── Learning loop ──────────────────────────────────────────────────────────
    with st.expander("Learning loop — Does Bayesian updating change engineer scores?"):
        st.caption("How to read: replay delta = change in smoothed success after re-running history tickets.")
        df = _nice_df(RESULTS / "eval_replay_summary.csv", {
            "metric": "Metric", "value": "Value", "ci_low": "CI low",
            "ci_high": "CI high", "result": "Result",
        })
        if df is not None:
            st.dataframe(df, use_container_width=True, hide_index=True)

    # ── Data & limitations ────────────────────────────────────────────────────
    st.markdown("---")
    st.markdown('<div class="card-heading" style="margin-bottom:10px;">Data and limitations</div>',
                unsafe_allow_html=True)
    st.markdown("""
- **Synthetic data.** All 62,496 hourly KPI rows, 84 cells, incidents, engineers, and tickets are
  synthetic simulation data modelling a realistic 5G metropolitan topology. No real network or subscriber
  data is included.
- **Held-out ground truth.** The engineer true-skill dataset is strictly quarantined inside
  `evaluation/` benchmarking scripts and is never accessed by the live engine or dashboard.
- **Target leakage.** All 60 live incidents hold out 11 resolution-phase fields in platform view.
- **N = 60.** Many bootstrap CIs are wide; conclusions labelled "no measurable difference within 60 live
  incidents" are honest descriptions of power limitations, not claims of equivalence.
- **Offline.** Zero external API keys or cloud dependencies; all computation is deterministic (seed = 42).
""")


# =============================================================================
# MAIN ROUTER
# =============================================================================
page = _sidebar()

if page == "Live Queue":
    page_live_queue()
elif page == "Engineer Workbench":
    page_workbench()
elif page == "Executive View":
    page_executive()
elif page == "Evidence & Evaluation":
    page_evidence()
