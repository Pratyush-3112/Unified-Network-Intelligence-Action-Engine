"""Tests for Priority Scoring Engine."""

import pytest
import numpy as np
import pandas as pd

from engine.loader import load_incidents
from engine.priority import PriorityEngine, compute_priority_components


def test_priority_score_reproduction():
    """Test that recomputed priority scores match incidents_final.priority_score within 0.1."""
    raw_df = load_incidents()
    computed = compute_priority_components(raw_df)

    # Check score difference
    score_diff = np.abs(computed["computed_priority_score"] - raw_df["priority_score"])
    max_diff = score_diff.max()
    mean_diff = score_diff.mean()

    assert (
        max_diff <= 0.1
    ), f"Priority score mismatch exceeded 0.1! Max diff = {max_diff}"
    assert mean_diff < 0.05

    # Check priority labels
    label_matches = (
        computed["computed_priority_label"] == raw_df["priority_label"]
    ).all()
    assert label_matches, "Priority label mismatch between computed and original file!"

    # Check customers affected
    cust_diff = np.abs(
        computed["computed_customers_affected"] - raw_df["customers_affected"]
    ).max()
    assert cust_diff == 0, f"Customers affected mismatch: {cust_diff}"

    # Check revenue at risk
    rev_diff = np.abs(
        computed["computed_revenue_at_risk"] - raw_df["revenue_at_risk"]
    ).max()
    assert (
        rev_diff <= 0.01
    ), f"Revenue at risk mismatch exceeded rounding margin: {rev_diff}"


def test_priority_explain():
    """Test explain() method returns accurate points breakdown."""
    engine = PriorityEngine()
    explanation = engine.explain("INC-0001")

    assert explanation["incident_id"] == "INC-0001"
    assert "priority_score" in explanation
    assert "priority_label" in explanation
    assert "components" in explanation

    comps = explanation["components"]
    sum_components = sum(comps.values())
    # Components should sum within rounding margin of total_points
    assert (
        abs(sum_components - explanation["total_points"]) <= 0.5
    ), f"Component points sum {sum_components} does not match total {explanation['total_points']}"

    assert len(explanation["explanation"]) > 20
    assert "INC-0001" in explanation["explanation"]


def test_ranked_incidents():
    """Test that ranked queue is sorted descending by priority score."""
    engine = PriorityEngine()
    ranked_live = engine.get_ranked_incidents(status="live")

    assert len(ranked_live) == 60
    scores = ranked_live["computed_priority_score"].tolist()
    # Check strictly non-increasing order
    assert all(
        scores[i] >= scores[i + 1] for i in range(len(scores) - 1)
    ), "Ranked incidents are not sorted in descending order"
