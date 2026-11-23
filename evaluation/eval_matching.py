"""Evaluation 2 and Phase C2: Engineer Matching Evaluation.

Evaluates matching accuracy and true engineer skill using the hidden truth dataset.
Baselines:
1. Rota assignment (random available engineer, seed=42)
2. Actual assigned engineer in historical operations
3. Statistical Matcher (smoothed Bayesian success rate, relative speed, zone, availability)
4. ML Matcher (Phase C2: GradientBoostingClassifier + Regressor trained on history tickets)
"""

import sys
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from typing import Any, Dict, List, Tuple
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingClassifier, GradientBoostingRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from engine.matching import EngineerMatchingEngine


def run_matching_evaluation(
    data_dir: Path | str = "data",
    seed: int = 42,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Run engineer matching evaluation on the 60 live tickets/incidents."""
    data_path = Path(data_dir)
    ht_path = data_path / "engineers_hidden_truth.csv"
    if not ht_path.exists():
        raise FileNotFoundError(f"Hidden truth file not found at {ht_path}")

    # Load data strictly for evaluation
    ht_df = pd.read_csv(ht_path)
    skill_map = ht_df.set_index(["engineer_id", "vendor", "issue_type"])[
        "true_skill"
    ].to_dict()

    incidents_df = pd.read_csv(data_path / "incidents_final.csv")
    live_incidents = incidents_df[incidents_df["status"] == "live"].copy()

    raw_tickets = pd.read_csv(data_path / "tickets_final.csv")
    history_tickets = raw_tickets[raw_tickets["status"] == "history"].copy()
    live_tickets = raw_tickets[raw_tickets["status"] == "live"].set_index("incident_id")

    engineers_df = pd.read_csv(data_path / "engineers.csv")
    all_eng_ids = engineers_df["engineer_id"].tolist()
    avail_eng_ids = engineers_df[engineers_df["availability"] == "available"][
        "engineer_id"
    ].tolist()
    eng_by_id = engineers_df.set_index("engineer_id")

    # 1. Initialize Statistical Matcher
    matcher = EngineerMatchingEngine(
        engineers_df=engineers_df, tickets_df=raw_tickets
    )

    # 2. Train ML Matcher (Phase C2) on history tickets
    inc_by_id = incidents_df.set_index("incident_id")
    history_tickets["hours"] = history_tickets["incident_id"].map(inc_by_id["hours"])
    history_tickets["incident_zone"] = history_tickets["incident_id"].map(
        inc_by_id["zone"]
    )
    history_tickets["engineer_zone"] = history_tickets["resolved_by"].map(
        eng_by_id["base_zone"]
    )
    history_tickets["zone_match"] = (
        history_tickets["incident_zone"] == history_tickets["engineer_zone"]
    ).astype(int)

    features = [
        "vendor",
        "issue_type",
        "resolved_by",
        "priority_label",
        "hours",
        "zone_match",
    ]
    X_train = history_tickets[features].rename(columns={"resolved_by": "engineer_id"})
    y_cls = (history_tickets["outcome"] == "success").astype(int)
    y_reg = np.log(history_tickets["resolution_minutes"].clip(lower=1.0))

    preprocessor = ColumnTransformer(
        transformers=[
            (
                "cat",
                OneHotEncoder(handle_unknown="ignore"),
                ["vendor", "issue_type", "engineer_id", "priority_label"],
            ),
            ("num", "passthrough", ["hours", "zone_match"]),
        ]
    )

    clf = Pipeline(
        [
            ("prep", preprocessor),
            (
                "model",
                GradientBoostingClassifier(
                    n_estimators=100, random_state=seed, max_depth=3
                ),
            ),
        ]
    )
    reg = Pipeline(
        [
            ("prep", preprocessor),
            (
                "model",
                GradientBoostingRegressor(
                    n_estimators=100, random_state=seed, max_depth=3
                ),
            ),
        ]
    )

    clf.fit(X_train, y_cls)
    reg.fit(X_train, y_reg)

    # 3. Evaluation loops over live incidents
    np.random.seed(seed)

    records: List[Dict[str, Any]] = []

    matcher_top1_skills = []
    matcher_top3_best = []

    actual_top1_skills = []
    actual_top3_best = []

    rota_top1_skills = []
    rota_top3_best = []

    ml_top1_skills = []
    ml_top3_best = []

    for _, inc_row in live_incidents.iterrows():
        inc_id = inc_row["incident_id"]
        v = inc_row["vendor"]
        it = inc_row["issue_type"]
        z = inc_row["zone"]
        p_label = inc_row["priority_label"]
        hrs = inc_row["hours"]

        # True skills across all engineers for this incident
        eng_skills = {
            eid: skill_map.get((eid, v, it), 0.0) for eid in all_eng_ids
        }
        best_true_eng = max(eng_skills.keys(), key=lambda k: eng_skills[k])
        max_true_skill = eng_skills[best_true_eng]

        # Method A: Statistical Matcher
        recs_stat = matcher.recommend(inc_row, top_k=3)
        stat_top1_id = recs_stat[0]["engineer_id"]
        stat_top3_ids = [r["engineer_id"] for r in recs_stat]
        stat_skill = eng_skills[stat_top1_id]
        matcher_top1_skills.append(stat_skill)
        matcher_top3_best.append(best_true_eng in stat_top3_ids)

        # Method B: Actual Assigned Engineer
        actual_id = live_tickets.loc[inc_id, "resolved_by"]
        actual_skill = eng_skills.get(actual_id, 0.0)
        actual_top1_skills.append(actual_skill)
        actual_top3_best.append(actual_id == best_true_eng)

        # Method C: Rota Baseline (random available engineer)
        rota_picks = np.random.choice(avail_eng_ids, size=3, replace=False).tolist()
        rota_top1_id = rota_picks[0]
        rota_skill = eng_skills[rota_top1_id]
        rota_top1_skills.append(rota_skill)
        rota_top3_best.append(best_true_eng in rota_picks)

        # Method D: ML Matcher (Phase C2)
        cands_data = []
        for eid in all_eng_ids:
            zm = int(z == eng_by_id.loc[eid, "base_zone"])
            cands_data.append(
                {
                    "vendor": v,
                    "issue_type": it,
                    "engineer_id": eid,
                    "priority_label": p_label,
                    "hours": hrs,
                    "zone_match": zm,
                }
            )
        df_cands = pd.DataFrame(cands_data)
        pred_p = clf.predict_proba(df_cands)[:, 1]
        pred_log_t = reg.predict(df_cands)
        pred_t = np.exp(pred_log_t)

        # Score: 0.6*P(success) - 0.4*(time / 300)
        ml_scores = 0.6 * pred_p - 0.4 * (pred_t / 300.0)
        top_ml_indices = np.argsort(ml_scores)[::-1]
        ml_top3_ids = [all_eng_ids[i] for i in top_ml_indices[:3]]
        ml_top1_id = ml_top3_ids[0]
        ml_skill = eng_skills[ml_top1_id]
        ml_top1_skills.append(ml_skill)
        ml_top3_best.append(best_true_eng in ml_top3_ids)

        records.append(
            {
                "incident_id": inc_id,
                "vendor": v,
                "issue_type": it,
                "best_true_engineer": best_true_eng,
                "max_true_skill": max_true_skill,
                "stat_top1_engineer": stat_top1_id,
                "stat_top1_skill": stat_skill,
                "stat_top3_has_best": best_true_eng in stat_top3_ids,
                "actual_engineer": actual_id,
                "actual_skill": actual_skill,
                "rota_top1_engineer": rota_top1_id,
                "rota_top1_skill": rota_skill,
                "rota_top3_has_best": best_true_eng in rota_picks,
                "ml_top1_engineer": ml_top1_id,
                "ml_top1_skill": ml_skill,
                "ml_top3_has_best": best_true_eng in ml_top3_ids,
            }
        )

    eval_df = pd.DataFrame(records)

    summary = {
        "n_live_incidents": len(live_incidents),
        "statistical_matcher": {
            "mean_top1_true_skill": round(float(np.mean(matcher_top1_skills)), 4),
            "share_high_skill_ge_75": round(
                float(np.mean([s >= 0.75 for s in matcher_top1_skills])), 4
            ),
            "top3_includes_best": round(float(np.mean(matcher_top3_best)), 4),
        },
        "ml_matcher_c2": {
            "mean_top1_true_skill": round(float(np.mean(ml_top1_skills)), 4),
            "share_high_skill_ge_75": round(
                float(np.mean([s >= 0.75 for s in ml_top1_skills])), 4
            ),
            "top3_includes_best": round(float(np.mean(ml_top3_best)), 4),
        },
        "actual_assignment": {
            "mean_top1_true_skill": round(float(np.mean(actual_top1_skills)), 4),
            "share_high_skill_ge_75": round(
                float(np.mean([s >= 0.75 for s in actual_top1_skills])), 4
            ),
            "top3_includes_best": round(float(np.mean(actual_top3_best)), 4),
        },
        "rota_baseline": {
            "mean_top1_true_skill": round(float(np.mean(rota_top1_skills)), 4),
            "share_high_skill_ge_75": round(
                float(np.mean([s >= 0.75 for s in rota_top1_skills])), 4
            ),
            "top3_includes_best": round(float(np.mean(rota_top3_best)), 4),
        },
    }

    return eval_df, summary


if __name__ == "__main__":
    df, s = run_matching_evaluation()
    print("Matching Evaluation Summary:")
    print(pd.DataFrame(s).T)
