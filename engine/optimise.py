"""Proactive Cell Optimisation Engine.

Identifies similar cells at risk of recurring incidents and recommends
proactive preventive parameter tuning.

Features:
- Filter candidates by identical vendor and band.
- Match on historical recurrence of the same issue_type.
- KPI profile standardization over history period (median load_users, mean_cqi, median thp_dl_mbps).
- Site co-location and inter-site neighbour affinity bonuses.
- Fix applicability verification for target cells.
- Estimated benefit = past_incident_rate * fix_success_rate * horizon_days.
- Simulated approval audit log.
"""

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple, Union
import numpy as np
import pandas as pd

from engine.knowledge import build_parameter_change, is_fix_applicable
from engine.loader import (
    DataLoader,
    load_cells,
    load_fix_catalogue,
    load_incidents,
    load_kpi_hourly,
    load_tickets,
)


class ProactiveOptimisationEngine:
    """Recommends and simulates proactive parameter tuning across vulnerable cells."""

    HISTORY_DAYS = 24.75  # Oct 05 00:00 to Oct 29 18:00
    DEFAULT_HORIZON_DAYS = 7.0

    def __init__(
        self,
        cells_df: Optional[pd.DataFrame] = None,
        kpi_df: Optional[pd.DataFrame] = None,
        incidents_df: Optional[pd.DataFrame] = None,
        tickets_df: Optional[pd.DataFrame] = None,
        fixes_df: Optional[pd.DataFrame] = None,
    ):
        self.cells_df = load_cells() if cells_df is None else cells_df.copy()
        self.cells_by_id = self.cells_df.set_index("cell_id")

        if kpi_df is None:
            raw_kpi = load_kpi_hourly()
        else:
            raw_kpi = kpi_df.copy()

        self.train_kpi = raw_kpi[raw_kpi["split"] == "train"].copy()

        if incidents_df is None:
            self.incidents_df = load_incidents()
        else:
            self.incidents_df = incidents_df.copy()

        self.history_incidents = self.incidents_df[
            self.incidents_df["status"] == "history"
        ].copy()

        if tickets_df is None:
            self.tickets_df = load_tickets(platform_view=False)
        else:
            self.tickets_df = tickets_df.copy()

        self.fixes_df = load_fix_catalogue() if fixes_df is None else fixes_df.copy()
        self.fixes_by_id = self.fixes_df.set_index("fix_id")
        self.max_pci = int(self.cells_df["pci"].max())

        # Precompute KPI profiles
        self._precompute_kpi_profiles()

        # Precompute historical recurrence
        self.hist_recurrence = (
            self.history_incidents.groupby(["cell_id", "issue_type"])
            .size()
            .to_dict()
        )

        # Precompute fix empirical success rates
        self._compute_fix_success_rates()

        # Audit log for simulated approvals
        self.audit_log: List[Dict[str, Any]] = []

    def _precompute_kpi_profiles(self) -> None:
        """Precompute and standardize cell KPI profiles from history period."""
        grouped = self.train_kpi.groupby("cell_id").agg(
            med_load=("load_users", "median"),
            mean_cqi=("mean_cqi", "mean"),
            med_thp=("thp_dl_mbps", "median"),
        )
        self.kpi_profile = grouped
        # Standardize (z-score)
        self.kpi_std = (grouped - grouped.mean()) / grouped.std().replace(0, 1)

    def _compute_fix_success_rates(self) -> None:
        """Precompute success rate of fixes from history tickets."""
        hist_tkts = self.tickets_df[self.tickets_df["status"] == "history"]
        succ_rates = (
            hist_tkts.groupby("fix_id")["outcome"]
            .apply(lambda s: float((s == "success").sum() / max(len(s), 1)))
            .to_dict()
        )

        self.fix_success_rates: Dict[str, float] = {}
        for _, row in self.fixes_df.iterrows():
            fid = str(row["fix_id"])
            if fid in succ_rates:
                self.fix_success_rates[fid] = succ_rates[fid]
            else:
                self.fix_success_rates[fid] = float(row.get("base_success", 0.75))

    def _get_neighbours(self, cell_id: str) -> Set[str]:
        """Parse neighbour cell IDs for a given cell."""
        if cell_id not in self.cells_by_id.index:
            return set()
        raw = str(self.cells_by_id.loc[cell_id].get("neighbours_other_sites", ""))
        if not raw or pd.isna(raw) or raw == "nan":
            return set()
        return set(raw.split("|"))

    def recommend_optimisations(
        self,
        ticket_or_id: Union[str, Dict[str, Any], pd.Series],
        horizon_days: float = DEFAULT_HORIZON_DAYS,
        top_k: int = 3,
    ) -> List[Dict[str, Any]]:
        """Find vulnerable similar cells for a successful fix and estimate benefit.

        Args:
            ticket_or_id: ticket_id string or ticket record dict/Series.
            horizon_days: Forecast horizon in days (default 7).
            top_k: Number of candidate cells to return (default 3).
        """
        # Resolve ticket details
        if isinstance(ticket_or_id, str):
            matches = self.tickets_df[self.tickets_df["ticket_id"] == ticket_or_id]
            if matches.empty:
                raise KeyError(f"Ticket {ticket_or_id} not found.")
            ticket_row = matches.iloc[0]
        elif isinstance(ticket_or_id, dict):
            ticket_row = pd.Series(ticket_or_id)
        else:
            ticket_row = ticket_or_id

        src_cell = str(ticket_row["cell_id"])
        vendor = str(ticket_row["vendor"])
        issue_type = str(ticket_row["issue_type"])
        fix_id = str(ticket_row["fix_id"])

        if src_cell not in self.cells_by_id.index:
            raise KeyError(f"Source cell {src_cell} not found.")

        src_cell_info = self.cells_by_id.loc[src_cell]
        band = str(src_cell_info["band"])
        src_site = str(src_cell_info["site_id"])
        src_nbrs = self._get_neighbours(src_cell)

        fix_meta = self.fixes_by_id.loc[fix_id] if fix_id in self.fixes_by_id.index else None
        fix_name = str(fix_meta["fix_name"]) if fix_meta is not None else str(ticket_row.get("fix_name", ""))
        fix_succ_rate = self.fix_success_rates.get(fix_id, 0.80)

        # Candidate cells: same vendor and band, not src_cell itself
        cand_mask = (
            (self.cells_df["vendor"] == vendor)
            & (self.cells_df["band"] == band)
            & (self.cells_df["cell_id"] != src_cell)
        )
        cand_cells = self.cells_df[cand_mask].copy()

        if cand_cells.empty:
            return []

        src_kpi_vec = self.kpi_std.loc[[src_cell]].values

        scored_candidates = []
        for _, cand_row in cand_cells.iterrows():
            c_id = str(cand_row["cell_id"])
            c_site = str(cand_row["site_id"])

            # Verify fix applicability for target cell
            if fix_meta is not None:
                cand_as_inc = cand_row.to_dict()
                cand_as_inc["issue_type"] = issue_type
                cand_as_inc["mean_thp_mbps"] = float(self.kpi_profile.loc[c_id, "med_thp"])
                cand_as_inc["thp_drop_pct"] = 0.0
                if not is_fix_applicable(fix_meta, cand_as_inc):
                    continue

            # KPI distance
            c_kpi_vec = self.kpi_std.loc[[c_id]].values
            kpi_dist = float(np.linalg.norm(src_kpi_vec - c_kpi_vec))

            # Recurrence in history
            rec_count = int(self.hist_recurrence.get((c_id, issue_type), 0))
            past_rate_daily = float(rec_count / self.HISTORY_DAYS)

            # Benefit: estimated incidents prevented over horizon
            est_benefit = round(past_rate_daily * fix_succ_rate * horizon_days, 3)

            is_same_site = bool(c_site == src_site)
            is_nbr = bool(c_id in src_nbrs)

            # Ranking distance: reward same site, neighbour, and recurring failures
            rank_score = (
                kpi_dist
                - (0.8 if is_same_site else 0.0)
                - (0.5 if is_nbr else 0.0)
                - (0.5 * rec_count)
            )

            relation = "same_site" if is_same_site else ("neighbour" if is_nbr else "co_profile")

            # Parameter change for target cell
            param_change = build_parameter_change(
                fix_meta, cand_row, max_existing_pci=self.max_pci
            ) if fix_meta is not None else ""

            reason = (
                f"{c_id} ({vendor} {band}) on {c_site} ({relation}): "
                f"had {rec_count} past {issue_type} incidents, KPI profile distance {kpi_dist:.2f}, "
                f"est. {est_benefit:.2f} incidents prevented over {horizon_days:.0f}d."
            )

            scored_candidates.append(
                {
                    "cell_id": c_id,
                    "site_id": c_site,
                    "vendor": vendor,
                    "band": band,
                    "relation": relation,
                    "kpi_distance": round(kpi_dist, 3),
                    "ranking_score": round(rank_score, 3),
                    "history_recurrence": rec_count,
                    "past_incident_rate_daily": round(past_rate_daily, 4),
                    "estimated_benefit": est_benefit,
                    "fix_id": fix_id,
                    "fix_name": fix_name,
                    "recommended_parameter_change": param_change,
                    "reason": reason,
                }
            )

        # Sort by ranking score ascending (lowest distance/best candidate first)
        scored_candidates.sort(key=lambda x: x["ranking_score"])
        return scored_candidates[:top_k]

    def apply_optimisation(
        self,
        cell_id: str,
        fix_id: str,
        parameter_change: str,
        approved_by: str = "NOC_Operator",
        ticket_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Simulate applying a proactive optimisation and record an audit log entry."""
        audit_entry = {
            "action_id": f"OPT-{len(self.audit_log) + 1:04d}",
            "cell_id": cell_id,
            "fix_id": fix_id,
            "parameter_change": parameter_change,
            "approved_by": approved_by,
            "source_ticket_id": ticket_id,
            "timestamp": datetime.now().isoformat(),
            "status": "applied_simulated",
            "message": f"Simulated parameter tuning '{parameter_change}' successfully approved on cell {cell_id}.",
        }
        self.audit_log.append(audit_entry)
        return audit_entry

    def get_audit_log(self) -> List[Dict[str, Any]]:
        """Return full audit log of simulated proactive changes."""
        return list(self.audit_log)
