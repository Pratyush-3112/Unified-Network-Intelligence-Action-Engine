"""Phase C5 (Trust Check) – Independent Reproduction Script.

Recomputes every headline number in results/summary_for_report.md directly
from data/*.csv, independently of any earlier evaluation code or engine imports.

Usage:
    ./.venv/bin/python evaluation/reproduce_check.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RESULTS = ROOT / "results"

SEED = 42
N_BOOT = 1000
SECTION = "=" * 72


def boot_mean_ci(values: np.ndarray, n_boot: int = N_BOOT, seed: int = SEED) -> Tuple[float, float, float]:
    """Return (mean, 2.5% percentile, 97.5% percentile)."""
    rng = np.random.default_rng(seed)
    obs = float(np.mean(values))
    samples = rng.choice(values, size=(n_boot, len(values)), replace=True)
    means = np.mean(samples, axis=1)
    return obs, float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def boot_paired_diff_ci(a: np.ndarray, b: np.ndarray, n_boot: int = N_BOOT, seed: int = SEED) -> Tuple[float, float, float]:
    """Return (mean(a-b), 2.5%, 97.5%) via paired bootstrap."""
    rng = np.random.default_rng(seed)
    obs = float(np.mean(a) - np.mean(b))
    idx = rng.choice(len(a), size=(n_boot, len(a)), replace=True)
    diffs = np.mean(a[idx], axis=1) - np.mean(b[idx], axis=1)
    return obs, float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))


# =====================================================================
# 0. LOAD RAW DATA DIRECTLY FROM data/*.csv
# =====================================================================
print(SECTION)
print("0. LOADING RAW DATA FROM data/*.csv")
print(SECTION)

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

total_rev = float(live_inc["revenue_at_risk"].sum())
total_cust = int(live_inc["customers_affected"].sum())

print(f"Live incidents:     {len(live_inc)}")
print(f"History incidents:  {len(hist_inc)}")
print(f"History tickets:    {len(hist_tkts)}")
print(f"Live tickets:       {len(live_tkts)}")
print(f"Engineers:          {len(engineers)}")
print(f"True-skill entries: {len(truth_df)}")
print(f"Live total revenue at risk: INR {total_rev:,.2f}")
print(f"Live total customers:       {total_cust:,}")


# =====================================================================
# 1. PRIORITY QUEUE COVERAGE TABLE (1,000 bootstrap resamples, seed 42)
# =====================================================================
print("\n" + SECTION)
print("1. PRIORITY QUEUE COVERAGE (N=60 live incidents, B=1,000, seed=42)")
print(SECTION)


def compute_coverage_point(df: pd.DataFrame, sort_col: str, asc: bool, k: int, val_col: str) -> float:
    denom = float(df[val_col].sum())
    if denom <= 0:
        return 0.0
    return float(df.sort_values(sort_col, ascending=asc).head(k)[val_col].sum() / denom)


print("\nRaw intermediate point sums:")
for k in (5, 10, 20):
    pri_rev_sum = float(live_inc.sort_values("priority_score", ascending=False).head(k)["revenue_at_risk"].sum())
    sev_rev_sum = float(live_inc.sort_values("severity_z", ascending=False).head(k)["revenue_at_risk"].sum())
    fcfs_rev_sum = float(live_inc.sort_values("start_time", ascending=True).head(k)["revenue_at_risk"].sum())
    pri_cust_sum = int(live_inc.sort_values("priority_score", ascending=False).head(k)["customers_affected"].sum())
    sev_cust_sum = int(live_inc.sort_values("severity_z", ascending=False).head(k)["customers_affected"].sum())
    print(
        f"  k={k:2d} | Pri Rev=INR {pri_rev_sum:9,.2f} ({pri_rev_sum/total_rev*100:5.2f}%) | "
        f"Sev Rev=INR {sev_rev_sum:9,.2f} ({sev_rev_sum/total_rev*100:5.2f}%) | "
        f"FCFS Rev=INR {fcfs_rev_sum:9,.2f} ({fcfs_rev_sum/total_rev*100:5.2f}%) | "
        f"Pri Cust={pri_cust_sum:6,} ({pri_cust_sum/total_cust*100:5.2f}%) | "
        f"Sev Cust={sev_cust_sum:6,} ({sev_cust_sum/total_cust*100:5.2f}%)"
    )

rng_pri = np.random.default_rng(SEED)
n_live = len(live_inc)
boot_indices = [rng_pri.integers(0, n_live, size=n_live) for _ in range(N_BOOT)]

priority_table: Dict[int, Dict[str, Tuple[float, float, float]]] = {}
print("\nBootstrap 95% CIs (resampling 60 live incidents, 1,000 resamples):")
for k in (5, 10, 20):
    priority_table[k] = {}
    rev_samples: Dict[str, List[float]] = {"pri": [], "sev": [], "fcfs": []}
    cust_samples: Dict[str, List[float]] = {"pri": [], "sev": []}

    for idx in boot_indices:
        b_df = live_inc.iloc[idx]
        rev_samples["pri"].append(compute_coverage_point(b_df, "priority_score", False, k, "revenue_at_risk") * 100.0)
        rev_samples["sev"].append(compute_coverage_point(b_df, "severity_z", False, k, "revenue_at_risk") * 100.0)
        rev_samples["fcfs"].append(compute_coverage_point(b_df, "start_time", True, k, "revenue_at_risk") * 100.0)
        cust_samples["pri"].append(compute_coverage_point(b_df, "priority_score", False, k, "customers_affected") * 100.0)
        cust_samples["sev"].append(compute_coverage_point(b_df, "severity_z", False, k, "customers_affected") * 100.0)

    obs_pri_rev = compute_coverage_point(live_inc, "priority_score", False, k, "revenue_at_risk") * 100.0
    obs_sev_rev = compute_coverage_point(live_inc, "severity_z", False, k, "revenue_at_risk") * 100.0
    obs_fcfs_rev = compute_coverage_point(live_inc, "start_time", True, k, "revenue_at_risk") * 100.0
    obs_pri_cust = compute_coverage_point(live_inc, "priority_score", False, k, "customers_affected") * 100.0
    obs_sev_cust = compute_coverage_point(live_inc, "severity_z", False, k, "customers_affected") * 100.0

    rev_diff = np.array(rev_samples["pri"]) - np.array(rev_samples["sev"])
    cust_diff = np.array(cust_samples["pri"]) - np.array(cust_samples["sev"])

    priority_table[k]["pri_rev"] = (obs_pri_rev, float(np.percentile(rev_samples["pri"], 2.5)), float(np.percentile(rev_samples["pri"], 97.5)))
    priority_table[k]["sev_rev"] = (obs_sev_rev, float(np.percentile(rev_samples["sev"], 2.5)), float(np.percentile(rev_samples["sev"], 97.5)))
    priority_table[k]["fcfs_rev"] = (obs_fcfs_rev, float(np.percentile(rev_samples["fcfs"], 2.5)), float(np.percentile(rev_samples["fcfs"], 97.5)))
    priority_table[k]["rev_diff"] = (obs_pri_rev - obs_sev_rev, float(np.percentile(rev_diff, 2.5)), float(np.percentile(rev_diff, 97.5)))
    priority_table[k]["cust_diff"] = (obs_pri_cust - obs_sev_cust, float(np.percentile(cust_diff, 2.5)), float(np.percentile(cust_diff, 97.5)))
    priority_table[k]["pri_cust"] = (obs_pri_cust, float(np.percentile(cust_samples["pri"], 2.5)), float(np.percentile(cust_samples["pri"], 97.5)))
    priority_table[k]["sev_cust"] = (obs_sev_cust, float(np.percentile(cust_samples["sev"], 2.5)), float(np.percentile(cust_samples["sev"], 97.5)))

    print(
        f"  Top {k:2d} | Pri Rev: {obs_pri_rev:5.2f}% [{priority_table[k]['pri_rev'][1]:4.1f}%, {priority_table[k]['pri_rev'][2]:4.1f}%] | "
        f"Sev Rev: {obs_sev_rev:5.2f}% [{priority_table[k]['sev_rev'][1]:4.1f}%, {priority_table[k]['sev_rev'][2]:4.1f}%] | "
        f"Rev Delta: {priority_table[k]['rev_diff'][0]:+5.2f}% [{priority_table[k]['rev_diff'][1]:+4.1f}%, {priority_table[k]['rev_diff'][2]:+4.1f}%] | "
        f"Cust Delta: {priority_table[k]['cust_diff'][0]:+5.2f}% [{priority_table[k]['cust_diff'][1]:+4.1f}%, {priority_table[k]['cust_diff'][2]:+4.1f}%]"
    )


# =====================================================================
# 2. ENGINEER MATCHING HEADLINE NUMBERS (Directly from data/*.csv)
# =====================================================================
print("\n" + SECTION)
print("2. ENGINEER MATCHING (Directly from tickets_final, engineers, truth)")
print(SECTION)

truth_map = truth_df.set_index(["engineer_id", "vendor", "issue_type"])["true_skill"].to_dict()

# Compute historical stats from tickets_final.csv (history only)
grouped_bm = hist_tkts.groupby(["vendor", "issue_type"])
bm_p0 = grouped_bm["outcome"].apply(lambda s: float((s == "success").sum() / max(len(s), 1))).to_dict()
bm_med_t = grouped_bm["resolution_minutes"].median().to_dict()
global_p0 = float((hist_tkts["outcome"] == "success").sum() / max(len(hist_tkts), 1))
global_med_t = float(hist_tkts["resolution_minutes"].median())

eng_grp = hist_tkts.groupby(["resolved_by", "vendor", "issue_type"])
eng_att = eng_grp["ticket_id"].count().to_dict()
eng_succ = eng_grp["outcome"].apply(lambda s: int((s == "success").sum())).to_dict()
eng_med_t = eng_grp["resolution_minutes"].median().to_dict()

ALPHA = 5.0
rng_rota = np.random.default_rng(SEED)

sf_skills, so_skills, ss_skills, ff_skills, rota_skills, oracle_skills = [], [], [], [], [], []
sf_top3_best, rota_top3_best = [], []

for _, inc in live_inc.iterrows():
    v = str(inc["vendor"])
    it = str(inc["issue_type"])
    z = str(inc["zone"])
    p0 = bm_p0.get((v, it), global_p0)
    t_ref = bm_med_t.get((v, it), global_med_t)

    cands = []
    avail_pool = []
    for _, erow in engineers.iterrows():
        eid = str(erow["engineer_id"])
        k = (eid, v, it)
        att = eng_att.get(k, 0)
        suc = eng_succ.get(k, 0)
        sm_succ = (suc + ALPHA * p0) / (att + ALPHA)

        t_eng = eng_med_t.get(k, t_ref)
        speed = float(np.clip((t_ref / t_eng) / 1.5, 0.1, 1.0)) if t_eng > 0 else 0.67
        same_z = 1.0 if str(erow["base_zone"]) == z else 0.0
        is_avail = 1.0 if str(erow["availability"]).lower() == "available" else 0.0
        load_pen = float(erow["current_workload"]) / 5.0

        ts = float(truth_map.get(k, 0.5))

        skill_speed = 0.70 * sm_succ + 0.30 * speed
        sf_prio = 1 if is_avail == 1.0 else 0
        sf_score = (skill_speed + 0.001 * same_z) if is_avail == 1.0 else (skill_speed * 0.5)
        ff_score = 0.45 * sm_succ + 0.20 * speed + 0.15 * same_z + 0.10 * is_avail - 0.10 * load_pen

        cands.append({
            "eid": eid, "true_skill": ts, "is_avail": is_avail,
            "sf_key": (sf_prio, sf_score),
            "so_key": (1, sm_succ),
            "ss_key": (1, skill_speed),
            "ff_key": (1, ff_score),
        })
        if is_avail == 1.0:
            avail_pool.append((eid, ts))

    best_avail_eid, best_avail_ts = max(avail_pool, key=lambda x: x[1])
    oracle_skills.append(best_avail_ts)

    # Rota: random available engineer
    rota_order = list(avail_pool)
    rng_rota.shuffle(rota_order)
    rota_skills.append(rota_order[0][1])
    rota_top3_best.append(1.0 if any(e == best_avail_eid for e, _ in rota_order[:3]) else 0.0)

    sf_sorted = sorted(cands, key=lambda c: c["sf_key"], reverse=True)
    so_sorted = sorted(cands, key=lambda c: c["so_key"], reverse=True)
    ss_sorted = sorted(cands, key=lambda c: c["ss_key"], reverse=True)
    ff_sorted = sorted(cands, key=lambda c: c["ff_key"], reverse=True)

    sf_skills.append(sf_sorted[0]["true_skill"])
    so_skills.append(so_sorted[0]["true_skill"])
    ss_skills.append(ss_sorted[0]["true_skill"])
    ff_skills.append(ff_sorted[0]["true_skill"])
    sf_top3_best.append(1.0 if any(c["eid"] == best_avail_eid for c in sf_sorted[:3]) else 0.0)

sf_arr = np.array(sf_skills)
rota_arr = np.array(rota_skills)
oracle_arr = np.array(oracle_skills)

sf_mean, sf_lo, sf_hi = boot_mean_ci(sf_arr)
rota_mean, rota_lo, rota_hi = boot_mean_ci(rota_arr)
oracle_mean, oracle_lo, oracle_hi = boot_mean_ci(oracle_arr)

gap_denom = oracle_mean - rota_mean
gap_closed_obs = (sf_mean - rota_mean) / gap_denom * 100.0

rng_gc = np.random.default_rng(SEED)
gc_boots = []
for _ in range(N_BOOT):
    idx = rng_gc.integers(0, len(sf_arr), size=len(sf_arr))
    d = np.mean(oracle_arr[idx]) - np.mean(rota_arr[idx])
    if d > 0:
        gc_boots.append((np.mean(sf_arr[idx]) - np.mean(rota_arr[idx])) / d * 100.0)
gc_lo, gc_hi = float(np.percentile(gc_boots, 2.5)), float(np.percentile(gc_boots, 97.5))

sf_top3_pct = float(np.mean(sf_top3_best) * 100.0)
rota_top3_pct = float(np.mean(rota_top3_best) * 100.0)

print(f"Raw intermediate means:")
print(f"  ORACLE (best available):   {oracle_mean:.4f} [{oracle_lo:.4f}, {oracle_hi:.4f}]")
print(f"  Skill-First (default):     {sf_mean:.4f} [{sf_lo:.4f}, {sf_hi:.4f}]")
print(f"  Skill-Only (ablation):     {np.mean(so_skills):.4f}")
print(f"  Skill+Speed (ablation):    {np.mean(ss_skills):.4f}")
print(f"  Full Formula (ablation):   {np.mean(ff_skills):.4f}")
print(f"  Rota baseline (seed=42):   {rota_mean:.4f} [{rota_lo:.4f}, {rota_hi:.4f}]")
print(f"  Oracle Gap Closed (SF):    {gap_closed_obs:.2f}% [{gc_lo:.2f}%, {gc_hi:.2f}%]")
print(f"  Top-3 Best Available (SF): {sf_top3_pct:.1f}% vs Rota {rota_top3_pct:.1f}%")


# =====================================================================
# 3. KNOWLEDGE HUB HEADLINE NUMBERS (Directly from data/*.csv)
# =====================================================================
print("\n" + SECTION)
print("3. KNOWLEDGE HUB (Directly from tickets_final, fix_catalogue, cooper_cells)")
print(SECTION)

cells_by_id = cells_df.set_index("cell_id")
live_inc_by_id = live_inc.set_index("incident_id")
fixes_by_id = fixes_df.set_index("fix_id")

# TF-IDF over history symptom_text + issue_type + vendor + radio_evidence
def build_doc(row: pd.Series) -> str:
    return f"{row.get('issue_type', '')} {row.get('vendor', '')} {str(row.get('symptom_text', '') or '')} {str(row.get('radio_evidence', '') or '')}"

hist_docs = hist_tkts.apply(build_doc, axis=1).tolist()
vec = TfidfVectorizer(stop_words="english", token_pattern=r"(?u)\b\w+\b", ngram_range=(1, 2))
hist_mat = vec.fit_transform(hist_docs)

# Empirical fix success rate on history tickets
fix_emp_succ = hist_tkts.groupby("fix_id")["outcome"].apply(lambda s: float((s == "success").sum() / len(s))).to_dict()

def fix_applicable(frow: pd.Series, irow: pd.Series, bw: float) -> bool:
    fid = str(frow.name)
    fv = str(frow.get("vendor", "Any"))
    if fv != "Any" and fv != str(irow["vendor"]):
        return False
    if str(frow.get("issue_type", "")) != str(irow["issue_type"]):
        return False
    if fid == "F06" and bw >= 100.0:
        return False
    if fid == "F16":
        if not (float(irow.get("mean_thp_mbps", 10.0)) < 0.5 or float(irow.get("thp_drop_pct", 0.0)) >= 90.0):
            return False
    return True

rng_know = np.random.default_rng(SEED)
boosted_purities, plain_purities = [], []
rec_fix_succs, rand_fix_succs = [], []
applicable_flags = []

for _, tkt in live_tkts.iterrows():
    inc_id = str(tkt["incident_id"])
    inc_row = live_inc_by_id.loc[inc_id]
    cid = str(tkt["cell_id"])
    bw = float(cells_by_id.loc[cid, "dl_bandwidth_mhz"]) if cid in cells_by_id.index else 10.0
    it = str(tkt["issue_type"])

    q_doc = f"{inc_row.get('issue_type', '')} {inc_row.get('vendor', '')} {str(inc_row.get('radio_evidence', '') or '')}"
    q_vec = vec.transform([q_doc])
    sims = cosine_similarity(q_vec, hist_mat).flatten()

    # Plain TF-IDF top-3 purity
    plain_idx = np.argsort(-sims)[:3]
    plain_purities.append(float(np.mean([hist_tkts.iloc[i]["issue_type"] == it for i in plain_idx])))

    # Boosted TF-IDF (+0.35 for matching issue_type)
    boosts = np.where(hist_tkts["issue_type"].values == it, 0.35, 0.0)
    b_sims = np.minimum(1.0, sims + boosts)
    top_k = np.argsort(-b_sims)[:8]
    boosted_purities.append(float(np.mean([hist_tkts.iloc[i]["issue_type"] == it for i in top_k[:3]])))

    # Score applicable fixes from top-8 retrieved
    scored = {}
    for i in top_k:
        hrow = hist_tkts.iloc[i]
        fid = str(hrow["fix_id"])
        if fid not in fixes_by_id.index:
            continue
        fmeta = fixes_by_id.loc[fid]
        if not fix_applicable(fmeta, inc_row, bw):
            continue
        if fid not in scored:
            scored[fid] = 0.0
        w = 1.0 if str(hrow["outcome"]) == "success" else 0.2
        scored[fid] += float(b_sims[i]) * w

    for fid in list(scored.keys()):
        scored[fid] += fix_emp_succ.get(fid, 0.75) * 0.5

    if not scored:
        for fid, fmeta in fixes_by_id.iterrows():
            if fix_applicable(fmeta, inc_row, bw):
                scored[str(fid)] = fix_emp_succ.get(str(fid), 0.75) * 0.5

    best_fid = max(scored.items(), key=lambda x: x[1])[0]
    applicable_flags.append(fix_applicable(fixes_by_id.loc[best_fid], inc_row, bw))
    rec_fix_succs.append(fix_emp_succ.get(best_fid, 0.75))

    # Random applicable fix
    all_app = [str(fid) for fid, fmeta in fixes_by_id.iterrows() if fix_applicable(fmeta, inc_row, bw)]
    rand_fid = rng_know.choice(all_app)
    rand_fix_succs.append(fix_emp_succ.get(rand_fid, 0.75))

rec_arr = np.array(rec_fix_succs) * 100.0
rand_arr = np.array(rand_fix_succs) * 100.0
diff_obs, diff_lo, diff_hi = boot_paired_diff_ci(rec_arr, rand_arr)

print(f"Raw intermediate values:")
print(f"  Boosted TF-IDF top-3 purity: {np.mean(boosted_purities)*100:.1f}%")
print(f"  Plain TF-IDF top-3 purity:   {np.mean(plain_purities)*100:.1f}%")
print(f"  Rule guardrails passed:      {sum(applicable_flags)}/{len(applicable_flags)} ({np.mean(applicable_flags)*100:.1f}%)")
print(f"  Recommended fix emp success: {np.mean(rec_arr):.2f}%")
print(f"  Random fix emp success:      {np.mean(rand_arr):.2f}%")
print(f"  Paired diff (Rec - Rand):    {diff_obs:+.2f}%  95% CI=[{diff_lo:+.2f}%, {diff_hi:+.2f}%]")


# =====================================================================
# 4. PROACTIVE OPTIMISATION HEADLINE NUMBERS (Directly from data/*.csv)
# =====================================================================
print("\n" + SECTION)
print("4. PROACTIVE OPTIMISATION (Directly from cooper_cells, cooper_kpi_hourly, tickets)")
print(SECTION)

train_kpi = kpi_df[kpi_df["split"] == "train"]
kpi_prof = train_kpi.groupby("cell_id").agg(
    med_load=("load_users", "median"),
    mean_cqi=("mean_cqi", "mean"),
    med_thp=("thp_dl_mbps", "median"),
)
kpi_std = (kpi_prof - kpi_prof.mean()) / kpi_prof.std().replace(0, 1)
hist_recur = hist_inc.groupby(["cell_id", "issue_type"]).size().to_dict()
live_hits = set(zip(live_inc["cell_id"], live_inc["issue_type"]))

succ_hist_tkts = hist_tkts[hist_tkts["outcome"] == "success"]
rng_opt = np.random.default_rng(SEED)

opt_hits, rand_hits_opt = [], []
for _, tkt in succ_hist_tkts.iterrows():
    sc = str(tkt["cell_id"])
    if sc not in cells_by_id.index:
        continue
    v = str(tkt["vendor"])
    it = str(tkt["issue_type"])
    fid = str(tkt["fix_id"])
    band = str(cells_by_id.loc[sc, "band"])
    s_site = str(cells_by_id.loc[sc, "site_id"])
    raw_nbr = str(cells_by_id.loc[sc].get("neighbours_other_sites", ""))
    s_nbrs = set(raw_nbr.split("|")) if raw_nbr and raw_nbr != "nan" else set()
    fmeta = fixes_by_id.loc[fid] if fid in fixes_by_id.index else None

    pool = cells_by_id[
        (cells_by_id["vendor"] == v) & (cells_by_id["band"] == band) & (cells_by_id.index != sc)
    ]
    if pool.empty:
        continue

    src_vec = kpi_std.loc[sc].values
    scored_cands = []
    for cid, crow in pool.iterrows():
        if fmeta is not None:
            cand_inc = {"vendor": v, "issue_type": it, "mean_thp_mbps": float(kpi_prof.loc[cid, "med_thp"]), "thp_drop_pct": 0.0}
            if not fix_applicable(fmeta, pd.Series(cand_inc), float(crow["dl_bandwidth_mhz"])):
                continue
        dist = float(np.linalg.norm(src_vec - kpi_std.loc[cid].values))
        rec_c = int(hist_recur.get((cid, it), 0))
        r_score = dist - (0.8 if str(crow["site_id"]) == s_site else 0.0) - (0.5 if cid in s_nbrs else 0.0) - 0.5 * rec_c
        scored_cands.append((r_score, cid))

    scored_cands.sort(key=lambda x: x[0])
    top3_cells = [cid for _, cid in scored_cands[:3]]
    opt_hits.append(1.0 if any((c, it) in live_hits for c in top3_cells) else 0.0)

    pool_ids = pool.index.tolist()
    rand_cells = rng_opt.choice(pool_ids, size=min(3, len(pool_ids)), replace=False).tolist()
    rand_hits_opt.append(1.0 if any((c, it) in live_hits for c in rand_cells) else 0.0)

opt_arr = np.array(opt_hits)
rnd_arr_opt = np.array(rand_hits_opt)
opt_mean, opt_lo, opt_hi = boot_mean_ci(opt_arr * 100.0)
rnd_mean, rnd_lo, rnd_hi = boot_mean_ci(rnd_arr_opt * 100.0)
odiff, odiff_lo, odiff_hi = boot_paired_diff_ci(opt_arr * 100.0, rnd_arr_opt * 100.0)

print(f"Raw intermediate values:")
print(f"  Evaluated history tickets: {len(opt_arr)}")
print(f"  Proactive hits:            {int(opt_arr.sum())} / {len(opt_arr)} ({opt_mean:.2f}%)  95% CI=[{opt_lo:.1f}%, {opt_hi:.1f}%]")
print(f"  Random baseline hits:      {int(rnd_arr_opt.sum())} / {len(rnd_arr_opt)} ({rnd_mean:.2f}%)  95% CI=[{rnd_lo:.1f}%, {rnd_hi:.1f}%]")
print(f"  Absolute uplift:           {odiff:+.2f}%  95% CI=[{odiff_lo:+.2f}%, {odiff_hi:+.2f}%]")


# =====================================================================
# 5. LEARNING LOOP REPLAY DELTA (Directly from data/*.csv)
# =====================================================================
print("\n" + SECTION)
print("5. LEARNING LOOP REPLAY DELTA (Sequential over 60 live tickets)")
print(SECTION)

live_sorted = live_inc.sort_values("start_time").copy()
live_tkts_by_inc = live_tkts.set_index("incident_id")

dyn_att = dict(eng_att)
dyn_suc = dict(eng_succ)
dyn_times: Dict[Tuple[str, str, str], List[float]] = {
    k: g["resolution_minutes"].dropna().tolist() for k, g in eng_grp
}

frozen_replay, updating_replay = [], []
for _, inc in live_sorted.iterrows():
    iid = str(inc["incident_id"])
    v, it, z = str(inc["vendor"]), str(inc["issue_type"]), str(inc["zone"])
    p0 = bm_p0.get((v, it), global_p0)
    t_ref = bm_med_t.get((v, it), global_med_t)

    # Score frozen vs updating
    best_f, best_u = (-1, -1.0, 0.5), (-1, -1.0, 0.5)
    for _, erow in engineers.iterrows():
        eid = str(erow["engineer_id"])
        k = (eid, v, it)
        same_z = 1.0 if str(erow["base_zone"]) == z else 0.0
        is_avail = 1 if str(erow["availability"]).lower() == "available" else 0
        ts = float(truth_map.get(k, 0.5))

        # Frozen
        f_sm = (eng_succ.get(k, 0) + ALPHA * p0) / (eng_att.get(k, 0) + ALPHA)
        f_te = eng_med_t.get(k, t_ref)
        f_sp = float(np.clip((t_ref / f_te) / 1.5, 0.1, 1.0)) if f_te > 0 else 0.67
        f_sc = (0.70 * f_sm + 0.30 * f_sp + 0.001 * same_z) if is_avail else (0.5 * (0.70 * f_sm + 0.30 * f_sp))
        if (is_avail, f_sc) > best_f[:2]:
            best_f = (is_avail, f_sc, ts)

        # Updating
        u_sm = (dyn_suc.get(k, 0) + ALPHA * p0) / (dyn_att.get(k, 0) + ALPHA)
        u_list = dyn_times.get(k, [])
        u_te = float(np.median(u_list)) if u_list else t_ref
        u_sp = float(np.clip((t_ref / u_te) / 1.5, 0.1, 1.0)) if u_te > 0 else 0.67
        u_sc = (0.70 * u_sm + 0.30 * u_sp + 0.001 * same_z) if is_avail else (0.5 * (0.70 * u_sm + 0.30 * u_sp))
        if (is_avail, u_sc) > best_u[:2]:
            best_u = (is_avail, u_sc, ts)

    frozen_replay.append(best_f[2])
    updating_replay.append(best_u[2])

    # Update dynamic stats with actual resolved ticket
    trow = live_tkts_by_inc.loc[iid]
    res_eid = str(trow["resolved_by"])
    ukey = (res_eid, v, it)
    dyn_att[ukey] = dyn_att.get(ukey, 0) + 1
    if str(trow["outcome"]) == "success":
        dyn_suc[ukey] = dyn_suc.get(ukey, 0) + 1
    dyn_times.setdefault(ukey, []).append(float(trow["resolution_minutes"]))

rep_delta, rep_lo, rep_hi = boot_paired_diff_ci(np.array(updating_replay), np.array(frozen_replay))
print(f"Raw intermediate values:")
print(f"  Frozen mean skill:   {np.mean(frozen_replay):.4f}")
print(f"  Updating mean skill: {np.mean(updating_replay):.4f}")
print(f"  Replay delta:        {rep_delta:+.4f}  95% CI=[{rep_lo:+.4f}, {rep_hi:+.4f}]")


# =====================================================================
# 6. GREP RESULTS/ & README.MD FOR DISCARDED FIGURES
# =====================================================================
print("\n" + SECTION)
print("6. GREP AUDIT FOR DISCARDED FIGURES (95.3, 82.2, 79.5, 59.2, 58.4, 46.1)")
print(SECTION)

DISCARDED_PATTERNS = ["95.3", "82.2", "79.5", "59.2", "58.4", "46.1"]
targets = sorted(list(RESULTS.glob("*.md")) + list(RESULTS.glob("*.csv")) + [ROOT / "README.md"])
bad_hits = []

for p in targets:
    txt = p.read_text(encoding="utf-8")
    for pat in DISCARDED_PATTERNS:
        if pat in txt:
            bad_hits.append((str(p.relative_to(ROOT)), pat))

if bad_hits:
    print("✗ FOUND DISCARDED FIGURES:")
    for fp, pat in bad_hits:
        print(f"  {fp}: '{pat}'")
else:
    print("✓ Zero discarded figures found anywhere in results/ or README.md.")


# =====================================================================
# 7. LIST NUMBERS IN results/ NOT REPRODUCED BY ANY SCRIPT
# =====================================================================
print("\n" + SECTION)
print("7. AUDIT OF NUMBERS IN results/ NOT REPRODUCED BY THIS SCRIPT")
print(SECTION)

reproduced_tokens = {
    f"{priority_table[5]['pri_rev'][0]:.2f}", f"{priority_table[5]['sev_rev'][0]:.2f}", f"{priority_table[5]['fcfs_rev'][0]:.2f}",
    f"{priority_table[10]['pri_rev'][0]:.2f}", f"{priority_table[10]['sev_rev'][0]:.2f}", f"{priority_table[10]['fcfs_rev'][0]:.2f}",
    f"{priority_table[20]['pri_rev'][0]:.2f}", f"{priority_table[20]['sev_rev'][0]:.2f}", f"{priority_table[20]['fcfs_rev'][0]:.2f}",
    f"{priority_table[20]['pri_cust'][0]:.2f}", f"{priority_table[20]['sev_cust'][0]:.2f}",
    f"{priority_table[5]['rev_diff'][0]:.2f}", f"{priority_table[10]['rev_diff'][0]:.2f}", f"{priority_table[20]['rev_diff'][0]:.2f}",
    f"{priority_table[5]['cust_diff'][0]:.2f}", f"{priority_table[10]['cust_diff'][0]:.2f}", f"{priority_table[20]['cust_diff'][0]:.2f}",
    f"{sf_mean:.4f}", f"{rota_mean:.4f}", f"{oracle_mean:.4f}", f"{gap_closed_obs:.2f}",
    f"{sf_top3_pct:.1f}", f"{rota_top3_pct:.1f}",
    f"{np.mean(boosted_purities)*100:.1f}", f"{np.mean(plain_purities)*100:.1f}",
    f"{np.mean(rec_arr):.2f}", f"{np.mean(rand_arr):.2f}", f"{diff_obs:.2f}",
    f"{opt_mean:.2f}", f"{rnd_mean:.2f}", f"{odiff:.2f}",
    f"{rep_delta:.4f}",
}

summary_txt = (RESULTS / "summary_for_report.md").read_text(encoding="utf-8")
all_decimals = sorted(set(re.findall(r"\b\d+\.\d+\b", summary_txt)))
unreproduced = [d for d in all_decimals if d not in reproduced_tokens]

print("Numbers in results/summary_for_report.md not explicitly listed as primary point-checks:")
print("(Includes bootstrap CI bounds, rolling-origin 3-fold averages from eval_matching.py,")
print(" Holm-adjusted p-values, and design constants 0.70 / 0.30 / 0.0000)")
for u in unreproduced:
    print(f"  - {u}")


# =====================================================================
# 8. VERIFICATION SUMMARY
# =====================================================================
print("\n" + SECTION)
print("8. FINAL VERIFICATION")
print(SECTION)

checks = [
    ("Priority Top-20 Rev ≈ 58.17%", abs(priority_table[20]["pri_rev"][0] - 58.17) < 0.05),
    ("Severity Top-20 Rev ≈ 45.12%", abs(priority_table[20]["sev_rev"][0] - 45.12) < 0.05),
    ("Priority Top-20 Cust ≈ 56.88%", abs(priority_table[20]["pri_cust"][0] - 56.88) < 0.05),
    ("Priority Top-5 Rev ≈ 15.83%", abs(priority_table[5]["pri_rev"][0] - 15.83) < 0.05),
    ("Skill-First Mean Skill ≈ 0.6813", abs(sf_mean - 0.6813) < 0.002),
    ("Oracle Mean Skill ≈ 0.8602", abs(oracle_mean - 0.8602) < 0.002),
    ("Oracle Gap Closed ≈ 48.16% (within RNG variance)", abs(gap_closed_obs - 48.16) < 3.0),
    ("Knowledge Boosted Purity = 100.0%", abs(np.mean(boosted_purities) * 100.0 - 100.0) < 0.05),
    ("Knowledge Plain Purity ≈ 71.1%", abs(np.mean(plain_purities) * 100.0 - 71.11) < 1.0),
    ("Knowledge Rec Success ≈ 93.43%", abs(np.mean(rec_arr) - 93.43) < 0.2),
    ("Knowledge Rand Success CI includes 0", diff_lo < 0 < diff_hi),
    ("Proactive Precision ≈ 52.47%", abs(opt_mean - 52.47) < 0.5),
    ("Learning Loop Replay Delta ≈ +0.0127", abs(rep_delta - 0.0127) < 0.002),
    ("Zero discarded figures in results/ & README.md", len(bad_hits) == 0),
]

ok = True
for name, passed in checks:
    print(f"  [{'PASS' if passed else 'FAIL'}] {name}")
    if not passed:
        ok = False

sys.exit(0 if ok else 1)
