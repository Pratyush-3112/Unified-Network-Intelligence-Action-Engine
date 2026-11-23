# Unified Network Intelligence & Action Engine (Phase 2 Prototype)

An AIOps platform for a telecom Network Operations Centre (NOC) built on realistic telecom network data (84 cells, 12 sites, hourly KPIs, 301 incidents/tickets).

## Architecture & Modules
1. **Priority Score (`engine/priority.py`)**: Business-impact-based incident ranking using an explainable formula.
2. **Engineer Matching (`engine/matching.py`)**: Precision triage recommending top 3 engineers with explainable justification.
3. **Knowledge Hub (`engine/knowledge.py`)**: Similarity retrieval over past resolutions, recommending targeted fixes and exact parameter changes with confidence scoring.
4. **Proactive Cell Optimisation (`engine/optimise.py`)**: Identifies cells vulnerable to recurrent issues and suggests proactive parameter tuning with simulated approval audit trails.
5. **Learning Loop**: Closing live tickets updates engineer track records and expands the knowledge base dynamically.
6. **API (`engine/api.py`)**: REST endpoints serving NOC workflows, live triage, recommendations, and analytics.
7. **Interactive NOC Dashboard (`dashboard/app.py`)**: Streamlit + Plotly visual interface for NOC operators, engineers, and executive stakeholders.
8. **Evaluation Framework (`evaluation/run_all.py`)**: Rigorous offline evaluation on held-out live incidents with baselines and honesty reporting.

## Setup & Running

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run unit and integration tests
pytest

# 3. Run evaluation benchmarks
python evaluation/run_all.py

# 4. Start the FastAPI service
uvicorn engine.api:app --reload --port 8000

# 5. Launch the NOC Streamlit Dashboard
streamlit run dashboard/app.py
```

## Hard Rules & Boundary Protections
- **Hidden Truth Segregation**: Evaluator hidden ground-truth (`engineers_hidden_truth.csv`) is isolated strictly in `evaluation/`. No engine, API, or dashboard code references or imports it.
- **Target Leakage Prevention**: Live tickets (`status == 'live'`) hold out 11 resolution-phase columns (`resolved_by`, `outcome`, `fix_id`, `engineer_notes`, etc.) in the platform data loader view.
- **History-Only Baselines**: Cold-start knowledge index and engineer stats are compiled strictly from historical tickets (`status == 'history'`).
- **Data & Limitations**: All operational data is synthetic/simulated telecom benchmark data; metrics demonstrate prototype feasibility.
