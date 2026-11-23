"""Evaluation 3: Knowledge Hub and Copilot Fix Recommendation Evaluation.

Evaluates on the 60 live incidents / tickets:
1. Top-3 retrieved tickets sharing the incident's issue_type (retrieval purity rate)
   - Boosted TF-IDF vs Plain TF-IDF (no boost) vs Random retrieval baseline.
2. Recommended fix applicability rate (verified 100%).
3. Mean historical success rate of recommended fix vs random applicable fix.
4. Confidence calibration table (confidence bins vs historical success).
"""

import sys
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from typing import Any, Dict, List, Tuple
import numpy as np
import pandas as pd
from sklearn.metrics.pairwise import cosine_similarity

from engine.knowledge import KnowledgeHub, is_fix_applicable
from engine.loader import load_fix_catalogue, load_incidents


def run_knowledge_evaluation(
    data_dir: Path | str = "data",
    seed: int = 42,
) -> Tuple[pd.DataFrame, Dict[str, Any], pd.DataFrame]:
    """Run evaluation for Knowledge Hub on live incidents."""
    np.random.seed(seed)

    hub = KnowledgeHub()
    incidents = load_incidents(data_dir=data_dir)
    live_incidents = incidents[incidents["status"] == "live"].copy()
    fixes = load_fix_catalogue(data_dir=data_dir).set_index("fix_id")

    n_live = len(live_incidents)

    # Baselines:
    # 1. Proposed: Boosted TF-IDF Knowledge Hub
    # 2. Plain TF-IDF (no issue_type boost)
    # 3. Random retrieval from history pool

    records = []
    boosted_matches = []
    plain_matches = []
    random_matches = []

    applicable_checks = []
    rec_hist_successes = []
    rand_hist_successes = []
    confidences = []

    history_indices = list(range(len(hub.history_tickets)))

    for _, inc_row in live_incidents.iterrows():
        inc_id = str(inc_row["incident_id"])
        target_issue = str(inc_row["issue_type"])

        # 1. Boosted TF-IDF
        ret_boosted = hub.retrieve_similar(inc_row, k=8, boost_issue_type=0.35)
        top3_boosted = ret_boosted[:3]
        b_rate = (
            sum(t["issue_type"] == target_issue for t in top3_boosted) / 3.0
        )
        boosted_matches.append(b_rate)

        # 2. Plain TF-IDF (boost=0.0)
        ret_plain = hub.retrieve_similar(inc_row, k=8, boost_issue_type=0.0)
        top3_plain = ret_plain[:3]
        p_rate = sum(t["issue_type"] == target_issue for t in top3_plain) / 3.0
        plain_matches.append(p_rate)

        # 3. Random retrieval
        rand_idxs = np.random.choice(history_indices, size=3, replace=False)
        r_rate = (
            sum(
                hub.history_tickets.iloc[i]["issue_type"] == target_issue
                for i in rand_idxs
            )
            / 3.0
        )
        random_matches.append(r_rate)

        # Fix Recommendation
        rec = hub.recommend_fix(inc_row, k=8)
        fid = rec["fix_id"]
        fix_row = fixes.loc[fid]

        # Applicability verification
        app = is_fix_applicable(fix_row, inc_row)
        applicable_checks.append(app)

        # Historical success rate of the fix
        rec_succ = hub.fix_historical_success.get(fid, 0.75)
        rec_hist_successes.append(rec_succ)
        confidences.append(rec["confidence"])

        # Random applicable fix baseline
        app_fids = [
            str(f_id)
            for f_id, f_data in fixes.iterrows()
            if is_fix_applicable(f_data, inc_row)
        ]
        rand_fid = np.random.choice(app_fids)
        rand_succ = hub.fix_historical_success.get(rand_fid, 0.75)
        rand_hist_successes.append(rand_succ)

        records.append(
            {
                "incident_id": inc_id,
                "issue_type": target_issue,
                "vendor": inc_row["vendor"],
                "boosted_issue_match_top3": b_rate,
                "plain_issue_match_top3": p_rate,
                "random_issue_match_top3": r_rate,
                "recommended_fix_id": fid,
                "recommended_fix_name": rec["fix_name"],
                "is_applicable": app,
                "confidence": rec["confidence"],
                "fix_historical_success": rec_succ,
                "random_applicable_fix_id": rand_fid,
                "random_fix_historical_success": rand_succ,
            }
        )

    eval_df = pd.DataFrame(records)

    # Calibration table: bin confidences into [0..0.6, 0.6..0.75, 0.75..0.9, 0.9..1.0]
    df_cal = pd.DataFrame(
        {"confidence": confidences, "historical_success": rec_hist_successes}
    )
    df_cal["confidence_bin"] = pd.cut(
        df_cal["confidence"],
        bins=[0.0, 0.60, 0.75, 0.90, 1.0],
        include_lowest=True,
    )
    calibration_table = (
        df_cal.groupby("confidence_bin", observed=False)["historical_success"]
        .agg(
            tickets_count="count",
            mean_historical_success="mean",
            mean_confidence=lambda s: df_cal.loc[s.index, "confidence"].mean(),
        )
        .reset_index()
    )

    summary = {
        "n_live_incidents": n_live,
        "retrieval_issue_type_match_top3": {
            "boosted_tfidf_knowledge_hub": round(
                float(np.mean(boosted_matches)), 4
            ),
            "plain_tfidf_baseline": round(float(np.mean(plain_matches)), 4),
            "random_retrieval_baseline": round(
                float(np.mean(random_matches)), 4
            ),
        },
        "fix_recommendation": {
            "applicability_rate": round(float(np.mean(applicable_checks)), 4),
            "recommended_fix_mean_hist_success": round(
                float(np.mean(rec_hist_successes)), 4
            ),
            "random_applicable_fix_mean_hist_success": round(
                float(np.mean(rand_hist_successes)), 4
            ),
            "mean_confidence": round(float(np.mean(confidences)), 4),
        },
    }

    return eval_df, summary, calibration_table


if __name__ == "__main__":
    df, s, cal = run_knowledge_evaluation()
    print("Knowledge Hub Evaluation Summary:")
    print(s)
    print("\nCalibration Table:")
    print(cal)
