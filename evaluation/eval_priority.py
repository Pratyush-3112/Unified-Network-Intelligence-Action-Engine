"""Evaluation 1 and Phase C3: Priority Score Queue Evaluation.

Compares queue rankings over the 60 live incidents:
1. Priority Score (explainable business impact formula)
2. Severity-Only (severity_z descending)
3. First-Come-First-Served (FCFS, start_time ascending)

Metrics:
- Cumulative share of total revenue at risk covered by top-k (k = 5, 10, 20) with 95% bootstrap CIs
- Cumulative share of total customers affected covered by top-k (k = 5, 10, 20) with 95% bootstrap CIs
- Paired differences vs Severity-Only with 95% bootstrap CIs
- States 'no measurable difference' where a CI includes zero.
"""

import sys
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from typing import Any, Dict, List, Tuple
import numpy as np
import pandas as pd

from engine.loader import load_incidents
from engine.priority import PriorityEngine


def run_priority_evaluation(
    data_dir: Path | str = "data",
    n_resamples: int = 1000,
    seed: int = 42,
) -> Tuple[pd.DataFrame, Dict[str, Any], pd.DataFrame]:
    """Run priority queue coverage evaluation with bootstrap confidence intervals."""
    incidents = load_incidents(data_dir=data_dir)
    live_incidents = incidents[incidents["status"] == "live"].copy()

    total_revenue = float(live_incidents["revenue_at_risk"].sum())
    total_customers = int(live_incidents["customers_affected"].sum())

    # Point estimates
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

    # Bootstrap resamples (sample with replacement over incidents)
    rng = np.random.default_rng(seed)
    n = len(live_incidents)

    table_rows = []

    for k in [5, 10, 20]:
        k_res = {}

        # Point shares
        rev_pri = float(q_priority.iloc[:k]["revenue_at_risk"].sum()) / total_revenue * 100.0
        cust_pri = float(q_priority.iloc[:k]["customers_affected"].sum()) / total_customers * 100.0

        rev_sev = float(q_severity.iloc[:k]["revenue_at_risk"].sum()) / total_revenue * 100.0
        cust_sev = float(q_severity.iloc[:k]["customers_affected"].sum()) / total_customers * 100.0

        rev_fcfs = float(q_fcfs.iloc[:k]["revenue_at_risk"].sum()) / total_revenue * 100.0
        cust_fcfs = float(q_fcfs.iloc[:k]["customers_affected"].sum()) / total_customers * 100.0

        # Bootstrap distributions
        boot_pri_rev, boot_pri_cust = [], []
        boot_sev_rev, boot_sev_cust = [], []
        boot_fcfs_rev, boot_fcfs_cust = [], []
        boot_diff_rev, boot_diff_cust = [], []

        for _ in range(n_resamples):
            sample = live_incidents.sample(n=n, replace=True, random_state=rng.integers(0, 1000000))
            s_tot_rev = sample["revenue_at_risk"].sum()
            s_tot_cust = sample["customers_affected"].sum()

            s_pri_k = sample.sort_values(by="priority_score", ascending=False).iloc[:k]
            s_sev_k = sample.sort_values(by="severity_z", ascending=False).iloc[:k]
            s_fcfs_k = sample.sort_values(by="start_time", ascending=True).iloc[:k]

            p_rev = s_pri_k["revenue_at_risk"].sum() / s_tot_rev * 100.0
            p_cust = s_pri_k["customers_affected"].sum() / s_tot_cust * 100.0

            sv_rev = s_sev_k["revenue_at_risk"].sum() / s_tot_rev * 100.0
            sv_cust = s_sev_k["customers_affected"].sum() / s_tot_cust * 100.0

            fc_rev = s_fcfs_k["revenue_at_risk"].sum() / s_tot_rev * 100.0
            fc_cust = s_fcfs_k["customers_affected"].sum() / s_tot_cust * 100.0

            boot_pri_rev.append(p_rev)
            boot_pri_cust.append(p_cust)
            boot_sev_rev.append(sv_rev)
            boot_sev_cust.append(sv_cust)
            boot_fcfs_rev.append(fc_rev)
            boot_fcfs_cust.append(fc_cust)

            boot_diff_rev.append(p_rev - sv_rev)
            boot_diff_cust.append(p_cust - sv_cust)

        ci_pri_rev = np.percentile(boot_pri_rev, [2.5, 97.5])
        ci_pri_cust = np.percentile(boot_pri_cust, [2.5, 97.5])

        ci_sev_rev = np.percentile(boot_sev_rev, [2.5, 97.5])
        ci_sev_cust = np.percentile(boot_sev_cust, [2.5, 97.5])

        ci_fcfs_rev = np.percentile(boot_fcfs_rev, [2.5, 97.5])
        ci_fcfs_cust = np.percentile(boot_fcfs_cust, [2.5, 97.5])

        ci_diff_rev = np.percentile(boot_diff_rev, [2.5, 97.5])
        ci_diff_cust = np.percentile(boot_diff_cust, [2.5, 97.5])

        rev_sig = "no measurable difference" if (ci_diff_rev[0] <= 0 <= ci_diff_rev[1]) else "Statistically Significant"
        cust_sig = "no measurable difference" if (ci_diff_cust[0] <= 0 <= ci_diff_cust[1]) else "Statistically Significant"

        for name, p_rev_val, ci_r, p_cust_val, ci_c in [
            ("Priority Score", rev_pri, ci_pri_rev, cust_pri, ci_pri_cust),
            ("Severity Only", rev_sev, ci_sev_rev, cust_sev, ci_sev_cust),
            ("FCFS", rev_fcfs, ci_fcfs_rev, cust_fcfs, ci_fcfs_cust),
        ]:
            records.append(
                {
                    "k": k,
                    "policy": name,
                    "revenue_covered_pct": round(p_rev_val, 2),
                    "revenue_ci_95": f"[{ci_r[0]:.2f}%, {ci_r[1]:.2f}%]",
                    "customers_covered_pct": round(p_cust_val, 2),
                    "customers_ci_95": f"[{ci_c[0]:.2f}%, {ci_c[1]:.2f}%]",
                }
            )

        diff_rev_val = rev_pri - rev_sev
        diff_cust_val = cust_pri - cust_sev

        table_rows.append(
            {
                "Queue Depth (k)": f"Top {k}",
                "Priority Rev Covered": f"{rev_pri:.2f}% [{ci_pri_rev[0]:.1f}%, {ci_pri_rev[1]:.1f}%]",
                "Severity Rev Covered": f"{rev_sev:.2f}% [{ci_sev_rev[0]:.1f}%, {ci_sev_rev[1]:.1f}%]",
                "FCFS Rev Covered": f"{rev_fcfs:.2f}% [{ci_fcfs_rev[0]:.1f}%, {ci_fcfs_rev[1]:.1f}%]",
                "Revenue Delta (Pri - Sev)": f"+{diff_rev_val:.2f}% [{ci_diff_rev[0]:.1f}%, {ci_diff_rev[1]:.1f}%] ({rev_sig})",
                "Customer Delta (Pri - Sev)": f"+{diff_cust_val:.2f}% [{ci_diff_cust[0]:.1f}%, {ci_diff_cust[1]:.1f}%] ({cust_sig})",
            }
        )

        k_res["Priority Score"] = {
            "revenue_covered_pct": round(rev_pri, 2),
            "revenue_ci_95": [round(ci_pri_rev[0], 2), round(ci_pri_rev[1], 2)],
            "customers_covered_pct": round(cust_pri, 2),
            "customers_ci_95": [round(ci_pri_cust[0], 2), round(ci_pri_cust[1], 2)],
        }
        k_res["Severity Only"] = {
            "revenue_covered_pct": round(rev_sev, 2),
            "revenue_ci_95": [round(ci_sev_rev[0], 2), round(ci_sev_rev[1], 2)],
            "customers_covered_pct": round(cust_sev, 2),
            "customers_ci_95": [round(ci_sev_cust[0], 2), round(ci_sev_cust[1], 2)],
        }
        k_res["FCFS"] = {
            "revenue_covered_pct": round(rev_fcfs, 2),
            "revenue_ci_95": [round(ci_fcfs_rev[0], 2), round(ci_fcfs_rev[1], 2)],
            "customers_covered_pct": round(cust_fcfs, 2),
            "customers_ci_95": [round(ci_fcfs_cust[0], 2), round(ci_fcfs_cust[1], 2)],
        }
        k_res["delta_vs_severity"] = {
            "revenue_delta": round(diff_rev_val, 2),
            "revenue_delta_ci_95": [round(ci_diff_rev[0], 2), round(ci_diff_rev[1], 2)],
            "revenue_significance": rev_sig,
            "customers_delta": round(diff_cust_val, 2),
            "customers_delta_ci_95": [round(ci_diff_cust[0], 2), round(ci_diff_cust[1], 2)],
            "customers_significance": cust_sig,
        }

        summary_dict["k_evaluations"][f"top_{k}"] = k_res

    df_results = pd.DataFrame(records)
    summary_table = pd.DataFrame(table_rows)
    return df_results, summary_dict, summary_table


if __name__ == "__main__":
    df, s, tbl = run_priority_evaluation()
    print("Priority Evaluation with Bootstrap 95% CIs:")
    print(tbl.to_string(index=False))
