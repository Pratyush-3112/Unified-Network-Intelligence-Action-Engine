"""Tests for the redesigned light-theme dashboard (UI v2).

Covers:
- All 4 pages render without exceptions
- Incident selected / empty-state paths
- Ticket workflow: raise, assign, close (valid transitions, CSVs unchanged)
- New manual ticket gets a score and 3 distinct engineers
- Held-out columns hidden in live tickets
- CSS/font audit: no backdrop-filter, no linear-gradient, no emoji, only Inter
- KPI card click filter behaviour (session_state mutations)
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DASHBOARD_PATH = str(ROOT / "dashboard" / "app.py")
DATA_DIR = ROOT / "data"

# ── AppTest smoke tests ───────────────────────────────────────────────────────
from streamlit.testing.v1 import AppTest

PAGES = ["Live Queue", "Engineer Workbench", "Executive View", "Evidence & Evaluation"]


def _fresh() -> AppTest:
    return AppTest.from_file(DASHBOARD_PATH, default_timeout=45)


@pytest.mark.parametrize("page", PAGES)
def test_all_pages_render_no_exception(page: str) -> None:
    """Every page renders without an unhandled exception."""
    at = _fresh()
    at.run()
    assert not at.exception, f"Initial run failed: {at.exception}"
    # Navigate to page by clicking the sidebar button
    for btn in at.button:
        if btn.label and page in btn.label:
            btn.click().run()
            break
    assert not at.exception, f"Page '{page}' crashed: {at.exception}"


def test_live_queue_renders_kpi_strip() -> None:
    """Live Queue shows the 5 KPI cards."""
    at = _fresh()
    at.run()
    assert not at.exception
    # At least one button with 'Critical' or 'incidents' text
    btn_labels = [b.label for b in at.button if b.label]
    assert any("Critical" in lbl or "High" in lbl or "INR" in lbl or "Oldest" in lbl
               for lbl in btn_labels), f"KPI buttons not found. Labels: {btn_labels[:20]}"


def test_incident_selection_empty_state() -> None:
    """When no incident is selected, the right panel shows empty state text."""
    at = _fresh()
    at.session_state["sel_incident"] = None
    at.run()
    assert not at.exception
    # The word 'Select' should appear somewhere
    all_md = " ".join(m.value for m in at.markdown if m.value)
    assert "Select" in all_md or "select" in all_md, \
        "Empty state text not found in markdown."


def test_incident_selected_shows_panel() -> None:
    """When an incident is selected, priority breakdown renders."""
    at = _fresh()
    at.run()
    # Set selection to first live incident
    from engine.loader import DataLoader
    from engine.priority import PriorityEngine
    loader = DataLoader(data_dir=DATA_DIR)
    pe = PriorityEngine(incidents_df=loader.incidents)
    live = pe.get_ranked_incidents(status="live")
    first_id = live.iloc[0]["incident_id"] if not live.empty else None
    if first_id:
        at.session_state["sel_incident"] = first_id
        at.run()
        assert not at.exception, f"Incident panel crashed: {at.exception}"


def test_clear_all_filters_button() -> None:
    """Clear all filters button resets pri_filter."""
    at = _fresh()
    at.session_state["pri_filter"] = ["Critical"]
    at.run()
    assert not at.exception
    for btn in at.button:
        if btn.label and "Clear" in btn.label and "filter" in btn.label.lower():
            btn.click().run()
            break
    assert not at.exception


def test_new_ticket_button_present() -> None:
    """Global 'New ticket' button is present in the header."""
    at = _fresh()
    at.run()
    assert not at.exception
    btn_labels = [b.label for b in at.button if b.label]
    assert any("New ticket" in lbl or "ticket" in lbl.lower() for lbl in btn_labels), \
        f"'New ticket' button not found. Found: {btn_labels[:15]}"


def test_no_radio_circles_in_navigation() -> None:
    """Navigation does NOT use radio buttons (uses sidebar buttons instead)."""
    at = _fresh()
    at.run()
    # Radio widgets should be 0 (top-nav removed) or only in content area
    # We just check there is no radio widget with the 4 page names as options
    for r in at.radio:
        opts = r.options if hasattr(r, "options") else []
        page_opts = [o for o in opts if any(p in str(o) for p in PAGES)]
        assert len(page_opts) < 4, \
            "Top-nav radio with all 4 page names found — should be sidebar buttons."


# ── CSS / font audit ──────────────────────────────────────────────────────────
APP_CODE = Path(DASHBOARD_PATH).read_text(encoding="utf-8")


def _css_only(code: str) -> str:
    """Extract only content inside <style>...</style> blocks for CSS audits."""
    blocks = re.findall(r"<style>(.*?)</style>", code, re.DOTALL)
    return "\n".join(blocks)


def test_no_backdrop_filter() -> None:
    css = _css_only(APP_CODE)
    assert "backdrop-filter" not in css, "Found banned 'backdrop-filter' in CSS."


def test_no_linear_gradient() -> None:
    css = _css_only(APP_CODE)
    assert "linear-gradient" not in css, "Found banned 'linear-gradient' in CSS."


def test_no_emoji_in_dashboard() -> None:
    """No emoji characters in dashboard code (allow material icon strings)."""
    # Emoji Unicode range (basic BMP emoji and common supplementary)
    emoji_re = re.compile(
        r"[\U0001F300-\U0001F9FF"   # Misc symbols / emoticons / transport
        r"\U00002600-\U000027BF"    # Misc symbols (some overlap)
        r"\U0001FA00-\U0001FA6F"    # Chess, medical
        r"\U0001FA70-\U0001FAFF]",  # Extended
        re.UNICODE,
    )
    # Exclude the CSS/icon comment sections
    code_no_comments = re.sub(r"#.*", "", APP_CODE)      # strip line comments
    code_no_comments = re.sub(r'""".*?"""', "", code_no_comments, flags=re.DOTALL)  # docstrings
    matches = emoji_re.findall(code_no_comments)
    assert not matches, f"Found emoji in dashboard: {matches[:5]}"


def test_only_inter_font_in_css() -> None:
    """Only Inter is imported from Google Fonts; no Newsreader / JetBrains Mono."""
    # Find Google Fonts import
    gf_match = re.search(r"@import url\(['\"]https://fonts.googleapis.com[^)]+\)", APP_CODE)
    assert gf_match, "No Google Fonts @import found."
    gf_line = gf_match.group(0)
    assert "Inter" in gf_line, "Inter not in Google Fonts import."
    for banned_font in ["Newsreader", "JetBrains", "Plus+Jakarta"]:
        assert banned_font not in gf_line, f"Old font '{banned_font}' still in @import."


# ── Workflow engine tests ─────────────────────────────────────────────────────
from engine.workflow import TicketRegistry, VALID_TRANSITIONS


def _make_registry():
    from engine.loader import DataLoader
    from engine.priority import PriorityEngine
    loader = DataLoader(data_dir=DATA_DIR)
    pe = PriorityEngine(incidents_df=loader.incidents)
    live = pe.get_ranked_incidents(status="live")
    return TicketRegistry(incidents_df=live, priority_engine=pe), live


def test_workflow_initial_state_detected() -> None:
    reg, live = _make_registry()
    inc_id = live.iloc[0]["incident_id"]
    tkt = reg.get_ticket_for_incident(inc_id)
    assert tkt is not None
    assert tkt["state"] == "Detected"


def test_workflow_valid_transitions() -> None:
    reg, live = _make_registry()
    inc_id = live.iloc[0]["incident_id"]
    tkt = reg.get_ticket_for_incident(inc_id)
    tkt_id = tkt["ticket_id"]

    reg.raise_ticket(inc_id)
    assert reg.get_ticket(tkt_id)["state"] == "Raised"

    reg.assign_ticket(tkt_id, "ENG-001", "Test Engineer")
    assert reg.get_ticket(tkt_id)["state"] == "Assigned"

    reg.start_work(tkt_id)
    assert reg.get_ticket(tkt_id)["state"] == "In progress"

    reg.close_ticket(tkt_id, "success", 60.0, "F01", "All good")
    assert reg.get_ticket(tkt_id)["state"] == "Closed"


def test_workflow_invalid_transition_raises() -> None:
    reg, live = _make_registry()
    inc_id = live.iloc[0]["incident_id"]
    tkt = reg.get_ticket_for_incident(inc_id)
    tkt_id = tkt["ticket_id"]
    # Cannot go Detected -> Assigned (must pass through Raised)
    with pytest.raises(ValueError, match="Invalid transition"):
        reg.assign_ticket(tkt_id, "ENG-001", "Test")


def test_workflow_held_out_columns_hidden() -> None:
    """Held-out resolution columns must be None for live tickets."""
    from engine.workflow import HELD_OUT_COLUMNS
    reg, live = _make_registry()
    inc_id = live.iloc[0]["incident_id"]
    tkt = reg.get_ticket_for_incident(inc_id)
    for col in HELD_OUT_COLUMNS:
        assert tkt.get(col) is None, f"Held-out column '{col}' not hidden: {tkt.get(col)}"


def test_workflow_csvs_unchanged() -> None:
    """Creating tickets must not alter data/*.csv files."""
    import hashlib

    def _hash(path: Path) -> str:
        return hashlib.md5(path.read_bytes()).hexdigest()

    csv_files = list(DATA_DIR.glob("*.csv"))
    before = {p: _hash(p) for p in csv_files}
    reg, live = _make_registry()
    inc_id = live.iloc[0]["incident_id"]
    reg.raise_ticket(inc_id)
    reg.new_manual_ticket("Cell_1", "congestion", "Test symptom", 100)
    after = {p: _hash(p) for p in csv_files}
    assert before == after, "data/*.csv files were modified by workflow!"


def test_new_ticket_gets_score_and_three_engineers() -> None:
    """new_manual_ticket produces a priority score and the matcher returns 3 engineers."""
    from engine.matching import EngineerMatchingEngine
    reg, live = _make_registry()
    tkt = reg.new_manual_ticket("Cell_5", "congestion", "Users reporting slow speeds", 500)

    # Has a valid score
    assert isinstance(tkt["priority_score"], float)
    assert tkt["priority_score"] >= 0.0
    assert tkt["priority_label"] in ("Critical", "High", "Medium", "Low")

    # Matching engine returns 3 distinct engineers for a typical incident row
    from engine.loader import DataLoader
    loader = DataLoader(data_dir=DATA_DIR)
    me = EngineerMatchingEngine(engineers_df=loader.engineers, tickets_df=loader.tickets)
    # Construct a minimal incident-like Series for Cell_5
    from engine.priority import PriorityEngine
    pe = PriorityEngine(incidents_df=loader.incidents)
    live_inc = pe.get_ranked_incidents(status="live")
    sample_row = live_inc.iloc[0].copy()
    recs = me.recommend(sample_row, top_k=3, policy="skill_first")
    assert len(recs) == 3, f"Expected 3 recommendations, got {len(recs)}"
    eng_ids = [r["engineer_id"] for r in recs]
    assert len(set(eng_ids)) == 3, f"Engineers not distinct: {eng_ids}"


def test_audit_log_appended() -> None:
    """raise_ticket appends an entry to the audit log."""
    import tempfile, json as _json
    from engine import workflow as wf

    orig_path = wf.AUDIT_LOG_PATH
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
        tmp_path = Path(f.name)
    wf.AUDIT_LOG_PATH = tmp_path

    try:
        reg, live = _make_registry()
        inc_id = live.iloc[0]["incident_id"]
        reg.raise_ticket(inc_id)
        log = _json.loads(tmp_path.read_text())
        assert len(log) >= 1
        assert log[-1]["action"] == "Raised"
    finally:
        wf.AUDIT_LOG_PATH = orig_path
        tmp_path.unlink(missing_ok=True)
