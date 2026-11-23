"""Evaluation 5: Dynamic Learning Loop Replay Evaluation.

Replays the 60 live incidents in chronological order (start_time ascending):
- Condition 1 (Frozen): Statistics frozen at history boundary.
- Condition 2 (Dynamic Learning Loop): Statistics updated incrementally after each ticket closes.

Compares mean true_skill of recommended top-1 engineers under both conditions.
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


def run_learning_loop_replay(
    data_dir: Path | str = "data",
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Replay live incidents chronologically and compare frozen vs dynamic learning loop."""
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

    mean_f = float(np.mean(frozen_skills))
    mean_u = float(np.mean(updating_skills))

    summary = {
        "n_replayed_incidents": len(live_incidents),
        "frozen_matcher": {
            "mean_top1_true_skill": round(mean_f, 4),
            "share_ge_75": round(
                float(np.mean([s >= 0.75 for s in frozen_skills])), 4
            ),
        },
        "updating_learning_loop": {
            "mean_top1_true_skill": round(mean_u, 4),
            "share_ge_75": round(
                float(np.mean([s >= 0.75 for s in updating_skills])), 4
            ),
        },
        "skill_difference": round(mean_u - mean_f, 4),
    }

    return eval_df, summary


if __name__ == "__main__":
    df, s = run_learning_loop_replay()
    print("Learning Loop Replay Summary:")
    print(s)
