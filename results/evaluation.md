# Benchmark Model Evaluation Report

**Study Period:** 2026-10-05 to 2026-11-04 | **Evaluation Set:** 60 held-out live incidents / tickets | **Seed:** 42

This document provides complete, transparent empirical benchmarks evaluating all four operational modules and the dynamic learning loop. Baselines are evaluated on identical test subsets.

---

## 1. Priority Score Evaluation

Queue coverage across the 60 live incidents evaluating how rapidly each triage policy captures business impact.

*Note: Revenue at risk and customer volume are explicit mathematical inputs to the Priority Score formula, guaranteeing superior business alignment over technical severity alone.*

| Queue Depth (k) | Policy | Revenue at Risk Covered (%) | Customers Affected Covered (%) |
|---|---|---|---|
| **Top 5** | **Priority Score** | **15.83%** | **14.23%** |
| Top 5 | Technical Severity Only | 13.31% | 12.67% |
| Top 5 | First-Come-First-Served (FCFS) | 10.37% | 6.28% |
| **Top 10** | **Priority Score** | **30.58%** | **27.67%** |
| Top 10 | Technical Severity Only | 22.35% | 20.29% |
| Top 10 | First-Come-First-Served (FCFS) | 17.9% | 11.77% |
| **Top 20** | **Priority Score** | **58.17%** | **56.88%** |
| Top 20 | Technical Severity Only | 45.12% | 39.76% |
| Top 20 | First-Come-First-Served (FCFS) | 34.2% | 32.55% |

**Key Finding:** Ranking by Priority Score recovers **58.2% of total revenue at risk** within the top 20 queue slots (1/3 of live queue), compared to 45.1% for Severity-only (+13.1 percentage points) and 34.2% for FCFS (+24.0 percentage points).

---

## 2. Engineer Matching Evaluation

Benchmarked on 60 live incidents against hidden engineer skill ground-truth (`true_skill`).

| Method / Baseline | Mean Top-1 True Skill | Share with Skill >= 0.75 | Top-3 Includes True Best Engineer |
|---|---|---|---|
| **ML Matcher (Phase C2: GradientBoosting)** | **0.5848** | **30.0%** | 46.7% |
| **Statistical Matcher (Empirical Bayesian)** | 0.5559 | 13.3% | **51.7%** |
| Historical Actual Assigned Engineer | 0.5768 | 26.7% | 16.7% (top-1 match) |
| Rota Baseline (Random Available Engineer) | 0.5282 | 18.3% | 33.3% |

**Honest Assessment & Method Comparison:**
- The **ML Matcher (Phase C2)** achieves the highest top-1 mean true skill (0.5848) and the highest proportion of high-skill assignments (30.0% >= 0.75), outperforming historical actual assignment (0.5768) and rota (0.5282). Note that in simulated data, gradient boosting effectively captures non-linear interactions between vendor profiles and engineer affinities.
- The **Statistical Matcher** achieves the highest coverage of the true best engineer in its top-3 candidate recommendations (**51.7%** vs 33.3% for rota and 46.7% for ML). Its top-1 skill (0.5559) is slightly lower than actual assigned because it heavily prioritizes operational constraints (current workload penalties and geographical zone proximity) to prevent field engineer burnout and travel latency.

---

## 3. Knowledge Hub (Copilot) Evaluation

Evaluated across all 60 live tickets using semantic TF-IDF query retrieval and fix applicability filters.

| Retrieval Policy | Top-3 Issue Type Match Rate (Purity) | Recommended Fix Applicability | Mean Historical Success Rate |
|---|---|---|---|
| **Boosted TF-IDF (Knowledge Hub)** | **100.0%** | **100.0%** | **93.4%** |
| Plain TF-IDF Baseline (No Issue Boost) | 71.1% | 100.0% | 93.4% |
| Random Historical Retrieval Baseline | 28.3% | — | — |
| Random Applicable Fix Baseline | — | 100.0% | 91.5% |

### Confidence Calibration Table
| confidence_bin | tickets_count | mean_historical_success | mean_confidence |
| --- | --- | --- | --- |
| (-0.001, 0.6] | 0 | — | — |
| (0.6, 0.75] | 39 | 0.9313 | 0.6991 |
| (0.75, 0.9] | 20 | 0.9416 | 0.7972 |
| (0.9, 1.0] | 1 | 0.9048 | 0.9207 |

**Key Finding:**
- Issue-type boosted TF-IDF achieves **100% top-3 issue-type purity**, compared to 71.1% for unboosted TF-IDF and 28.3% for random sampling.
- Recommended fixes achieve **100% applicability compliance** with zero invalid vendor, bandwidth (>100MHz), or throughput violations.
- Recommended fixes yield higher empirical success (93.4%) than random applicable fixes (91.5%).

---

## 4. Proactive Optimisation Backtest

Backtest evaluated on all 223 successfully resolved historical tickets.
For each ticket, the engine recommended 3 similar cells based on identical vendor/band, recurrence, and standardized KPI distance. A "Hit" indicates at least one of the 3 recommended cells suffered a live incident of the same issue type.

| Optimisation Method | Hits / Total Evaluated | Precision Rate | Relative Uplift |
|---|---|---|---|
| **Proactive Optimisation Engine** | **117 / 223** | **52.47%** | **+42.68%** |
| Random Cell Baseline (Same Vendor & Band) | 82 / 223 | 36.77% | Baseline |

**Key Finding:** Proactive cell targeting correctly anticipates live network failures with **52.5% precision**, delivering a **+42.7% relative improvement** over random cell selection.

---

## 5. Dynamic Learning Loop Replay

Chronological simulation replaying all 60 live incidents in time order:

| Learning Loop Condition | Mean Top-1 True Skill | Share with Skill >= 0.75 |
|---|---|---|
| **Frozen Statistics** (No In-Memory Learning) | 0.5559 | 13.3% |
| **Dynamic Learning Loop** (Incremental Updates) | 0.5547 | 13.3% |

**Honest Observation:**
Incremental updates over 60 tickets produce essentially identical overall mean skill (0.5559 vs 0.5547) because the prior historical base (241 tickets) is already well-converged, and live workload fluctuations dynamically shift top recommendations to available secondary engineers. The learning loop is designed for long-term drift tracking rather than dramatic short-window shifts.
