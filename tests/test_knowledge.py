"""Tests for Knowledge Hub, parameter change formatting, and fix applicability."""

import pytest
import pandas as pd

from engine.knowledge import (
    KnowledgeHub,
    build_parameter_change,
    is_fix_applicable,
)
from engine.loader import load_fix_catalogue, load_incidents


def test_fix_applicability_rules():
    """Test vendor matching, F06 bandwidth limit, and F16 throughput threshold."""
    # 1. Vendor matching
    fix_ericsson = {"fix_id": "F03", "vendor": "Ericsson", "issue_type": "cell_outage"}
    inc_nokia = {"vendor": "Nokia", "issue_type": "cell_outage"}
    inc_ericsson = {"vendor": "Ericsson", "issue_type": "cell_outage"}

    assert not is_fix_applicable(fix_ericsson, inc_nokia)
    assert is_fix_applicable(fix_ericsson, inc_ericsson)

    # Vendor Any is accepted everywhere
    fix_any = {"fix_id": "F01", "vendor": "Any", "issue_type": "cell_outage"}
    assert is_fix_applicable(fix_any, inc_nokia)

    # 2. Fix F06: not allowed if dl_bandwidth_mhz >= 100
    fix_f06 = {"fix_id": "F06", "vendor": "Any", "issue_type": "congestion"}
    inc_bw_10 = {
        "vendor": "Nokia",
        "issue_type": "congestion",
        "dl_bandwidth_mhz": 10.0,
    }
    inc_bw_100 = {
        "vendor": "Nokia",
        "issue_type": "congestion",
        "dl_bandwidth_mhz": 100.0,
    }

    assert is_fix_applicable(fix_f06, inc_bw_10)
    assert not is_fix_applicable(fix_f06, inc_bw_100)

    # 3. Fix F16: only when mean_thp_mbps < 0.5 or thp_drop_pct >= 90
    fix_f16 = {"fix_id": "F16", "vendor": "Any", "issue_type": "throughput_drop"}
    inc_thp_ok = {
        "vendor": "Ericsson",
        "issue_type": "throughput_drop",
        "mean_thp_mbps": 1.2,
        "thp_drop_pct": 50.0,
    }
    inc_thp_low = {
        "vendor": "Ericsson",
        "issue_type": "throughput_drop",
        "mean_thp_mbps": 0.3,
        "thp_drop_pct": 50.0,
    }
    inc_thp_drop_high = {
        "vendor": "Ericsson",
        "issue_type": "throughput_drop",
        "mean_thp_mbps": 1.5,
        "thp_drop_pct": 92.0,
    }

    assert not is_fix_applicable(fix_f16, inc_thp_ok)
    assert is_fix_applicable(fix_f16, inc_thp_low)
    assert is_fix_applicable(fix_f16, inc_thp_drop_high)


def test_parameter_change_rules():
    """Test all change rules: set, tilt, azimuth, bandwidth, pci_new."""
    cell = {
        "elec_tilt_deg": 4.0,
        "azimuth_deg": 0.0,
        "dl_bandwidth_mhz": 20.0,
        "pci": 315,
    }

    # set:a->b
    f_set = {"change_rule": "set:false->true", "parameter": "ca_enabled"}
    assert build_parameter_change(f_set, cell) == "ca_enabled: false -> true"

    # tilt+2
    f_tilt = {"change_rule": "tilt+2", "parameter": "elec_tilt_deg"}
    assert build_parameter_change(f_tilt, cell) == "elec_tilt_deg: 4 -> 6"

    # azimuth-10 with modulo 360 wrap-around
    f_azimuth = {"change_rule": "azimuth-10", "parameter": "azimuth_deg"}
    assert build_parameter_change(f_azimuth, cell) == "azimuth_deg: 0 -> 350"

    # bandwidth*2
    f_bw = {"change_rule": "bandwidth*2", "parameter": "dl_bandwidth_mhz"}
    assert build_parameter_change(f_bw, cell) == "dl_bandwidth_mhz: 20 -> 40"

    # pci_new
    f_pci = {"change_rule": "pci_new", "parameter": "pci"}
    assert (
        build_parameter_change(f_pci, cell, max_existing_pci=992)
        == "pci: 315 -> 993"
    )


def test_knowledge_hub_recommendation():
    """Test end-to-end fix recommendation for live incidents."""
    hub = KnowledgeHub()
    incidents = load_incidents()
    live_inc = incidents[incidents["status"] == "live"].iloc[0]

    rec = hub.recommend_fix(live_inc, k=8)

    assert "fix_id" in rec
    assert "fix_name" in rec
    assert "root_cause" in rec
    assert "parameter_change" in rec
    assert 0.0 <= rec["confidence"] <= 1.0
    assert len(rec["supporting_tickets"]) <= 3

    # Free text search test
    search_res = hub.free_text_search("congestion buffer overflow", top_k=3)
    assert len(search_res) == 3
    assert all("ticket_id" in s for s in search_res)
