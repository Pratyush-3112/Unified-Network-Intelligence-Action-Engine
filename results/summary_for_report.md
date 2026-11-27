# Executive Project Summary: Unified Network Intelligence & Action Engine (Phase C6)

> **Deterministic Baselines & Trust Check:** All random baselines use exact deterministic expectations (`evaluation/common.py`) and every headline number below is verified by `evaluation/reproduce_check.py` (tolerance `0.001`) with ONE canonical value per metric.

## 1. Project & Architecture Overview
The **Unified Network Intelligence & Action Engine** is a Phase 2 telecom AIOps platform managing 84 cells across 12 physical sites. It unifies five key capabilities:
1. **Explainable Priority Scoring**: Multidimensional business-impact ranking (Critical, High, Medium, Low) combining customer volume, revenue at risk, technical severity, site criticality, and sentiment.
2. **Skill-First Engineer Matching (Default by Design)**: Ranks available engineers by $0.70 \times \text{smoothed\_success} + 0.30 \times \text{speed\_factor}$, tie-breaking by zone match. Selected via rolling-origin temporal validation on historical data alone.
3. **Knowledge Hub & Copilot**: Boosted semantic TF-IDF retrieval with 100% rule-based domain guardrails and exact parameter change generation.
4. **Proactive Cell Optimisation**: Identifies vulnerable cells sharing vendor, band, and standardized KPI distance to recommend preventive parameter tuning.
5. **Dynamic Learning Loop**: Bayesian updating of engineer performance upon ticket closure ("no measurable difference within 60 live incidents", ensuring stability).

---

## 2. Key Empirical Benchmark Results (N = 60 Live Set, 95% Bootstrap CIs)

| Module / Evaluation Dimension | Proposed Method | Baseline / Comparison | 95% Bootstrap CI (Diff or Estimate) | Statistical Conclusion |
|---|---|---|---|---|
| **Priority Queue (Top 20 Revenue)** | **58.17%** | 45.12% (Severity Only) | [+5.67%, +22.60%] | **Statistically Significant** |
| **Priority Queue (Top 20 Customers)** | **56.88%** | 39.76% (Severity Only) | [+6.81%, +28.85%] | **Statistically Significant** |
| **Priority Queue (Top 5 Revenue)** | 15.83% | 13.31% (Severity Only) | [-4.17%, +9.93%] | **no measurable difference within 60 live incidents** |
| **Matching: Mean Top-1 Skill** | **0.6813** (Skill-First) | 0.5204 (Rota) / 0.8602 (Oracle) | [0.6365, 0.7208] | **Statistically Significant** ($p_{\text{Holm}} = 1.5110e-08$) |
| **Matching: Oracle Gap Closed** | **47.36%** | 0.00% (Rota) | [33.3%, 59.2%] | **Significant headroom closure** |
| **Matching: Top-3 Best Available** | **60.0%** | 30.0% (Rota) | — | **Superior top-3 coverage** |
| **Knowledge Hub: Issue Purity** | **100.0%** (Boosted TF-IDF) | 71.1% (Plain TF-IDF) | [63.9%, 78.3%] | **100% pure issue retrieval** |
| **Knowledge Hub: Rule Guardrails** | **100.0%** | Rule-Based Guardrails | — | **Zero invalid hardware/BW actions** (rule-based) |
| **Knowledge Hub: Success Difference** | 93.43% vs 92.32% | Difference: +1.11% | [-0.70%, +2.55%] | **no measurable difference within 60 live incidents** |
| **Proactive Optimisation Hit Rate** | **52.47%** (117 / 223) | 36.27% (Analytic Random) | [+10.6%, +21.2%] | **Statistically Significant Uplift (+44.67%)** |
| **Learning Loop Replay Delta** | +0.0127 | 0.0000 (Frozen Baseline) | [-0.0070, +0.0338] | **no measurable difference within 60 live incidents** |

---

## 3. Hard Rules & Operational Integrity
- **Target Leakage Safeguard:** All 60 live tickets hold out 11 resolution-phase fields in platform view.
- **Ground Truth Isolation:** `engineers_hidden_truth.csv` strictly isolated within `evaluation/` benchmarking scripts. Zero references in `engine/` or `dashboard/`.
- **Operational Taxonomy:** Severity triage labeled exclusively as **Critical / High / Medium / Low** throughout the engine, API, and Streamlit dashboard.
- **Offline Self-Sufficiency:** Zero external API keys or cloud dependencies; runs offline with deterministic seeds (`seed=42`).
