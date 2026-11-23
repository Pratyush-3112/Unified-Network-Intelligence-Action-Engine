"""Tests for data loader and adherence to Hard Rules 1 and 2."""

from pathlib import Path
import os
import subprocess
import pytest
import numpy as np
import pandas as pd

from engine.loader import (
    load_cells,
    load_customers,
    load_kpi_hourly,
    load_incidents,
    load_engineers,
    load_fix_catalogue,
    load_complaints,
    load_tickets,
    get_platform_tickets_view,
    HELD_OUT_LIVE_COLUMNS,
    DataLoader,
)


def test_hard_rule_1_no_hidden_truth_in_engine_or_dashboard():
    """HARD RULE 1: engineers_hidden_truth.csv is for evaluation only.

    No engine, API or dashboard code may read it or reference it.
    """
    root_dir = Path(__file__).resolve().parent.parent
    prohibited_phrase = "engineers_hidden_truth"

    targets = [root_dir / "engine", root_dir / "dashboard"]
    found_violations = []

    for target in targets:
        if not target.exists():
            continue
        for file_path in target.rglob("*.py"):
            text = file_path.read_text(encoding="utf-8")
            if prohibited_phrase in text:
                found_violations.append(str(file_path))

    assert (
        len(found_violations) == 0
    ), f"Prohibited reference to '{prohibited_phrase}' found in: {found_violations}"


def test_hard_rule_2_live_tickets_held_out():
    """HARD RULE 2: Live tickets hold out resolution/outcome columns in platform view."""
    df_platform = load_tickets(platform_view=True)
    assert len(df_platform) == 301

    live_rows = df_platform[df_platform["status"] == "live"]
    history_rows = df_platform[df_platform["status"] == "history"]

    assert len(live_rows) == 60
    assert len(history_rows) == 241

    for col in HELD_OUT_LIVE_COLUMNS:
        assert col in df_platform.columns
        # For live rows, all held-out values must be NaN / null
        assert (
            live_rows[col].isna().all()
        ), f"Column {col} has non-null values in live platform view!"

    # For history rows, outcomes must not all be null
    assert not history_rows["outcome"].isna().all()
    assert not history_rows["resolved_by"].isna().all()
    assert not history_rows["fix_id"].isna().all()


def test_all_tables_load_successfully():
    """Test that all datasets load with expected row counts and columns."""
    cells = load_cells()
    assert len(cells) == 84
    assert "cell_id" in cells.columns
    assert "site_id" in cells.columns

    customers = load_customers()
    assert len(customers) == 84
    assert "customer_count" in customers.columns
    assert "arpu_monthly" in customers.columns

    incidents = load_incidents()
    assert len(incidents) == 301
    assert "priority_score" in incidents.columns
    assert "priority_label" in incidents.columns

    engineers = load_engineers()
    assert len(engineers) == 12
    assert "engineer_id" in engineers.columns

    fixes = load_fix_catalogue()
    assert len(fixes) == 25
    assert "fix_id" in fixes.columns

    complaints = load_complaints()
    assert len(complaints) == 241
    assert "complaint_id" in complaints.columns


def test_dataloader_container():
    """Test DataLoader container properties."""
    loader = DataLoader()
    assert len(loader.cells) == 84
    assert len(loader.customers) == 84
    assert len(loader.engineers) == 12
    assert len(loader.tickets) == 301
    assert len(loader.incidents) == 301
    # Verify cached view is platform view
    live_tickets = loader.tickets[loader.tickets["status"] == "live"]
    assert live_tickets["outcome"].isna().all()
