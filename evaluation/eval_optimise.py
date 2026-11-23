"""Evaluation 4: Proactive Optimisation Backtest.

Evaluates on the 223 successful history tickets:
- For each successful history fix, recommend top 3 cells.
- A hit = at least one recommended cell experiences a live-period incident of the same issue_type.
- Baseline: picking 3 random cells sharing the same vendor and band.
- Reports hit precision, coverage, and relative uplift.
"""

import sys
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from typing import Any, Dict, List, Tuple
import numpy as np
import pandas as pd

from engine.loader import load_cells, load_incidents, load_tickets
from engine.optimise import ProactiveOptimisationEngine


def run_optimisation_backtest(
    data_dir: Path | str = "data",
    seed: int = 42,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Run proactive optimisation backtest against live incident occurrences."""
    np.random.seed(seed)

    engine = ProactiveOptimisationEngine()
    cells_df = load_cells(data_dir=data_dir).set_index("cell_id")
    incidents_df = load_incidents(data_dir=data_dir)
    live_incidents = incidents_df[incidents_df["status"] == "live"]

    # Target ground truth hits in the live period: (cell_id, issue_type)
    live_hits = set(zip(live_incidents["cell_id"], live_incidents["issue_type"]))

    raw_tickets = load_tickets(data_dir=data_dir, platform_view=False)
    succ_history = raw_tickets[
        (raw_tickets["status"] == "history") & (raw_tickets["outcome"] == "success")
    ].copy()

    records = []
    opt_hits_count = 0
    rand_hits_count = 0
    total_evaluated = 0

    for _, tkt in succ_history.iterrows():
        tkt_id = str(tkt["ticket_id"])
        src_cell = str(tkt["cell_id"])
        vendor = str(tkt["vendor"])
        issue_type = str(tkt["issue_type"])

        # Candidate pool of identical vendor & band
        if src_cell not in cells_df.index:
            continue
        band = str(cells_df.loc[src_cell, "band"])
        pool = cells_df[
            (cells_df["vendor"] == vendor)
            & (cells_df["band"] == band)
            & (cells_df.index != src_cell)
        ].index.tolist()

        if not pool:
            continue

        total_evaluated += 1

        # 1. Proactive Engine recommendations
        recs = engine.recommend_optimisations(tkt, top_k=3)
        rec_cells = [r["cell_id"] for r in recs]

        is_opt_hit = any((c, issue_type) in live_hits for c in rec_cells)
        if is_opt_hit:
            opt_hits_count += 1

        # 2. Random 3 cells from same vendor and band
        n_sample = min(3, len(pool))
        rand_cells = np.random.choice(pool, size=n_sample, replace=False).tolist()
        is_rand_hit = any((c, issue_type) in live_hits for c in rand_cells)
        if is_rand_hit:
            rand_hits_count += 1

        records.append(
            {
                "ticket_id": tkt_id,
                "source_cell": src_cell,
                "vendor": vendor,
                "band": band,
                "issue_type": issue_type,
                "recommended_cells": ",".join(rec_cells),
                "opt_hit": is_opt_hit,
                "random_cells": ",".join(rand_cells),
                "rand_hit": is_rand_hit,
            }
        )

    eval_df = pd.DataFrame(records)

    opt_precision = opt_hits_count / max(total_evaluated, 1)
    rand_precision = rand_hits_count / max(total_evaluated, 1)
    relative_uplift = (
        (opt_precision - rand_precision) / rand_precision
        if rand_precision > 0
        else 0.0
    )

    summary = {
        "n_evaluated_tickets": total_evaluated,
        "proactive_engine": {
            "hits": opt_hits_count,
            "precision_rate": round(float(opt_precision), 4),
        },
        "random_baseline": {
            "hits": rand_hits_count,
            "precision_rate": round(float(rand_precision), 4),
        },
        "relative_uplift_pct": round(float(relative_uplift * 100), 2),
    }

    return eval_df, summary


if __name__ == "__main__":
    df, s = run_optimisation_backtest()
    print("Proactive Optimisation Backtest Summary:")
    print(s)
