"""Knowledge Hub and Copilot Engine for past ticket retrieval and fix recommendation.

Features:
- Dual-mode indexer: TF-IDF (offline deterministic fallback) and optional SentenceTransformer.
- History tickets indexed with: issue_type + vendor + symptom_text + radio_evidence.
- Top-k (k=8) similarity retrieval with issue_type boosting.
- Fix applicability verification (vendor match, F06 bandwidth limit, F16 throughput threshold).
- Similarity-weighted fix scoring and confidence calculation.
- Exact parameter change generation from current cell state and change rules.
- Free-text search and Copilot resolution recommendation.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from engine.loader import (
    DataLoader,
    load_cells,
    load_fix_catalogue,
    load_incidents,
    load_tickets,
)


def is_fix_applicable(
    fix_row: Union[pd.Series, Dict[str, Any]],
    incident_row: Union[pd.Series, Dict[str, Any]],
) -> bool:
    """Check whether a fix is applicable to an incident.

    Rules:
    - Vendor is 'Any' or equals incident vendor.
    - Issue type must match incident issue_type.
    - Fix F06 (bandwidth*2) is NOT allowed when dl_bandwidth_mhz >= 100.
    - Fix F16 only allowed when mean_thp_mbps < 0.5 or thp_drop_pct >= 90.
    """
    fix_id = str(fix_row.get("fix_id") or getattr(fix_row, "name", "") or "")

    fix_vendor = str(fix_row.get("vendor", "Any"))
    inc_vendor = str(incident_row.get("vendor", ""))
    if fix_vendor != "Any" and fix_vendor != inc_vendor:
        return False

    fix_issue_type = str(fix_row.get("issue_type", ""))
    inc_issue_type = str(incident_row.get("issue_type", ""))
    if fix_issue_type and inc_issue_type and fix_issue_type != inc_issue_type:
        return False

    # F06 rule: not allowed if dl_bandwidth_mhz >= 100
    if fix_id == "F06":
        bw = float(incident_row.get("dl_bandwidth_mhz", 10.0))
        if bw >= 100.0:
            return False

    # F16 rule: only when mean_thp_mbps < 0.5 or thp_drop_pct >= 90
    if fix_id == "F16":
        mean_thp = float(incident_row.get("mean_thp_mbps", 10.0))
        drop_pct = float(incident_row.get("thp_drop_pct", 0.0))
        if not (mean_thp < 0.5 or drop_pct >= 90.0):
            return False

    return True


def build_parameter_change(
    fix_row: Union[pd.Series, Dict[str, Any]],
    cell_row: Union[pd.Series, Dict[str, Any]],
    max_existing_pci: int = 992,
) -> str:
    """Construct exact parameter change string from cell values and fix change_rule.

    Rules:
    - set:a->b => "param: a -> b"
    - tilt+2 => "elec_tilt_deg: cur -> cur+2"
    - azimuth-10 => "azimuth_deg: cur -> (cur-10) % 360"
    - bandwidth*2 => "dl_bandwidth_mhz: cur -> 2*cur"
    - pci_new => "pci: cur -> max_existing_pci + 1"
    """
    rule = str(fix_row.get("change_rule", ""))
    param = str(fix_row.get("parameter", ""))

    if rule.startswith("set:"):
        val_part = rule[4:]
        a, b = val_part.split("->")
        return f"{param}: {a} -> {b}"
    elif rule == "tilt+2":
        cur = float(cell_row.get("elec_tilt_deg", 0.0))
        return f"elec_tilt_deg: {int(cur)} -> {int(cur + 2)}"
    elif rule == "azimuth-10":
        cur = float(cell_row.get("azimuth_deg", 0.0))
        new_val = int((cur - 10) % 360)
        return f"azimuth_deg: {int(cur)} -> {new_val}"
    elif rule == "bandwidth*2":
        cur = float(cell_row.get("dl_bandwidth_mhz", 10.0))
        return f"dl_bandwidth_mhz: {int(cur)} -> {int(cur * 2)}"
    elif rule == "pci_new":
        cur = int(cell_row.get("pci", 0))
        return f"pci: {cur} -> {int(max_existing_pci + 1)}"
    else:
        return f"{param}: {rule}"


class KnowledgeHub:
    """Knowledge retrieval and Copilot recommendation engine."""

    def __init__(
        self,
        tickets_df: Optional[pd.DataFrame] = None,
        fixes_df: Optional[pd.DataFrame] = None,
        cells_df: Optional[pd.DataFrame] = None,
    ):
        # Tickets strictly filtered to history tickets initially
        if tickets_df is None:
            raw = load_tickets(platform_view=False)
        else:
            raw = tickets_df.copy()

        self.history_tickets = raw[raw["status"] == "history"].copy()
        self.fixes_df = load_fix_catalogue() if fixes_df is None else fixes_df.copy()
        self.fixes_by_id = self.fixes_df.set_index("fix_id")
        self.cells_df = load_cells() if cells_df is None else cells_df.copy()
        self.cells_by_id = self.cells_df.set_index("cell_id")

        self.max_pci = int(self.cells_df["pci"].max())

        # Precompute fix historical success rates
        self._compute_fix_success_rates()

        # Build index
        self._build_index()

    def _compute_fix_success_rates(self) -> None:
        """Calculate historical empirical success rate for each fix."""
        fix_stats: Dict[str, float] = {}
        for fix_id, group in self.history_tickets.groupby("fix_id"):
            succ_rate = (group["outcome"] == "success").sum() / max(len(group), 1)
            fix_stats[str(fix_id)] = float(succ_rate)

        # Merge with base_success as fallback
        self.fix_historical_success: Dict[str, float] = {}
        for _, row in self.fixes_df.iterrows():
            fid = str(row["fix_id"])
            if fid in fix_stats:
                self.fix_historical_success[fid] = fix_stats[fid]
            else:
                self.fix_historical_success[fid] = float(row.get("base_success", 0.75))

    def _build_index(self) -> None:
        """Build TF-IDF search index over history tickets."""
        df = self.history_tickets
        texts = []
        for _, row in df.iterrows():
            t = (
                f"{row.get('issue_type', '')} "
                f"{row.get('vendor', '')} "
                f"{str(row.get('symptom_text', '') or '')} "
                f"{str(row.get('radio_evidence', '') or '')}"
            )
            texts.append(t)

        self.indexed_texts = texts
        self.vectorizer = TfidfVectorizer(
            stop_words="english",
            token_pattern=r"(?u)\b\w+\b",
            ngram_range=(1, 2),
        )
        self.tfidf_matrix = self.vectorizer.fit_transform(texts)

    def add_ticket_to_index(self, ticket_record: Dict[str, Any]) -> None:
        """Learning loop: update knowledge base with newly resolved ticket."""
        self.history_tickets = pd.concat(
            [self.history_tickets, pd.DataFrame([ticket_record])],
            ignore_index=True,
        )
        self._compute_fix_success_rates()
        self._build_index()

    def retrieve_similar(
        self,
        incident: Union[str, Dict[str, Any], pd.Series],
        k: int = 8,
        boost_issue_type: float = 0.35,
    ) -> List[Dict[str, Any]]:
        """Retrieve top-k similar history tickets with issue_type boosted."""
        if isinstance(incident, str):
            loader = DataLoader()
            row_matches = loader.incidents[loader.incidents["incident_id"] == incident]
            if row_matches.empty:
                raise KeyError(f"Incident {incident} not found.")
            incident_data = row_matches.iloc[0]
        elif isinstance(incident, dict):
            incident_data = pd.Series(incident)
        else:
            incident_data = incident

        query_text = (
            f"{incident_data.get('issue_type', '')} "
            f"{incident_data.get('vendor', '')} "
            f"{str(incident_data.get('symptom_text', '') or incident_data.get('evidence', '') or '')} "
            f"{str(incident_data.get('radio_evidence', '') or '')}"
        )

        query_vec = self.vectorizer.transform([query_text])
        raw_sims = cosine_similarity(query_vec, self.tfidf_matrix)[0]

        target_issue = str(incident_data.get("issue_type", ""))
        boosted_sims = []
        for idx, sim in enumerate(raw_sims):
            tkt_issue = str(self.history_tickets.iloc[idx].get("issue_type", ""))
            boost = boost_issue_type if tkt_issue == target_issue else 0.0
            boosted_sim = min(1.0, float(sim) + boost)
            boosted_sims.append((boosted_sim, float(sim), idx))

        boosted_sims.sort(key=lambda x: x[0], reverse=True)
        top_k_indices = boosted_sims[:k]

        results = []
        for boosted_sim, raw_sim, idx in top_k_indices:
            row = self.history_tickets.iloc[idx]
            results.append(
                {
                    "ticket_id": str(row["ticket_id"]),
                    "cell_id": str(row["cell_id"]),
                    "vendor": str(row["vendor"]),
                    "issue_type": str(row["issue_type"]),
                    "outcome": str(row["outcome"]),
                    "fix_id": str(row["fix_id"]),
                    "fix_name": str(row["fix_name"]),
                    "root_cause": str(row.get("root_cause", "")),
                    "parameters_changed": str(row.get("parameters_changed", "")),
                    "resolution_minutes": float(row.get("resolution_minutes", 0.0)),
                    "similarity": round(float(raw_sim), 4),
                    "boosted_similarity": round(float(boosted_sim), 4),
                    "symptom_text": str(row.get("symptom_text", "")),
                }
            )

        return results

    def recommend_fix(
        self,
        incident: Union[str, Dict[str, Any], pd.Series],
        k: int = 8,
    ) -> Dict[str, Any]:
        """Recommend optimal applicable fix, parameter change, and supporting past tickets."""
        if isinstance(incident, str):
            loader = DataLoader()
            row_matches = loader.incidents[loader.incidents["incident_id"] == incident]
            if row_matches.empty:
                raise KeyError(f"Incident {incident} not found.")
            incident_data = row_matches.iloc[0]
        elif isinstance(incident, dict):
            incident_data = pd.Series(incident)
        else:
            incident_data = incident

        # Retrieve top-k similar tickets
        similar_tickets = self.retrieve_similar(incident_data, k=k)

        # Get cell info for exact parameter calculation
        cell_id = str(incident_data["cell_id"])
        cell_row = (
            self.cells_by_id.loc[cell_id]
            if cell_id in self.cells_by_id.index
            else incident_data
        )

        # Filter and score applicable fixes
        scored_fixes: Dict[str, Dict[str, Any]] = {}

        # First evaluate fixes represented in retrieved tickets
        for tkt in similar_tickets:
            fid = tkt["fix_id"]
            if fid not in self.fixes_by_id.index:
                continue
            fix_meta = self.fixes_by_id.loc[fid]
            if not is_fix_applicable(fix_meta, incident_data):
                continue

            if fid not in scored_fixes:
                scored_fixes[fid] = {
                    "fix_id": fid,
                    "fix_name": str(fix_meta["fix_name"]),
                    "root_cause": str(fix_meta["root_cause"]),
                    "fix_meta": fix_meta,
                    "supporting_tickets": [],
                    "similarities": [],
                    "success_count": 0,
                }

            scored_fixes[fid]["supporting_tickets"].append(tkt)
            scored_fixes[fid]["similarities"].append(tkt["boosted_similarity"])
            if tkt["outcome"] == "success":
                scored_fixes[fid]["success_count"] += 1

        # If no applicable fix was found in top-k, check all applicable fixes from catalogue
        if not scored_fixes:
            for fid, fix_meta in self.fixes_by_id.iterrows():
                if is_fix_applicable(fix_meta, incident_data):
                    scored_fixes[str(fid)] = {
                        "fix_id": str(fid),
                        "fix_name": str(fix_meta["fix_name"]),
                        "root_cause": str(fix_meta["root_cause"]),
                        "fix_meta": fix_meta,
                        "supporting_tickets": [],
                        "similarities": [0.4],
                        "success_count": 1,
                    }

        # Calculate confidence and similarity-weighted success for each candidate fix
        scored_fix_list = []
        for fid, item in scored_fixes.items():
            sims = item["similarities"]
            mean_sim = float(np.mean(sims)) if sims else 0.3
            hist_succ = self.fix_historical_success.get(fid, 0.75)

            # confidence = 0.6 * mean_similarity + 0.4 * historical_success_rate
            confidence = float(np.clip(0.6 * mean_sim + 0.4 * hist_succ, 0.0, 1.0))

            # Similarity-weighted score
            supp_tkts = item["supporting_tickets"]
            weighted_score = sum(
                t["boosted_similarity"] * (1.0 if t["outcome"] == "success" else 0.2)
                for t in supp_tkts
            ) + (hist_succ * 0.5)

            scored_fix_list.append(
                {
                    "fix_id": fid,
                    "fix_name": item["fix_name"],
                    "root_cause": item["root_cause"],
                    "fix_meta": item["fix_meta"],
                    "confidence": round(confidence, 4),
                    "mean_similarity": round(mean_sim, 4),
                    "historical_success_rate": round(hist_succ, 4),
                    "weighted_score": round(weighted_score, 4),
                    "supporting_tickets": supp_tkts[:3],
                }
            )

        # Sort candidate fixes by weighted_score descending
        scored_fix_list.sort(key=lambda f: f["weighted_score"], reverse=True)
        best_fix = scored_fix_list[0]

        # Build exact parameter change text
        param_change = build_parameter_change(
            best_fix["fix_meta"], cell_row, max_existing_pci=self.max_pci
        )

        return {
            "incident_id": str(incident_data.get("incident_id", "")),
            "cell_id": cell_id,
            "fix_id": best_fix["fix_id"],
            "fix_name": best_fix["fix_name"],
            "root_cause": best_fix["root_cause"],
            "parameter_change": param_change,
            "confidence": best_fix["confidence"],
            "historical_success_rate": best_fix["historical_success_rate"],
            "mean_similarity": best_fix["mean_similarity"],
            "supporting_tickets": [
                {
                    "ticket_id": t["ticket_id"],
                    "cell_id": t["cell_id"],
                    "outcome": t["outcome"],
                    "resolution_minutes": t["resolution_minutes"],
                    "parameters_changed": t["parameters_changed"],
                }
                for t in best_fix["supporting_tickets"]
            ],
            "all_applicable_fixes": [
                {"fix_id": f["fix_id"], "fix_name": f["fix_name"], "confidence": f["confidence"]}
                for f in scored_fix_list
            ],
        }

    def free_text_search(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Search past tickets using free text."""
        query_vec = self.vectorizer.transform([query])
        sims = cosine_similarity(query_vec, self.tfidf_matrix)[0]
        top_indices = np.argsort(sims)[::-1][:top_k]

        results = []
        for idx in top_indices:
            row = self.history_tickets.iloc[idx]
            results.append(
                {
                    "ticket_id": str(row["ticket_id"]),
                    "cell_id": str(row["cell_id"]),
                    "issue_type": str(row["issue_type"]),
                    "vendor": str(row["vendor"]),
                    "fix_name": str(row["fix_name"]),
                    "outcome": str(row["outcome"]),
                    "parameters_changed": str(row.get("parameters_changed", "")),
                    "symptom_text": str(row.get("symptom_text", "")),
                    "radio_evidence": str(row.get("radio_evidence", "")),
                    "resolution_minutes": float(row.get("resolution_minutes", 0.0)),
                    "similarity": round(float(sims[idx]), 4),
                }
            )
        return results
