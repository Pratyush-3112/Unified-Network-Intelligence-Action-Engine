"""Evaluation 4 and Phase C3: Proactive Optimisation Backtest.

Evaluates on the 223 successfully resolved historical tickets:
- For each successful history fix, recommend top 3 cells.
- A hit = at least one recommended cell experiences a live-period incident of the same issue_type.
- Baseline: picking 3 random cells sharing the same vendor and band.
- Reports hit precision, coverage, relative uplift, and 95% bootstrap CIs (1,000 resamples).
- States 'no measurable difference' where the CI includes zero.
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


def compute_bootstrap_ci(
    values: np.ndarray | List[float],
    n_resamples: int = 1000,
    seed: int = 42,
) -> Tuple[float, float]:
    """Compute 95% bootstrap confidence interval."""
    arr = np.asarray(values)
    rng = np.random.default_rng(seed)
    resamples = rng.choice(arr, size=(n_resamples, len(arr)), replace=True)
    means = np.mean(resamples, axis=1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def run_optimisation_backtest(
    data_dir: Path | str = "data",
    n_resamples: int = 1000,
    seed: int = 42,
) -> Tuple[pd.DataFrame, Dict[str, Any], pd.DataFrame]:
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
    opt_hits_arr = []
    rand_hits_arr = []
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
        opt_hits_arr.append(1.0 if is_opt_hit else 0.0)

        # 2. Random 3 cells from same vendor and band
        n_sample = min(3, len(pool))
        rand_cells = np.random.choice(pool, size=n_sample, replace=False).tolist()
        is_rand_hit = any((c, issue_type) in live_hits for c in rand_cells)
        rand_hits_arr.append(1.0 if is_rand_hit else 0.0)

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

    opt_hits = np.array(opt_hits_arr)
    rand_hits = np.array(rand_hits_arr)
    diff_hits = opt_hits - rand_hits

    opt_prec = float(np.mean(opt_hits))
    rand_prec = float(np.mean(rand_hits))
    mean_diff = float(np.mean(diff_hits))
    rel_uplift = (opt_prec - rand_prec) / rand_prec * 100.0 if rand_prec > 0 else 0.0

    ci_opt_low, ci_opt_high = compute_bootstrap_ci(opt_hits, n_resamples=n_resamples, seed=seed)
    ci_rand_low, ci_rand_high = compute_bootstrap_ci(rand_hits, n_resamples=n_resamples, seed=seed)
    ci_diff_low, ci_diff_high = compute_bootstrap_ci(diff_hits, n_resamples=n_resamples, seed=seed)

    has_sig = not (ci_diff_low <= 0 <= ci_diff_high)
    conclusion = "Statistically Significant Uplift" if has_sig else "no measurable difference"

    summary_table = pd.DataFrame(
        [
            {
                "Method": "Random Baseline (Same Vendor & Band)",
                "Hits / Evaluated": f"{int(np.sum(rand_hits))} / {total_evaluated}",
                "Precision Rate": f"{rand_prec * 100:.2f}%",
                "95% Bootstrap CI": f"[{ci_rand_low * 100:.1f}%, {ci_rand_high * 100:.1f}%]",
                "Relative Uplift": "Baseline",
                "Difference vs Random": "0.00%",
                "Conclusion": "Baseline Reference",
            },
            {
                "Method": "Proactive Optimisation Engine",
                "Hits / Evaluated": f"{int(np.sum(opt_hits))} / {total_evaluated}",
                "Precision Rate": f"{opt_prec * 100:.2f}%",
                "95% Bootstrap CI": f"[{ci_opt_low * 100:.1f}%, {ci_opt_high * 100:.1f}%]",
                "Relative Uplift": f"+{rel_uplift:.2f}%",
                "Difference vs Random": f"+{mean_diff * 100:.2f}% [{ci_diff_low * 100:.1f}%, {ci_diff_high * 100:.1f}%]",
                "Conclusion": conclusion,
            },
        ]
    )

    summary = {
        "n_evaluated_tickets": total_evaluated,
        "proactive_engine": {
            "hits": int(np.sum(opt_hits)),
            "precision_rate": round(opt_prec, 4),
            "ci_95": [round(ci_opt_low, 4), round(ci_opt_high, 4)],
        },
        "random_baseline": {
            "hits": int(np.sum(rand_hits)),
            "precision_rate": round(rand_prec, 4),
            "ci_95": [round(ci_rand_low, 4), round(ci_rand_high, 4)],
        },
        "difference": {
            "mean": round(mean_diff, 4),
            "ci_95": [round(ci_diff_low, 4), round(ci_diff_high, 4)],
            "relative_uplift_pct": round(rel_uplift, 2),
            "conclusion": conclusion,
        },
    }

    return eval_df, summary, summary_table


if __name__ == "__main__":
    df, s, tbl = run_optimisation_backtest()
    print("Proactive Optimisation Backtest Summary:")
    print(tbl.to_string(index=False))
