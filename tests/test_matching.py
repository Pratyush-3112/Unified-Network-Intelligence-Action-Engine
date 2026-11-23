"""Tests for Engineer Matching Engine and Learning Loop."""

import pytest
import pandas as pd

from engine.loader import load_incidents
from engine.matching import EngineerMatchingEngine


def test_matching_returns_three_distinct_engineers():
    """Verify that matching returns exactly 3 distinct engineers with valid scores."""
    incidents = load_incidents()
    live_inc = incidents[incidents["status"] == "live"].iloc[0]

    engine = EngineerMatchingEngine()
    recs = engine.recommend(live_inc, top_k=3)

    assert len(recs) == 3
    eng_ids = [r["engineer_id"] for r in recs]
    assert len(set(eng_ids)) == 3, f"Duplicate engineers recommended: {eng_ids}"

    # Scores should be non-increasing
    scores = [r["score"] for r in recs]
    assert (
        scores[0] >= scores[1] >= scores[2]
    ), f"Scores are not ordered descending: {scores}"

    # Verify reason text
    for r in recs:
        assert isinstance(r["reason"], str)
        assert len(r["reason"]) > 10
        assert r["base_zone"] is not None


def test_recommend_by_incident_id():
    """Test recommendation by incident_id string."""
    engine = EngineerMatchingEngine()
    recs = engine.recommend("INC-0001", top_k=3)
    assert len(recs) == 3
    assert all(r["score"] > 0 for r in recs)


def test_learning_loop_close_ticket():
    """Test that closing a ticket updates stats and engineer workload in memory."""
    engine = EngineerMatchingEngine()

    target_ticket = "TKT-0242"
    target_eng = "ENG-001"

    # TKT-0242 is Ericsson quality_degradation
    tkt_row = engine.tickets_live[engine.tickets_live["ticket_id"] == target_ticket].iloc[0]
    v = str(tkt_row["vendor"])
    it = str(tkt_row["issue_type"])

    # Pre-close attempts
    pre_attempts = engine.engineer_attempts.get((target_eng, v, it), 0)
    pre_successes = engine.engineer_successes.get((target_eng, v, it), 0)

    result = engine.close_ticket(
        ticket_id=target_ticket,
        outcome="success",
        resolution_minutes=45.0,
        fix_id="F12",
        engineer_id=target_eng,
    )

    assert result["status"] == "closed"
    assert result["outcome"] == "success"

    # Post-close stats should have incremented
    post_attempts = engine.engineer_attempts.get((target_eng, v, it), 0)
    post_successes = engine.engineer_successes.get((target_eng, v, it), 0)

    assert post_attempts == pre_attempts + 1
    assert post_successes == pre_successes + 1
