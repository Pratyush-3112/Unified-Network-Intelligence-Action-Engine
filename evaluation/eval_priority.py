"""Evaluation 1: Priority Score Queue Evaluation.

Compares queue rankings over the 60 live incidents:
1. Priority Score (explainable business impact formula)
2. Severity-Only (severity_z descending)
3. First-Come-First-Served (FCFS, start_time ascending)

Metrics:
- Cumulative share of total revenue at risk covered by top-k (k = 5, 10, 20)
- Cumulative share of total customers affected covered by top-k (k = 5, 10, 20)

Note: Revenue and customer volume are explicit components of the Priority Score formula.
"""

import sys
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from typing import Any, Dict, List, Tuple
import pandas as pd
import numpy as np

from engine.loader import load_incidents
from engine.priority import PriorityEngine


def run_priority_evaluation(
    data_dir: Path | str = "data",
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Run priority queue coverage evaluation for top-k incidents."""
    incidents = load_incidents(data_dir=data_dir)
    live_incidents = incidents[incidents["status"] == "live"].copy()

    total_revenue = float(live_incidents["revenue_at_risk"].sum())
    total_customers = int(live_incidents["customers_affected"].sum())

    # Sorting policies
    q_priority = live_incidents.sort_values(
        by="priority_score", ascending=False
    )
    q_severity = live_incidents.sort_values(by="severity_z", ascending=False)
    q_fcfs = live_incidents.sort_values(by="start_time", ascending=True)

    records: List[Dict[str, Any]] = []
    summary_dict: Dict[str, Any] = {
        "total_live_incidents": len(live_incidents),
        "total_revenue_at_risk": round(total_revenue, 2),
        "total_customers_affected": total_customers,
        "k_evaluations": {},
    }

    for k in [5, 10, 20]:
        k_res = {}
        for name, queue in [
            ("Priority Score", q_priority),
            ("Severity Only", q_severity),
            ("FCFS", q_fcfs),
        ]:
            top_k = queue.iloc[:k]
            rev_k = float(top_k["revenue_at_risk"].sum())
            cust_k = int(top_k["customers_affected"].sum())

            rev_share = rev_k / total_revenue if total_revenue > 0 else 0.0
            cust_share = (
                cust_k / total_customers if total_customers > 0 else 0.0
            )

            records.append(
                {
                    "k": k,
                    "policy": name,
                    "revenue_at_risk_covered": round(rev_k, 2),
                    "revenue_covered_pct": round(rev_share * 100.0, 2),
                    "customers_affected_covered": cust_k,
                    "customers_covered_pct": round(cust_share * 100.0, 2),
                }
            )

            k_res[name] = {
                "revenue_covered_pct": round(rev_share * 100.0, 2),
                "customers_covered_pct": round(cust_share * 100.0, 2),
            }

        summary_dict["k_evaluations"][f"top_{k}"] = k_res

    df_results = pd.DataFrame(records)
    return df_results, summary_dict


if __name__ == "__main__":
    df, s = run_priority_evaluation()
    print("Priority Evaluation Results:")
    print(df.to_string(index=False))
