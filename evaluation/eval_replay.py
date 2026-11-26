"""Evaluation 5 and Phase C3: Dynamic Learning Loop Replay Evaluation.

Replays the 60 live incidents in chronological order (start_time ascending):
- Condition 1 (Frozen): Statistics frozen at history boundary.
- Condition 2 (Dynamic Learning Loop): Statistics updated incrementally after each ticket closes.

Metrics:
- Mean true_skill of recommended top-1 engineers with 95% bootstrap CIs (1,000 resamples).
- Paired difference with 95% bootstrap CI.
- States 'no measurable difference' where the CI includes zero.
"""

import sys
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from typing import Any, Dict, List, Tuple
import numpy as np
import pandas as pd

from engine.loader import load_incidents
from engine.matching import EngineerMatchingEngine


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


def run_learning_loop_replay(
    data_dir: Path | str = "data",
    n_resamples: int = 1000,
    seed: int = 42,
) -> Tuple[pd.DataFrame, Dict[str, Any], pd.DataFrame]:
    """Replay live incidents chronologically and compute bootstrap confidence intervals."""
    data_path = Path(data_dir)
    ht_path = data_path / "engineers_hidden_truth.csv"
    if not ht_path.exists():
        raise FileNotFoundError(f"Hidden truth file not found at {ht_path}")

    ht_df = pd.read_csv(ht_path)
    skill_map = ht_df.set_index(["engineer_id", "vendor", "issue_type"])[
        "true_skill"
    ].to_dict()

    incidents_df = load_incidents(data_dir=data_dir)
    live_incidents = (
        incidents_df[incidents_df["status"] == "live"]
        .sort_values(by="start_time", ascending=True)
        .copy()
    )

    raw_tickets = pd.read_csv(data_path / "tickets_final.csv").set_index(
        "incident_id"
    )

    # Condition 1: Frozen statistics
    matcher_frozen = EngineerMatchingEngine()
    # Condition 2: Dynamic updating learning loop
    matcher_updating = EngineerMatchingEngine()

    records = []
    frozen_skills = []
    updating_skills = []

    for _, inc_row in live_incidents.iterrows():
        inc_id = str(inc_row["incident_id"])
        vendor = str(inc_row["vendor"])
        issue_type = str(inc_row["issue_type"])

        # Recommendation under frozen condition
        recs_f = matcher_frozen.recommend(inc_row, top_k=1)
        eng_f = recs_f[0]["engineer_id"]
        skill_f = skill_map.get((eng_f, vendor, issue_type), 0.0)
        frozen_skills.append(skill_f)

        # Recommendation under updating condition
        recs_u = matcher_updating.recommend(inc_row, top_k=1)
        eng_u = recs_u[0]["engineer_id"]
        skill_u = skill_map.get((eng_u, vendor, issue_type), 0.0)
        updating_skills.append(skill_u)

        # Ground truth resolution
        tkt_gt = raw_tickets.loc[inc_id]
        gt_res_by = str(tkt_gt["resolved_by"])
        gt_outcome = str(tkt_gt["outcome"])
        gt_res_min = float(tkt_gt["resolution_minutes"])
        gt_fix_id = str(tkt_gt["fix_id"])

        # Update learning loop
        matcher_updating.close_ticket(
            ticket_id=str(tkt_gt["ticket_id"]),
            outcome=gt_outcome,
            resolution_minutes=gt_res_min,
            fix_id=gt_fix_id,
            engineer_id=gt_res_by,
        )

        records.append(
            {
                "incident_id": inc_id,
                "start_time": str(inc_row["start_time"]),
                "vendor": vendor,
                "issue_type": issue_type,
                "frozen_recommended_engineer": eng_f,
                "frozen_true_skill": skill_f,
                "updating_recommended_engineer": eng_u,
                "updating_true_skill": skill_u,
                "actual_resolved_by": gt_res_by,
                "actual_outcome": gt_outcome,
            }
        )

    eval_df = pd.DataFrame(records)

    f_arr = np.array(frozen_skills)
    u_arr = np.array(updating_skills)
    diff_arr = u_arr - f_arr

    mean_f = float(np.mean(f_arr))
    mean_u = float(np.mean(u_arr))
    mean_diff = float(np.mean(diff_arr))

    ci_f_low, ci_f_high = compute_bootstrap_ci(f_arr, n_resamples=n_resamples, seed=seed)
    ci_u_low, ci_u_high = compute_bootstrap_ci(u_arr, n_resamples=n_resamples, seed=seed)
    ci_d_low, ci_d_high = compute_bootstrap_ci(diff_arr, n_resamples=n_resamples, seed=seed)

    has_sig = not (ci_d_low <= 0 <= ci_d_high)
    conclusion = (
        "Statistically Significant Difference"
        if has_sig
        else "no measurable difference within 60 live incidents"
    )

    summary_table = pd.DataFrame(
        [
            {
                "Condition": "Frozen Statistics (Baseline)",
                "Mean Top-1 Skill": round(mean_f, 4),
                "95% Bootstrap CI": f"[{ci_f_low:.4f}, {ci_f_high:.4f}]",
                "Share Skill >= 0.75": f"{np.mean(f_arr >= 0.75) * 100:.1f}%",
                "Difference vs Frozen": "0.0000",
                "Conclusion": "Baseline Reference",
            },
            {
                "Condition": "Dynamic Learning Loop",
                "Mean Top-1 Skill": round(mean_u, 4),
                "95% Bootstrap CI": f"[{ci_u_low:.4f}, {ci_u_high:.4f}]",
                "Share Skill >= 0.75": f"{np.mean(u_arr >= 0.75) * 100:.1f}%",
                "Difference vs Frozen": f"{mean_diff:+.4f} [{ci_d_low:.4f}, {ci_d_high:.4f}]",
                "Conclusion": conclusion,
            },
        ]
    )

    summary = {
        "n_replayed_incidents": len(live_incidents),
        "frozen_matcher": {
            "mean_top1_true_skill": round(mean_f, 4),
            "ci_95": [round(ci_f_low, 4), round(ci_f_high, 4)],
            "share_ge_75": round(float(np.mean(f_arr >= 0.75)), 4),
        },
        "updating_learning_loop": {
            "mean_top1_true_skill": round(mean_u, 4),
            "ci_95": [round(ci_u_low, 4), round(ci_u_high, 4)],
            "share_ge_75": round(float(np.mean(u_arr >= 0.75)), 4),
        },
        "paired_difference": {
            "mean": round(mean_diff, 4),
            "ci_95": [round(ci_d_low, 4), round(ci_d_high, 4)],
            "conclusion": conclusion,
        },
    }

    return eval_df, summary, summary_table


if __name__ == "__main__":
    df, s, tbl = run_learning_loop_replay()
    print("Learning Loop Replay Summary:")
    print(tbl.to_string(index=False))
