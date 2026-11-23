"""Tests for Proactive Optimisation Engine."""

import pytest
import pandas as pd

from engine.loader import load_tickets
from engine.optimise import ProactiveOptimisationEngine


def test_proactive_optimisation_recommendations():
    """Test proactive cell recommendations for a successful history ticket."""
    tickets = load_tickets(platform_view=False)
    succ_tkts = tickets[
        (tickets["status"] == "history") & (tickets["outcome"] == "success")
    ]
    sample_tkt = succ_tkts.iloc[0]

    engine = ProactiveOptimisationEngine()
    recs = engine.recommend_optimisations(sample_tkt["ticket_id"], top_k=3)

    assert len(recs) <= 3
    assert len(recs) > 0

    src_cell = sample_tkt["cell_id"]
    for r in recs:
        # Source cell must be excluded
        assert r["cell_id"] != src_cell
        # Must have same vendor
        assert r["vendor"] == sample_tkt["vendor"]
        # Required output fields
        assert "estimated_benefit" in r
        assert "recommended_parameter_change" in r
        assert "reason" in r
        assert len(r["reason"]) > 10


def test_proactive_optimisation_simulated_approval():
    """Test simulated approval and audit logging."""
    engine = ProactiveOptimisationEngine()
    initial_log_len = len(engine.get_audit_log())

    action = engine.apply_optimisation(
        cell_id="Cell_5",
        fix_id="F07",
        parameter_change="mlb_offset_db: 2 -> 4",
        approved_by="Lead_Engineer_Alex",
        ticket_id="TKT-0004",
    )

    assert action["status"] == "applied_simulated"
    assert action["cell_id"] == "Cell_5"
    assert action["fix_id"] == "F07"
    assert len(engine.get_audit_log()) == initial_log_len + 1
