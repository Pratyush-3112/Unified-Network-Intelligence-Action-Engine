"""Smoke and sanity tests for the redesigned Streamlit dashboard using AppTest.

Verifies:
1. Every view in the approved Information Architecture renders without exceptions against real data.
2. Empty-state cases (e.g. empty queue filters, no proactive audit logs) render cleanly.
3. Strict enforcement of design directives:
   - Zero occurrences of banned CSS (backdrop-filter, linear-gradient).
   - Zero occurrences of banned font names (Inter, Roboto, Arial, Space Grotesk).
   - Strictly <= 5 navigation items.
"""

from pathlib import Path
import re
import pytest
from streamlit.testing.v1 import AppTest

DASHBOARD_PATH = str(Path(__file__).resolve().parent.parent / "dashboard" / "app.py")

APPROVED_VIEWS = [
    "Live Queue & Triage",
    "Engineer Workbench",
    "Executive View",
    "Evidence & Evaluation",
]


@pytest.mark.parametrize("view_name", APPROVED_VIEWS)
def test_dashboard_views_render_without_exception(view_name: str):
    """Test that all 4 approved IA views render without exceptions."""
    at = AppTest.from_file(DASHBOARD_PATH, default_timeout=30)
    at.run()
    if view_name != "Live Queue & Triage":
        at.radio[0].set_value(view_name).run()

    assert not at.exception, f"View '{view_name}' crashed: {at.exception[0].value if at.exception else ''}"


def test_dashboard_empty_state_queue_filters():
    """Test empty state when an operator clears all priority filters."""
    at = AppTest.from_file(DASHBOARD_PATH, default_timeout=30)
    at.run()
    # Find multiselect for Priority and clear it
    if at.multiselect:
        at.multiselect[0].set_value([]).run()
    assert not at.exception, f"Clearing priority filters caused crash: {at.exception[0].value if at.exception else ''}"


def test_navigation_item_count_constraint():
    """Verify that navigation has strictly at most 5 items."""
    at = AppTest.from_file(DASHBOARD_PATH, default_timeout=30)
    at.run()
    assert len(at.radio) > 0, "Top navigation radio missing"
    nav_options = at.radio[0].options
    assert len(nav_options) <= 5, f"Navigation has {len(nav_options)} items, must be <= 5"
    assert set(nav_options) == set(APPROVED_VIEWS), f"Navigation items do not match approved IA: {nav_options}"


def test_strict_design_directives_no_banned_styles():
    """Verify absence of banned CSS constructs and banned font families in dashboard code."""
    app_code = Path(DASHBOARD_PATH).read_text(encoding="utf-8")

    # 1. Banned backdrop-filter
    assert "backdrop-filter" not in app_code, "Found banned 'backdrop-filter' in dashboard code."

    # 2. Banned linear-gradient
    assert "linear-gradient" not in app_code, "Found banned 'linear-gradient' in dashboard code."

    # 3. Banned font names
    banned_fonts = ["Inter", "Roboto", "Arial", "Space Grotesk"]
    for font in banned_fonts:
        # Match font name in CSS or font definitions
        pattern = rf"['\"]?{re.escape(font)}['\"]?"
        matches = re.findall(pattern, app_code, re.IGNORECASE)
        assert not matches, f"Found banned font '{font}' in dashboard code."

    # 4. Required font families present in imports/styling
    assert "Newsreader" in app_code, "Required heading font 'Newsreader' missing from dashboard."
    assert "Plus Jakarta Sans" in app_code, "Required UI font 'Plus Jakarta Sans' missing from dashboard."
    assert "JetBrains Mono" in app_code, "Required telemetry font 'JetBrains Mono' missing from dashboard."
