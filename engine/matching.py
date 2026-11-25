"""Engineer matching engine and learning loop.

Recommends the best 3 engineers for an incident based on:
- Smoothed historical success rate: (successes + a*p0) / (attempts + a), a=5
- Relative resolution speed factor compared to the vendor x issue_type median
- Geographic zone match (base_zone == incident.zone)
- Availability status ('available' vs unavailable)
- Workload penalty (current_workload / 5)

Learning loop updates engineer statistics and ticket states in-memory.
"""

from typing import Any, Dict, List, Optional, Tuple, Union
import numpy as np
import pandas as pd

from engine.loader import DataLoader, load_engineers, load_tickets


class EngineerMatchingEngine:
    """Engine for ranking and recommending telecom field/NOC engineers.

    Default policy: 'skill_first' (Skill-first with availability filter)
    - Available engineers are prioritized first.
    - Ranked by: 0.70 * smoothed_success + 0.30 * speed_factor
    - Tie-breaker: same_zone (base_zone == incident.zone)

    Also supports 'full_composite', 'skill_only', and 'skill_speed' for ablations.
    """

    SMOOTHING_ALPHA = 5.0
    DEFAULT_POLICY = "skill_first"

    # Full composite formula weights (for ablation comparison)
    WEIGHT_SUCCESS = 0.45
    WEIGHT_SPEED = 0.20
    WEIGHT_ZONE = 0.15
    WEIGHT_AVAILABILITY = 0.10
    WEIGHT_WORKLOAD_PENALTY = 0.10

    def __init__(
        self,
        engineers_df: Optional[pd.DataFrame] = None,
        tickets_df: Optional[pd.DataFrame] = None,
    ):
        # Working copy of engineers
        if engineers_df is None:
            self.engineers_df = load_engineers().copy()
        else:
            self.engineers_df = engineers_df.copy()

        # Tickets strictly filtered to history initially
        if tickets_df is None:
            raw_tickets = load_tickets(platform_view=False)
        else:
            raw_tickets = tickets_df.copy()

        # In-memory ticket tracking
        self.tickets_history = raw_tickets[raw_tickets["status"] == "history"].copy()
        self.tickets_live = raw_tickets[raw_tickets["status"] == "live"].copy()

        # Precompute initial statistical baselines
        self._recompute_stats()

    def _recompute_stats(self) -> None:
        """Recompute engineer and benchmark statistics from history tickets."""
        df = self.tickets_history

        # Benchmark p0 and median resolution time by (vendor, issue_type)
        grouped = df.groupby(["vendor", "issue_type"])
        self.benchmark_p0: Dict[Tuple[str, str], float] = (
            grouped["outcome"]
            .apply(lambda s: float((s == "success").sum() / max(len(s), 1)))
            .to_dict()
        )
        self.benchmark_med_time: Dict[Tuple[str, str], float] = (
            grouped["resolution_minutes"].median().to_dict()
        )
        self.global_p0 = float((df["outcome"] == "success").sum() / max(len(df), 1))
        self.global_med_time = float(df["resolution_minutes"].median())

        # Engineer-level stats by (engineer_id, vendor, issue_type)
        eng_grouped = df.groupby(["resolved_by", "vendor", "issue_type"])
        self.engineer_attempts: Dict[Tuple[str, str, str], int] = (
            eng_grouped["ticket_id"].count().to_dict()
        )
        self.engineer_successes: Dict[Tuple[str, str, str], int] = (
            eng_grouped["outcome"]
            .apply(lambda s: int((s == "success").sum()))
            .to_dict()
        )
        self.engineer_med_time: Dict[Tuple[str, str, str], float] = (
            eng_grouped["resolution_minutes"].median().to_dict()
        )

        # Also store raw resolution minutes list per (eng, vendor, issue) for dynamic medians
        self.engineer_time_samples: Dict[Tuple[str, str, str], List[float]] = {}
        for (eng, v, it), g in eng_grouped:
            self.engineer_time_samples[(str(eng), str(v), str(it))] = g[
                "resolution_minutes"
            ].dropna().tolist()

    def score_engineer(
        self,
        engineer_row: pd.Series,
        vendor: str,
        issue_type: str,
        zone: str,
        policy: str = "skill_first",
    ) -> Dict[str, Any]:
        """Compute matching score and detailed breakdown for an engineer on a given incident.

        Policies:
        - 'skill_first' (Default): Available first, scored by 0.7*smoothed_success + 0.3*speed, tie-break by zone.
        - 'full_composite': 0.45*success + 0.20*speed + 0.15*zone + 0.10*avail - 0.10*(workload/5)
        - 'skill_only': smoothed_success
        - 'skill_speed': 0.70*smoothed_success + 0.30*speed_factor
        """
        eng_id = str(engineer_row["engineer_id"])
        key = (eng_id, vendor, issue_type)
        bm_key = (vendor, issue_type)

        p0 = self.benchmark_p0.get(bm_key, self.global_p0)
        t_ref = self.benchmark_med_time.get(bm_key, self.global_med_time)

        attempts = self.engineer_attempts.get(key, 0)
        successes = self.engineer_successes.get(key, 0)

        # Smoothed success rate
        smoothed_success = (successes + self.SMOOTHING_ALPHA * p0) / (
            attempts + self.SMOOTHING_ALPHA
        )

        # Speed factor: median resolution time relative to benchmark median
        # If no attempts on this skill, fallback t_eng is t_ref
        t_eng = self.engineer_med_time.get(key, t_ref)
        if t_eng > 0:
            speed_ratio = t_ref / t_eng
            # Smoothly map speed ratio into [0, 1] range: ratio 1.0 -> 0.67, ratio > 1.5 -> 1.0
            speed_factor = float(np.clip(speed_ratio / 1.5, 0.1, 1.0))
        else:
            speed_factor = 0.67

        # Same-zone match
        eng_zone = str(engineer_row.get("base_zone", ""))
        same_zone = 1.0 if eng_zone == zone else 0.0

        # Availability
        is_avail = 1.0 if str(engineer_row.get("availability", "")).lower() == "available" else 0.0

        # Workload penalty
        current_workload = float(engineer_row.get("current_workload", 0))
        workload_penalty = float(current_workload / 5.0)

        # Compute score based on selected policy
        if policy == "skill_first":
            # Rank available engineers by 0.7*smoothed_success + 0.3*speed, tie-break by zone
            skill_speed = 0.70 * smoothed_success + 0.30 * speed_factor
            if is_avail == 1.0:
                total_score = skill_speed + 0.001 * same_zone
                rank_priority = 1
            else:
                total_score = skill_speed * 0.5
                rank_priority = 0
        elif policy == "skill_only":
            total_score = smoothed_success
            rank_priority = 1
        elif policy == "skill_speed":
            total_score = 0.70 * smoothed_success + 0.30 * speed_factor
            rank_priority = 1
        else:  # full_composite
            total_score = (
                self.WEIGHT_SUCCESS * smoothed_success
                + self.WEIGHT_SPEED * speed_factor
                + self.WEIGHT_ZONE * same_zone
                + self.WEIGHT_AVAILABILITY * is_avail
                - self.WEIGHT_WORKLOAD_PENALTY * workload_penalty
            )
            rank_priority = 1

        # Reason text
        specialities = str(engineer_row.get("specialities", ""))
        primary_vendor = str(engineer_row.get("primary_vendor", ""))
        sec_vendor = str(engineer_row.get("secondary_vendor", ""))

        if attempts > 0:
            raw_rate = (successes / attempts) * 100
            history_desc = f"{vendor} {issue_type}: {smoothed_success*100:.0f}% smoothed success ({successes}/{attempts} resolved, {raw_rate:.0f}% raw)"
        else:
            history_desc = f"{vendor} {issue_type}: benchmark prior {p0*100:.0f}% (no direct prior tickets)"

        zone_desc = "same zone" if same_zone == 1.0 else f"zone {eng_zone} (incident in {zone})"
        avail_desc = "available" if is_avail == 1.0 else "currently busy"
        workload_desc = f"workload: {int(current_workload)}/5"
        speed_desc = f"speed: {t_eng:.0f}m vs benchmark {t_ref:.0f}m"

        reason = f"{history_desc}, {speed_desc}, {zone_desc}, {avail_desc}, {workload_desc}"

        return {
            "engineer_id": eng_id,
            "name": str(engineer_row["name"]),
            "score": round(float(total_score), 4),
            "rank_priority": rank_priority,
            "smoothed_success": round(float(smoothed_success), 4),
            "speed_factor": round(float(speed_factor), 4),
            "same_zone": bool(same_zone == 1.0),
            "availability": str(engineer_row.get("availability", "")),
            "current_workload": int(current_workload),
            "attempts": int(attempts),
            "successes": int(successes),
            "engineer_med_minutes": round(float(t_eng), 1),
            "benchmark_med_minutes": round(float(t_ref), 1),
            "base_zone": eng_zone,
            "primary_vendor": primary_vendor,
            "secondary_vendor": sec_vendor,
            "reason": reason,
        }

    def recommend(
        self,
        incident: Union[str, Dict[str, Any], pd.Series],
        top_k: int = 3,
        policy: str = "skill_first",
    ) -> List[Dict[str, Any]]:
        """Recommend top-k distinct engineers for an incident.

        Args:
            incident: incident_id string, incident dict, or row Series.
            top_k: Number of engineers to return (default 3).
            policy: 'skill_first' (default), 'full_composite', 'skill_only', 'skill_speed'
        """
        # Resolve incident attributes
        if isinstance(incident, str):
            # Lookup incident
            loader = DataLoader()
            incidents_df = loader.incidents
            row_matches = incidents_df[incidents_df["incident_id"] == incident]
            if row_matches.empty:
                raise KeyError(f"Incident {incident} not found.")
            incident_data = row_matches.iloc[0]
        elif isinstance(incident, dict):
            incident_data = pd.Series(incident)
        else:
            incident_data = incident

        vendor = str(incident_data["vendor"])
        issue_type = str(incident_data["issue_type"])
        zone = str(incident_data["zone"])

        scored_candidates: List[Dict[str, Any]] = []
        for _, eng_row in self.engineers_df.iterrows():
            cand = self.score_engineer(
                eng_row, vendor, issue_type, zone, policy=policy
            )
            scored_candidates.append(cand)

        # Sort descending: rank_priority first (available first for skill_first), then score descending
        scored_candidates.sort(
            key=lambda c: (c.get("rank_priority", 1), c["score"]), reverse=True
        )

        # Ensure top_k distinct engineers
        distinct_candidates: List[Dict[str, Any]] = []
        seen_ids = set()
        for cand in scored_candidates:
            if cand["engineer_id"] not in seen_ids:
                seen_ids.add(cand["engineer_id"])
                distinct_candidates.append(cand)
            if len(distinct_candidates) == top_k:
                break

        return distinct_candidates

    def close_ticket(
        self,
        ticket_id: str,
        outcome: str,
        resolution_minutes: float,
        fix_id: str,
        engineer_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Learning loop: close a ticket and update statistics in memory.

        Args:
            ticket_id: Ticket ID being closed.
            outcome: 'success' or 'escalated'.
            resolution_minutes: Actual time to resolve in minutes.
            fix_id: ID of fix applied.
            engineer_id: Engineer who completed the resolution (optional if already assigned).
        """
        outcome_clean = outcome.strip().lower()
        if outcome_clean not in {"success", "escalated"}:
            raise ValueError(f"Outcome must be 'success' or 'escalated', got '{outcome}'")

        # Find ticket in live or history
        ticket_row: Optional[pd.Series] = None
        is_live = False

        live_match = self.tickets_live[self.tickets_live["ticket_id"] == ticket_id]
        if not live_match.empty:
            ticket_row = live_match.iloc[0].copy()
            is_live = True
        else:
            hist_match = self.tickets_history[self.tickets_history["ticket_id"] == ticket_id]
            if not hist_match.empty:
                ticket_row = hist_match.iloc[0].copy()

        if ticket_row is None:
            raise KeyError(f"Ticket ID '{ticket_id}' not found in live or history tickets.")

        vendor = str(ticket_row["vendor"])
        issue_type = str(ticket_row["issue_type"])
        resolved_by = engineer_id or str(ticket_row.get("resolved_by", "ENG-001"))
        if pd.isna(resolved_by) or not resolved_by or resolved_by == "nan":
            resolved_by = engineer_id or "ENG-001"

        # Update in-memory ticket record
        closed_record = ticket_row.to_dict()
        closed_record["status"] = "history"
        closed_record["resolved_by"] = resolved_by
        closed_record["outcome"] = outcome_clean
        closed_record["resolution_minutes"] = float(resolution_minutes)
        closed_record["fix_id"] = fix_id
        closed_record["closed_at"] = pd.Timestamp.now().isoformat()

        # Append to tickets_history and remove from tickets_live
        if is_live:
            self.tickets_live = self.tickets_live[
                self.tickets_live["ticket_id"] != ticket_id
            ]
        self.tickets_history = pd.concat(
            [self.tickets_history, pd.DataFrame([closed_record])],
            ignore_index=True,
        )

        # Update engineer workload (decrement if > 0)
        eng_mask = self.engineers_df["engineer_id"] == resolved_by
        if eng_mask.any():
            curr_load = self.engineers_df.loc[eng_mask, "current_workload"].iloc[0]
            self.engineers_df.loc[eng_mask, "current_workload"] = max(0, curr_load - 1)

        # Update stats
        self._recompute_stats()

        return {
            "ticket_id": ticket_id,
            "status": "closed",
            "resolved_by": resolved_by,
            "outcome": outcome_clean,
            "resolution_minutes": float(resolution_minutes),
            "fix_id": fix_id,
            "engineer_new_workload": int(
                self.engineers_df.loc[eng_mask, "current_workload"].iloc[0]
            )
            if eng_mask.any()
            else 0,
            "message": f"Ticket {ticket_id} closed successfully. Learning loop updated engineer statistics.",
        }

    def get_all_engineers(self) -> List[Dict[str, Any]]:
        """Return list of all engineers and current status."""
        return self.engineers_df.to_dict(orient="records")
