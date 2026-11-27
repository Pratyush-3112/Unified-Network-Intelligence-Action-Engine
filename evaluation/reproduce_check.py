"""Phase C6 – Independent Reproduction & Consistency Check.

Recomputes every headline number in results/summary_for_report.md directly from
data/*.csv (using shared deterministic baseline expectations in evaluation/common.py)
and asserts equality against the saved evaluation outputs (tolerance = 0.001).
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from evaluation.common import (
    random_applicable_fix_expected_success,
    random_cell_expected_precision,
    random_retrieval_expected_purity,
    rota_expected_skill,
    rota_expected_top3_prob,
)

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RESULTS = ROOT / "results"
TOL = 0.001


def verify_all(tol: float = TOL, verbose: bool = True) -> List[Tuple[str, float, float, bool]]:
    """Recompute all headline numbers from data/*.csv and assert equality vs results/*.csv."""
    incidents = pd.read_csv(DATA / "incidents_final.csv", parse_dates=["start_time"])
    tickets = pd.read_csv(DATA / "tickets_final.csv")
    engineers = pd.read_csv(DATA / "engineers.csv")
    truth_df = pd.read_csv(DATA / "engineers_hidden_truth.csv")
    fixes_df = pd.read_csv(DATA / "fix_catalogue.csv")
    cells_df = pd.read_csv(DATA / "cooper_cells.csv")
    kpi_df = pd.read_csv(DATA / "cooper_kpi_hourly.csv")

    live_inc = incidents[incidents["status"] == "live"].copy()
    hist_inc = incidents[incidents["status"] == "history"].copy()
    hist_tkts = tickets[tickets["status"] == "history"].copy()
    live_tkts = tickets[tickets["status"] == "live"].copy()

    # 1. Priority Queue Coverage
    tot_rev = float(live_inc["revenue_at_risk"].sum())
    tot_cust = float(live_inc["customers_affected"].sum())

    pri_top20_rev = float(live_inc.sort_values("priority_score", ascending=False).head(20)["revenue_at_risk"].sum() / tot_rev)
    sev_top20_rev = float(live_inc.sort_values("severity_z", ascending=False).head(20)["revenue_at_risk"].sum() / tot_rev)
    pri_top20_cust = float(live_inc.sort_values("priority_score", ascending=False).head(20)["customers_affected"].sum() / tot_cust)
    sev_top20_cust = float(live_inc.sort_values("severity_z", ascending=False).head(20)["customers_affected"].sum() / tot_cust)
    pri_top5_rev = float(live_inc.sort_values("priority_score", ascending=False).head(5)["revenue_at_risk"].sum() / tot_rev)
    sev_top5_rev = float(live_inc.sort_values("severity_z", ascending=False).head(5)["revenue_at_risk"].sum() / tot_rev)

    # 2. Matching (Skill-First, Oracle, Rota deterministic expectation)
    truth_map = truth_df.set_index(["engineer_id", "vendor", "issue_type"])["true_skill"].to_dict()
    bm_grp = hist_tkts.groupby(["vendor", "issue_type"])
    bm_p0 = bm_grp["outcome"].apply(lambda s: float((s == "success").sum() / max(len(s), 1))).to_dict()
    bm_med_t = bm_grp["resolution_minutes"].median().to_dict()
    glob_p0 = float((hist_tkts["outcome"] == "success").sum() / max(len(hist_tkts), 1))
    glob_med_t = float(hist_tkts["resolution_minutes"].median())

    eng_grp = hist_tkts.groupby(["resolved_by", "vendor", "issue_type"])
    eng_att = eng_grp["ticket_id"].count().to_dict()
    eng_suc = eng_grp["outcome"].apply(lambda s: int((s == "success").sum())).to_dict()
    eng_med_t = eng_grp["resolution_minutes"].median().to_dict()

    alpha = 5.0
    sf_skills, oracle_skills, rota_skills, sf_top3_hits, rota_top3_probs = [], [], [], [], []
    for _, inc in live_inc.iterrows():
        v, it, z = str(inc["vendor"]), str(inc["issue_type"]), str(inc["zone"])
        p0 = bm_p0.get((v, it), glob_p0)
        t_ref = bm_med_t.get((v, it), glob_med_t)

        avail_skills: Dict[str, float] = {}
        cands = []
        for _, erow in engineers.iterrows():
            eid = str(erow["engineer_id"])
            k = (eid, v, it)
            sm = (eng_suc.get(k, 0) + alpha * p0) / (eng_att.get(k, 0) + alpha)
            te = eng_med_t.get(k, t_ref)
            sp = float(np.clip((t_ref / te) / 1.5, 0.1, 1.0)) if te > 0 else 0.67
            sz = 1.0 if str(erow["base_zone"]) == z else 0.0
            avail = str(erow["availability"]).lower() == "available"
            ts = float(truth_map.get(k, 0.0))
            ss = 0.70 * sm + 0.30 * sp
            score = (ss + 0.001 * sz) if avail else (ss * 0.5)
            cands.append((1 if avail else 0, score, eid, ts))
            if avail:
                avail_skills[eid] = ts

        best_avail_eid = max(avail_skills.keys(), key=lambda x: avail_skills[x])
        oracle_skills.append(avail_skills[best_avail_eid])
        rota_skills.append(rota_expected_skill(avail_skills))
        rota_top3_probs.append(rota_expected_top3_prob(len(avail_skills)))

        cands.sort(key=lambda x: (x[0], x[1]), reverse=True)
        sf_skills.append(cands[0][3])
        sf_top3_hits.append(1.0 if any(c[2] == best_avail_eid for c in cands[:3]) else 0.0)

    sf_mean = float(np.mean(sf_skills))
    oracle_mean = float(np.mean(oracle_skills))
    rota_mean = float(np.mean(rota_skills))
    gap_closed = (sf_mean - rota_mean) / (oracle_mean - rota_mean) * 100.0
    sf_top3_rate = float(np.mean(sf_top3_hits))
    rota_top3_rate = float(np.mean(rota_top3_probs))

    # 3. Knowledge Hub
    cells_by_id = cells_df.set_index("cell_id")
    fixes_by_id = fixes_df.set_index("fix_id")
    fix_emp_succ = hist_tkts.groupby("fix_id")["outcome"].apply(lambda s: float((s == "success").sum() / len(s))).to_dict()
    for fid, row in fixes_by_id.iterrows():
        if str(fid) not in fix_emp_succ:
            fix_emp_succ[str(fid)] = float(row.get("base_success", 0.75))

    def fix_app(frow: pd.Series, irow: pd.Series, bw: float) -> bool:
        fid = str(frow.name)
        fv = str(frow.get("vendor", "Any"))
        if fv != "Any" and fv != str(irow["vendor"]):
            return False
        if str(frow.get("issue_type", "")) != str(irow["issue_type"]):
            return False
        if fid == "F06" and bw >= 100.0:
            return False
        if fid == "F16" and not (float(irow.get("mean_thp_mbps", 10.0)) < 0.5 or float(irow.get("thp_drop_pct", 0.0)) >= 90.0):
            return False
        return True

    hist_docs = hist_tkts.apply(
        lambda r: f"{r.get('issue_type', '')} {r.get('vendor', '')} {str(r.get('symptom_text', '') or '')} {str(r.get('radio_evidence', '') or '')}",
        axis=1,
    ).tolist()
    vec = TfidfVectorizer(stop_words="english", token_pattern=r"(?u)\b\w+\b", ngram_range=(1, 2))
    hist_mat = vec.fit_transform(hist_docs)
    hist_issues = hist_tkts["issue_type"].tolist()

    b_pur, p_pur, r_pur, rec_s, rand_s, app_flags = [], [], [], [], [], []
    for _, inc in live_inc.iterrows():
        cid = str(inc["cell_id"])
        bw = float(cells_by_id.loc[cid, "dl_bandwidth_mhz"]) if cid in cells_by_id.index else 10.0
        it = str(inc["issue_type"])
        q = f"{it} {inc.get('vendor', '')} {str(inc.get('radio_evidence', '') or '')}"
        sims = cosine_similarity(vec.transform([q]), hist_mat).flatten()

        p_idx = np.argsort(-sims)[:3]
        p_pur.append(float(np.mean([hist_issues[i] == it for i in p_idx])))

        b_sims = np.minimum(1.0, sims + np.where(hist_tkts["issue_type"].values == it, 0.35, 0.0))
        top_k = np.argsort(-b_sims)[:8]
        b_pur.append(float(np.mean([hist_issues[i] == it for i in top_k[:3]])))
        r_pur.append(random_retrieval_expected_purity(hist_issues, it))

        scored: Dict[str, float] = {}
        for i in top_k:
            hr = hist_tkts.iloc[i]
            fid = str(hr["fix_id"])
            if fid in fixes_by_id.index and fix_app(fixes_by_id.loc[fid], inc, bw):
                scored[fid] = scored.get(fid, 0.0) + float(b_sims[i]) * (1.0 if str(hr["outcome"]) == "success" else 0.2)
        for fid in list(scored):
            scored[fid] += fix_emp_succ.get(fid, 0.75) * 0.5
        if not scored:
            for fid, fm in fixes_by_id.iterrows():
                if fix_app(fm, inc, bw):
                    scored[str(fid)] = fix_emp_succ.get(str(fid), 0.75) * 0.5

        best_fid = max(scored.items(), key=lambda x: x[1])[0]
        app_flags.append(1.0 if fix_app(fixes_by_id.loc[best_fid], inc, bw) else 0.0)
        rec_s.append(fix_emp_succ.get(best_fid, 0.75))

        app_fids = [str(fid) for fid, fm in fixes_by_id.iterrows() if fix_app(fm, inc, bw)]
        rand_s.append(random_applicable_fix_expected_success(app_fids, fix_emp_succ))

    # 4. Proactive Optimisation
    train_kpi = kpi_df[kpi_df["split"] == "train"]
    kpi_prof = train_kpi.groupby("cell_id").agg(med_load=("load_users", "median"), mean_cqi=("mean_cqi", "mean"), med_thp=("thp_dl_mbps", "median"))
    kpi_std = (kpi_prof - kpi_prof.mean()) / kpi_prof.std().replace(0, 1)
    hist_recur = hist_inc.groupby(["cell_id", "issue_type"]).size().to_dict()
    live_hits = set(zip(live_inc["cell_id"], live_inc["issue_type"]))

    opt_hits, rand_opt_exp = [], []
    for _, tkt in hist_tkts[hist_tkts["outcome"] == "success"].iterrows():
        sc = str(tkt["cell_id"])
        if sc not in cells_by_id.index:
            continue
        v, it, fid = str(tkt["vendor"]), str(tkt["issue_type"]), str(tkt["fix_id"])
        band = str(cells_by_id.loc[sc, "band"])
        s_site = str(cells_by_id.loc[sc, "site_id"])
        raw_nbr = str(cells_by_id.loc[sc].get("neighbours_other_sites", ""))
        s_nbrs = set(raw_nbr.split("|")) if raw_nbr and raw_nbr != "nan" else set()
        fmeta = fixes_by_id.loc[fid] if fid in fixes_by_id.index else None

        pool_df = cells_by_id[(cells_by_id["vendor"] == v) & (cells_by_id["band"] == band) & (cells_by_id.index != sc)]
        if pool_df.empty:
            continue

        src_vec = kpi_std.loc[sc].values
        cands_opt = []
        for cid, crow in pool_df.iterrows():
            if fmeta is not None:
                c_inc = pd.Series({"vendor": v, "issue_type": it, "mean_thp_mbps": float(kpi_prof.loc[cid, "med_thp"]), "thp_drop_pct": 0.0})
                if not fix_app(fmeta, c_inc, float(crow["dl_bandwidth_mhz"])):
                    continue
            dist = float(np.linalg.norm(src_vec - kpi_std.loc[cid].values))
            rc = int(hist_recur.get((cid, it), 0))
            cands_opt.append((dist - (0.8 if str(crow["site_id"]) == s_site else 0.0) - (0.5 if cid in s_nbrs else 0.0) - 0.5 * rc, cid))
        cands_opt.sort(key=lambda x: x[0])
        opt_hits.append(1.0 if any((cid, it) in live_hits for _, cid in cands_opt[:3]) else 0.0)
        rand_opt_exp.append(random_cell_expected_precision(pool_df.index.tolist(), live_hits, it, k=3))

    # 5. Learning Loop Replay
    live_sorted = live_inc.sort_values("start_time")
    live_tkts_idx = live_tkts.set_index("incident_id")
    d_att, d_suc = dict(eng_att), dict(eng_suc)
    d_times: Dict[Tuple[str, str, str], List[float]] = {k: g["resolution_minutes"].dropna().tolist() for k, g in eng_grp}
    f_rep, u_rep = [], []
    for _, inc in live_sorted.iterrows():
        iid, v, it, z = str(inc["incident_id"]), str(inc["vendor"]), str(inc["issue_type"]), str(inc["zone"])
        p0, t_ref = bm_p0.get((v, it), glob_p0), bm_med_t.get((v, it), glob_med_t)
        bf, bu = (-1, -1.0, 0.0), (-1, -1.0, 0.0)
        for _, erow in engineers.iterrows():
            eid = str(erow["engineer_id"])
            k = (eid, v, it)
            sz = 1.0 if str(erow["base_zone"]) == z else 0.0
            av = 1 if str(erow["availability"]).lower() == "available" else 0
            ts = float(truth_map.get(k, 0.0))

            fsm = (eng_suc.get(k, 0) + alpha * p0) / (eng_att.get(k, 0) + alpha)
            fte = eng_med_t.get(k, t_ref)
            fsp = float(np.clip((t_ref / fte) / 1.5, 0.1, 1.0)) if fte > 0 else 0.67
            fsc = (0.70 * fsm + 0.30 * fsp + 0.001 * sz) if av else 0.5 * (0.70 * fsm + 0.30 * fsp)
            if (av, fsc) > bf[:2]:
                bf = (av, fsc, ts)

            usm = (d_suc.get(k, 0) + alpha * p0) / (d_att.get(k, 0) + alpha)
            ul = d_times.get(k, [])
            ute = float(np.median(ul)) if ul else t_ref
            usp = float(np.clip((t_ref / ute) / 1.5, 0.1, 1.0)) if ute > 0 else 0.67
            usc = (0.70 * usm + 0.30 * usp + 0.001 * sz) if av else 0.5 * (0.70 * usm + 0.30 * usp)
            if (av, usc) > bu[:2]:
                bu = (av, usc, ts)

        f_rep.append(bf[2])
        u_rep.append(bu[2])
        tr = live_tkts_idx.loc[iid]
        uk = (str(tr["resolved_by"]), v, it)
        d_att[uk] = d_att.get(uk, 0) + 1
        if str(tr["outcome"]) == "success":
            d_suc[uk] = d_suc.get(uk, 0) + 1
        d_times.setdefault(uk, []).append(float(tr["resolution_minutes"]))

    rep_delta = float(np.mean(u_rep) - np.mean(f_rep))

    # Load saved evaluation outputs from results/*.csv and compare!
    pri_df = pd.read_csv(RESULTS / "eval_priority.csv")
    mat_df = pd.read_csv(RESULTS / "eval_matching.csv")
    kno_df = pd.read_csv(RESULTS / "eval_knowledge.csv")
    opt_df = pd.read_csv(RESULTS / "eval_optimisation.csv")
    rep_df = pd.read_csv(RESULTS / "eval_replay.csv")

    saved_pri20_rev = float(pri_df[(pri_df["policy"] == "Priority Score") & (pri_df["k"] == 20)]["revenue_covered_pct"].iloc[0] / 100.0)
    saved_sev20_rev = float(pri_df[(pri_df["policy"] == "Severity Only") & (pri_df["k"] == 20)]["revenue_covered_pct"].iloc[0] / 100.0)
    saved_pri20_cust = float(pri_df[(pri_df["policy"] == "Priority Score") & (pri_df["k"] == 20)]["customers_covered_pct"].iloc[0] / 100.0)
    saved_sev20_cust = float(pri_df[(pri_df["policy"] == "Severity Only") & (pri_df["k"] == 20)]["customers_covered_pct"].iloc[0] / 100.0)
    saved_pri5_rev = float(pri_df[(pri_df["policy"] == "Priority Score") & (pri_df["k"] == 5)]["revenue_covered_pct"].iloc[0] / 100.0)
    saved_sev5_rev = float(pri_df[(pri_df["policy"] == "Severity Only") & (pri_df["k"] == 5)]["revenue_covered_pct"].iloc[0] / 100.0)

    saved_sf = float(mat_df["skill_first_top1_skill"].mean())
    saved_oracle = float(mat_df["oracle_skill"].mean())
    saved_rota = float(mat_df["rota_top1_skill"].mean())
    saved_gap_closed = (saved_sf - saved_rota) / (saved_oracle - saved_rota) * 100.0

    saved_b_pur = float(kno_df["boosted_issue_match_top3"].mean())
    saved_p_pur = float(kno_df["plain_issue_match_top3"].mean())
    saved_r_pur = float(kno_df["random_issue_match_top3"].mean())
    saved_app = float(kno_df["is_applicable"].mean())
    saved_rec_s = float(kno_df["fix_historical_success"].mean())
    saved_rand_s = float(kno_df["random_fix_historical_success"].mean())

    saved_opt = float(opt_df["opt_hit"].mean())
    saved_rand_opt = float(opt_df["random_expected_hit"].mean())

    saved_rep_delta = float((rep_df["updating_true_skill"] - rep_df["frozen_true_skill"]).mean())

    comparisons: List[Tuple[str, float, float, bool]] = []
    for name, repro, saved in [
        ("Priority Top-20 Revenue", pri_top20_rev, saved_pri20_rev),
        ("Severity Top-20 Revenue", sev_top20_rev, saved_sev20_rev),
        ("Priority Top-20 Customers", pri_top20_cust, saved_pri20_cust),
        ("Severity Top-20 Customers", sev_top20_cust, saved_sev20_cust),
        ("Priority Top-5 Revenue", pri_top5_rev, saved_pri5_rev),
        ("Severity Top-5 Revenue", sev_top5_rev, saved_sev5_rev),
        ("Matching Skill-First Mean Skill", sf_mean, saved_sf),
        ("Matching Oracle Mean Skill", oracle_mean, saved_oracle),
        ("Matching Rota Expected Skill", rota_mean, saved_rota),
        ("Matching Oracle Gap Closed (%)", gap_closed / 100.0, saved_gap_closed / 100.0),
        ("Knowledge Boosted Purity", float(np.mean(b_pur)), saved_b_pur),
        ("Knowledge Plain Purity", float(np.mean(p_pur)), saved_p_pur),
        ("Knowledge Random Purity", float(np.mean(r_pur)), saved_r_pur),
        ("Knowledge Applicability Rate", float(np.mean(app_flags)), saved_app),
        ("Knowledge Rec Fix Success", float(np.mean(rec_s)), saved_rec_s),
        ("Knowledge Rand Fix Expected Success", float(np.mean(rand_s)), saved_rand_s),
        ("Proactive Optimisation Precision", float(np.mean(opt_hits)), saved_opt),
        ("Proactive Analytic Random Precision", float(np.mean(rand_opt_exp)), saved_rand_opt),
        ("Learning Loop Replay Delta", rep_delta, saved_rep_delta),
    ]:
        ok = abs(repro - saved) <= tol
        comparisons.append((name, repro, saved, ok))
        if verbose:
            print(f"  [{'PASS' if ok else 'FAIL'}] {name:38s} | repro={repro:8.5f} | saved={saved:8.5f} | diff={abs(repro-saved):.6f}")

    return comparisons


if __name__ == "__main__":
    print("=" * 72)
    print("PHASE C6: INDEPENDENT REPRODUCTION VS SAVED RESULTS (tol = 0.001)")
    print("=" * 72)
    res = verify_all(tol=TOL, verbose=True)
    all_ok = all(x[3] for x in res)
    print("\n" + ("ALL CHECKS PASSED." if all_ok else "SOME CHECKS FAILED."))
    sys.exit(0 if all_ok else 1)
