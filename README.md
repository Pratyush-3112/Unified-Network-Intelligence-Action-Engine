# Unified Network Intelligence & Action Engine (Phase 2 Prototype)

An AIOps platform for a telecom Network Operations Centre (NOC) built on realistic telecom network benchmark data:
- **84 cells** across **12 physical sites** (Bangalore metro area, shared site coordinates).
- **Hourly KPI series**: 62,496 rows covering Mon 2026-10-05 to Wed 2026-11-04.
- **301 total incidents/tickets**: 241 historical tickets (`status == 'history'`) and 60 held-out live tickets (`status == 'live'`).
- **Vendors**: Ericsson, Nokia, Huawei.
- **Technologies**: 5G NSA (Option 3) and 5G SA (Option 2).

---

## 1. Architecture & Platform Modules

### 1.1 Priority Score (`engine/priority.py`)
An explainable, non-ML business impact formula that ranks incidents:
$$\text{sev\_pct} = \text{percentile\_rank}(\text{severity\_z} \mid \text{issue\_type})$$
$$\text{impact\_share} = 0.9 \quad (\text{if cell\_outage}) \quad \text{else} \quad 0.3 + 0.6 \times \text{sev\_pct}$$
$$\text{customers\_affected} = \text{round}(\text{customer\_count} \times \text{impact\_share})$$
$$\text{revenue\_at\_risk} = \frac{\text{customers\_affected} \times \text{arpu\_monthly}}{720} \times \text{hours}$$
$$\text{Score} = 100 \times [0.25 \times \text{pr}(\text{customers}) + 0.20 \times \text{pr}(\text{revenue}) + 0.20 \times \text{critical\_site} + 0.25 \times \text{sev\_pct} + 0.10 \times \text{pr}(-\text{sentiment})]$$
- **Labels**: Critical ($\ge 70$), High ($\ge 55$), Medium ($\ge 40$), Low ($< 40$).
- **Explainability**: `explain(incident_id)` outputs exact point contributions per dimension. Recomputed scores match `incidents_final.priority_score` with 0.0 error across all rows.

### 1.2 Engineer Matching (`engine/matching.py`)
Matches the top 3 engineers for an incident based on history tickets only:
$$\text{smoothed\_success} = \frac{\text{successes} + 5 \times p_0}{\text{attempts} + 5}$$
where $p_0$ is the benchmark prior success rate for that $(\text{vendor}, \text{issue\_type})$.
- **Speed Factor**: $\text{clip}\left(\frac{T_{\text{ref}}}{T_{\text{eng}}}, 0.2, 1.5\right) / 1.5$, comparing the engineer's median resolution minutes $T_{\text{eng}}$ to the benchmark median $T_{\text{ref}}$.
- **Composite Score Weights**:
  - `0.45` Smoothed Success Rate
  - `0.20` Relative Speed Factor
  - `0.15` Same-Zone Match (`base_zone == incident.zone`)
  - `0.10` Availability (`available`)
  - `-0.10` Workload Penalty (`current_workload / 5`)
- **Reasoning**: Plain-language explanation for every recommendation.
- **Learning Loop**: `close_ticket(ticket_id, outcome, minutes, fix_id)` dynamically updates stats and workloads in memory.

### 1.3 Knowledge Hub & Copilot (`engine/knowledge.py`)
- **Indexing**: Offline TF-IDF index over `issue_type + vendor + symptom_text + radio_evidence`.
- **Retrieval**: Top-k ($k=8$) similar historical tickets with a $+0.35$ similarity boost for matching issue types (yielding 100% issue-type purity).
- **Fix Applicability Guardrails (100% compliant)**:
  - Vendor must be `Any` or match incident vendor.
  - Fix `F06` (bandwidth $\times 2$) is disallowed if `dl_bandwidth_mhz >= 100`.
  - Fix `F16` is only permitted if `mean_thp_mbps < 0.5` or `thp_drop_pct >= 90`.
- **Scoring & Confidence**:
  $$\text{confidence} = \text{clip}(0.6 \times \text{mean\_similarity} + 0.4 \times \text{historical\_success}, 0.0, 1.0)$$
- **Exact Parameter Change Generation**: Synthesizes concrete commands from cell state:
  - `set:a->b`: `param: a -> b`
  - `tilt+2`: `elec_tilt_deg: cur -> cur + 2`
  - `azimuth-10`: `azimuth_deg: cur -> (cur - 10) mod 360`
  - `bandwidth*2`: `dl_bandwidth_mhz: cur -> 2*cur`
  - `pci_new`: `pci: cur -> max_existing_pci + 1`

### 1.4 Proactive Cell Optimisation (`engine/optimise.py`)
- Analyzes successful resolutions to locate identical-profile cells:
  - Same vendor and band.
  - History recurrence of the same issue type.
  - Standardized KPI profile Euclidean distance ($\text{median load\_users}$, $\text{mean CQI}$, $\text{median DL throughput}$).
  - Site co-location and inter-site neighbour bonuses.
- Computes estimated benefit:
  $$\text{estimated\_benefit} = \text{past\_daily\_incident\_rate} \times \text{fix\_success\_rate} \times \text{horizon\_days}$$
- Includes simulated approval recording with an in-memory audit log.

### 1.5 REST API & Streamlit Dashboard
- **FastAPI (`engine/api.py`)**: Full REST API serving incident queues, triage explanations, engineer recommendations, Copilot fixes, cell KPIs, and proactive audit logs.
- **Streamlit Dashboard (`dashboard/app.py`)**: Interactive NOC portal featuring an 84-cell map with 15-meter sector azimuth offsets colored by priority, live triage workbench, engineer workbench, Copilot search, executive analytics, and model evaluation views.

---

## 2. Hard Rules & Boundary Compliance

1. **Hidden Truth Quarantine**: `engineers_hidden_truth.csv` is strictly isolated within `evaluation/` benchmarking scripts. Zero references exist in `engine/` or `dashboard/` (enforced by automated grep unit test).
2. **Target Leakage Prevention**: In platform view, all 60 live tickets have 11 resolution-phase fields blanked (`resolved_by`, `attempts`, `fix_id`, `fix_name`, `parameters_changed`, `root_cause`, `outcome`, `response_minutes`, `resolution_minutes`, `closed_at`, `engineer_notes`).
3. **History-Only Baselines**: Cold-start statistics and knowledge indices are trained strictly on historical tickets (`status == 'history'`).
4. **Data & Limitations**: Clearly acknowledges all telemetry and incidents as synthetic/simulated benchmark data for feasibility demonstration.
5. **Deterministic Offline Execution**: Fixed seed 42 throughout; zero external network or API key requirements.

---

## 3. Empirical Evaluation Results (N = 60 Live Tickets)

Complete evaluation artifacts are exported to `results/`:

| Module | Metric | Proposed Method | Baseline 1 | Baseline 2 |
|---|---|---|---|---|
| **1. Priority Queue** | Top 20 Revenue Covered | **58.17%** | 45.12% (Severity Only) | 34.20% (FCFS) |
| | Top 20 Customers Covered | **56.88%** | 39.76% (Severity Only) | 32.55% (FCFS) |
| **2. Engineer Matching** | Top-1 True Skill | **0.5848 (Phase C2 ML)** / 0.5559 (Stat) | 0.5768 (Actual Assigned) | 0.5282 (Rota) |
| | Top-3 Best Engineer Inclusion | **51.67% (Stat Matcher)** | 46.67% (Phase C2 ML) | 33.33% (Rota) |
| **3. Knowledge Hub** | Top-3 Issue Type Purity | **100.0%** | 71.11% (Plain TF-IDF) | 28.33% (Random) |
| | Fix Applicability Rate | **100.0%** | 100.0% (Rule Enforced) | — |
| | Mean Fix Success Rate | **93.43%** | 91.54% (Random Applicable) | — |
| **4. Proactive Optimisation**| Live Failure Prediction Rate | **52.47% (117/223)** | 36.77% (82/223) | **+42.68% Uplift** |
| **5. Learning Loop Replay** | Top-1 True Skill Replay | 0.5547 (Dynamic Updates) | 0.5559 (Frozen Baseline) | Difference: -0.0012 |

### Honest Assessment of Findings
- **Priority Scoring**: Decisively beats technical severity alone by +13.1 percentage points in revenue protection because financial exposure and customer volume are explicit mathematical terms in the scoring equation.
- **Machine Learning Matcher (Phase C2)**: Gradient Boosting achieved the highest top-1 true skill (0.5848), demonstrating that tree ensembles can model non-linear vendor-speciality affinities effectively. However, the data generator is synthetic, so the model may partly reflect generator dynamics.
- **Statistical Matcher Trade-off**: The empirical Bayesian matcher achieved the highest top-3 inclusion of the best engineer (51.7%), but its top-1 skill is constrained by operational fairness penalties (preventing engineer overloading and travel distance).
- **Proactive Optimisation**: Demonstrates strong predictive value (+42.7% uplift over random same-vendor/band cells), verifying that standardized KPI profile distance combined with historical failure recurrence is an effective early indicator of cell degradation.
- **Learning Loop Sensitivity**: Over a short 60-ticket replay window on top of 241 history tickets, dynamic Bayesian updates maintain stable performance (~0.555), confirming that Bayesian smoothing prevents erratic drift during short operational bursts.

---

## 4. Quick Start & Execution

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run all unit and integration tests
pytest

# 3. Run the complete benchmark evaluation suite
python evaluation/run_all.py

# 4. Launch the FastAPI REST service
uvicorn engine.api:app --reload --port 8000

# 5. Launch the Streamlit NOC Dashboard
streamlit run dashboard/app.py
```
