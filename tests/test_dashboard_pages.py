"""Smoke and sanity tests for Streamlit dashboard pages using AppTest.

Verifies:
1. Every dashboard page renders against real data without exceptions.
2. Empty-state cases (empty filters, no search results) render gracefully without crashing.
"""

from pathlib import Path
import pytest
from streamlit.testing.v1 import AppTest

DASHBOARD_PATH = str(Path(__file__).resolve().parent.parent / "dashboard" / "app.py")

ALL_PAGES = [
    "NOC Overview & Map",
    "Incident Detail & Triage",
    "Engineer Workbench",
    "Knowledge Hub (Copilot)",
    "Proactive Optimisation",
    "Executive Analytics",
    "Model Evaluation",
    "Data & Limitations",
]


@pytest.mark.parametrize("page_name", ALL_PAGES)
def test_dashboard_page_renders_without_exception(page_name: str):
    """Test that each page runs against the real dataset without uncaught exceptions."""
    at = AppTest.from_file(DASHBOARD_PATH, default_timeout=30)
    at.run()
    if page_name != "NOC Overview & Map":
        at.sidebar.radio[0].set_value(page_name).run()

    assert not at.exception, f"Page '{page_name}' crashed with: {at.exception[0].value if at.exception else ''}"


def test_dashboard_empty_state_filters():
    """Test empty state when filters deselect all priority levels on the Overview page."""
    at = AppTest.from_file(DASHBOARD_PATH, default_timeout=30)
    at.run()
    # Find multiselect for priority filter and empty it
    if at.multiselect:
        at.multiselect[0].set_value([]).run()
    assert not at.exception, f"Empty filter caused crash: {at.exception[0].value if at.exception else ''}"


def test_dashboard_copilot_empty_search():
    """Test empty state when Knowledge Hub receives empty or non-matching query."""
    at = AppTest.from_file(DASHBOARD_PATH, default_timeout=30)
    at.run()
    at.sidebar.radio[0].set_value("Knowledge Hub (Copilot)").run()
    if at.text_input:
        at.text_input[0].set_value("xyznonexistentterm12345").run()
    assert not at.exception, f"Knowledge search caused crash: {at.exception[0].value if at.exception else ''}"
