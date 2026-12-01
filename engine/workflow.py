"""Ticket workflow engine for Unified Network Intelligence & Action Engine.

Manages in-memory ticket lifecycle:
  States: Detected -> Raised -> Assigned -> In progress -> Closed

All incidents start as 'Detected'. New manual tickets enter as 'Detected'.
State transitions are logged to results/audit_log.json (append-only).

This module NEVER edits data/*.csv files.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

VALID_STATES = ["Detected", "Raised", "Assigned", "In progress", "Closed"]

# Transitions: current_state -> allowed_next_states
VALID_TRANSITIONS: Dict[str, List[str]] = {
    "Detected": ["Raised"],
    "Raised": ["Assigned"],
    "Assigned": ["In progress"],
    "In progress": ["Closed"],
    "Closed": [],
}

# Held-out resolution columns (never exposed in platform view for live tickets)
HELD_OUT_COLUMNS = [
    "resolved_by", "attempts", "fix_id", "fix_name", "parameters_changed",
    "root_cause", "outcome", "response_minutes", "resolution_minutes",
    "closed_at", "engineer_notes",
]

AUDIT_LOG_PATH = Path(__file__).resolve().parent.parent / "results" / "audit_log.json"


# ---------------------------------------------------------------------------
# Audit log
# ---------------------------------------------------------------------------

def _append_audit(entry: Dict[str, Any]) -> None:
    """Append a workflow event to the audit log (creates file if missing)."""
    AUDIT_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    log: List[Dict] = []
    if AUDIT_LOG_PATH.exists():
        try:
            log = json.loads(AUDIT_LOG_PATH.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            log = []
    log.append(entry)
    AUDIT_LOG_PATH.write_text(json.dumps(log, indent=2, default=str), encoding="utf-8")


def load_audit_log() -> List[Dict[str, Any]]:
    """Return the full audit log as a list of dicts."""
    if not AUDIT_LOG_PATH.exists():
        return []
    try:
        return json.loads(AUDIT_LOG_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []


# ---------------------------------------------------------------------------
# Ticket registry (in-memory singleton, stored in session_state externally)
# ---------------------------------------------------------------------------

class TicketRegistry:
    """In-memory registry of workflow tickets for the current session.

    Tickets is a list of dicts. Each ticket has at minimum:
        ticket_id, incident_id, cell_id, site_id, vendor, issue_type,
        priority_label, priority_score, state, created_at, actor,
        activity (list of events), <held-out cols blanked for live>.
    """

    def __init__(self, incidents_df: pd.DataFrame, priority_engine: Any) -> None:
        """Initialise registry from the live incident dataframe."""
        self.priority_engine = priority_engine
        self._tickets: Dict[str, Dict[str, Any]] = {}
        self._id_to_incident: Dict[str, str] = {}  # ticket_id -> incident_id

        # Seed registry from live incidents (all start as 'Detected')
        for _, row in incidents_df.iterrows():
            if str(row.get("status", "")) == "live":
                tkt = self._make_ticket_from_incident(row, state="Detected")
                self._tickets[tkt["ticket_id"]] = tkt

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _make_ticket_from_incident(
        row: pd.Series, state: str = "Detected", actor: str = "system"
    ) -> Dict[str, Any]:
        """Build a ticket dict from an incident row (live; held-out cols blanked)."""
        now = datetime.now(tz=timezone.utc).isoformat()
        tkt_id = f"TKT-{row['incident_id'].replace('INC-', '')}"
        return {
            "ticket_id": tkt_id,
            "incident_id": str(row["incident_id"]),
            "cell_id": str(row.get("cell_id", "")),
            "site_id": str(row.get("site_id", "")),
            "vendor": str(row.get("vendor", "")),
            "issue_type": str(row.get("issue_type", "")),
            "priority_label": str(row.get("computed_priority_label", row.get("priority_label", "Low"))),
            "priority_score": float(row.get("computed_priority_score", row.get("priority_score", 0.0))),
            "state": state,
            "created_at": now,
            "assigned_engineer_id": None,
            "assigned_engineer_name": None,
            "approved_fix_id": None,
            "resolution_outcome": None,
            "resolution_minutes": None,
            "actor": actor,
            # Held-out blanked
            **{col: None for col in HELD_OUT_COLUMNS},
            # Activity timeline
            "activity": [
                {"timestamp": now, "actor": actor, "action": "Detected",
                 "detail": "Incident auto-detected by monitoring system."}
            ],
        }

    def _log_activity(self, ticket_id: str, actor: str, action: str, detail: str) -> None:
        tkt = self._tickets[ticket_id]
        event = {
            "timestamp": datetime.now(tz=timezone.utc).isoformat(),
            "actor": actor,
            "action": action,
            "detail": detail,
        }
        tkt["activity"].append(event)
        _append_audit({
            "ticket_id": ticket_id,
            "incident_id": tkt.get("incident_id"),
            **event,
        })

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def get_ticket(self, ticket_id: str) -> Optional[Dict[str, Any]]:
        return self._tickets.get(ticket_id)

    def get_ticket_for_incident(self, incident_id: str) -> Optional[Dict[str, Any]]:
        for tkt in self._tickets.values():
            if tkt["incident_id"] == incident_id:
                return tkt
        return None

    def all_tickets(self) -> List[Dict[str, Any]]:
        return list(self._tickets.values())

    def raise_ticket(
        self,
        incident_id: str,
        actor: str = "NOC_Operator",
        suggested_engineer_id: Optional[str] = None,
        suggested_fix_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Advance an incident's ticket from Detected -> Raised.

        Returns the updated ticket dict.
        """
        tkt = self.get_ticket_for_incident(incident_id)
        if tkt is None:
            raise KeyError(f"No ticket found for incident {incident_id}")
        self._transition(tkt["ticket_id"], "Raised", actor,
                         f"Ticket raised by {actor}. "
                         f"Suggested engineer: {suggested_engineer_id or 'none'}. "
                         f"Suggested fix: {suggested_fix_id or 'none'}.")
        if suggested_engineer_id:
            tkt["suggested_engineer_id"] = suggested_engineer_id
        if suggested_fix_id:
            tkt["suggested_fix_id"] = suggested_fix_id
        return tkt

    def assign_ticket(
        self,
        ticket_id: str,
        engineer_id: str,
        engineer_name: str,
        actor: str = "NOC_Operator",
    ) -> Dict[str, Any]:
        """Advance ticket from Raised -> Assigned."""
        tkt = self._tickets.get(ticket_id)
        if tkt is None:
            raise KeyError(f"Ticket {ticket_id} not found")
        self._transition(ticket_id, "Assigned", actor,
                         f"Assigned to {engineer_name} ({engineer_id}).")
        tkt["assigned_engineer_id"] = engineer_id
        tkt["assigned_engineer_name"] = engineer_name
        return tkt

    def start_work(
        self,
        ticket_id: str,
        actor: str = "NOC_Operator",
    ) -> Dict[str, Any]:
        """Advance ticket from Assigned -> In progress."""
        tkt = self._tickets.get(ticket_id)
        if tkt is None:
            raise KeyError(f"Ticket {ticket_id} not found")
        self._transition(ticket_id, "In progress", actor, "Work started.")
        return tkt

    def close_ticket(
        self,
        ticket_id: str,
        outcome: str,
        resolution_minutes: float,
        fix_id: Optional[str],
        notes: str = "",
        actor: str = "NOC_Operator",
    ) -> Dict[str, Any]:
        """Advance ticket from In progress -> Closed and record outcome."""
        tkt = self._tickets.get(ticket_id)
        if tkt is None:
            raise KeyError(f"Ticket {ticket_id} not found")
        self._transition(ticket_id, "Closed", actor,
                         f"Outcome: {outcome}. Resolution: {resolution_minutes:.0f} min. "
                         f"Fix: {fix_id or 'none'}. Notes: {notes[:120] if notes else 'none'}.")
        tkt["resolution_outcome"] = outcome
        tkt["resolution_minutes"] = resolution_minutes
        tkt["approved_fix_id"] = fix_id
        return tkt

    def approve_fix(self, ticket_id: str, fix_id: str, actor: str = "NOC_Operator") -> Dict[str, Any]:
        """Record fix approval without state transition (can happen any time after Raised)."""
        tkt = self._tickets.get(ticket_id)
        if tkt is None:
            raise KeyError(f"Ticket {ticket_id} not found")
        tkt["approved_fix_id"] = fix_id
        self._log_activity(ticket_id, actor, "Fix approved",
                           f"Fix {fix_id} approved and dispatched to element manager.")
        return tkt

    def new_manual_ticket(
        self,
        cell_id: str,
        issue_type: str,
        symptom_text: str,
        users_affected: Optional[int] = None,
        actor: str = "NOC_Operator",
    ) -> Dict[str, Any]:
        """Create a brand-new incident + ticket from a manual report.

        Scores using the PriorityEngine against the current distribution.
        Never edits data/*.csv.
        Returns the new ticket dict (incident_id = INC-MAN-{uuid4[:8]}).
        """
        inc_id = f"INC-MAN-{uuid.uuid4().hex[:8].upper()}"
        tkt_id = f"TKT-MAN-{uuid.uuid4().hex[:8].upper()}"
        now = datetime.now(tz=timezone.utc).isoformat()

        # Score using existing priority engine distribution
        scored = self.priority_engine.scored_df
        # Defaults
        cust_count = users_affected if users_affected else int(scored["customer_count"].median())
        arpu = float(scored["arpu_monthly"].median())
        sev_z = float(scored["severity_z"].quantile(0.5))
        hours = 2.0

        # Severity percentile = 0.5 (default as per spec)
        sev_pct = 0.5
        impact_share = 0.3 + 0.6 * sev_pct
        customers_affected = round(cust_count * impact_share)
        revenue_at_risk = round(customers_affected * arpu / 720.0 * hours, 2)

        # Score components
        pr_cust = float((scored["computed_customers_affected"] < customers_affected).mean())
        pr_rev = float((scored["computed_revenue_at_risk"] < revenue_at_risk).mean())
        score = round(25.0 * pr_cust + 20.0 * pr_rev + 25.0 * sev_pct, 1)

        if score >= 70:
            p_label = "Critical"
        elif score >= 55:
            p_label = "High"
        elif score >= 40:
            p_label = "Medium"
        else:
            p_label = "Low"

        tkt: Dict[str, Any] = {
            "ticket_id": tkt_id,
            "incident_id": inc_id,
            "cell_id": cell_id,
            "site_id": "",
            "vendor": "",
            "issue_type": issue_type,
            "symptom_text": symptom_text,
            "priority_label": p_label,
            "priority_score": score,
            "customers_affected": customers_affected,
            "revenue_at_risk": revenue_at_risk,
            "state": "Detected",
            "created_at": now,
            "assigned_engineer_id": None,
            "assigned_engineer_name": None,
            "approved_fix_id": None,
            "resolution_outcome": None,
            "resolution_minutes": None,
            "actor": actor,
            **{col: None for col in HELD_OUT_COLUMNS},
            "activity": [
                {"timestamp": now, "actor": actor, "action": "Detected",
                 "detail": f"Manual ticket created. Symptom: {symptom_text[:200]}"}
            ],
        }
        self._tickets[tkt_id] = tkt
        _append_audit({
            "ticket_id": tkt_id,
            "incident_id": inc_id,
            "timestamp": now,
            "actor": actor,
            "action": "New manual ticket",
            "detail": f"cell={cell_id}, issue_type={issue_type}, score={score}, label={p_label}",
        })
        return tkt

    # ------------------------------------------------------------------
    # Internal transition guard
    # ------------------------------------------------------------------

    def _transition(self, ticket_id: str, new_state: str, actor: str, detail: str) -> None:
        tkt = self._tickets[ticket_id]
        current = tkt["state"]
        allowed = VALID_TRANSITIONS.get(current, [])
        if new_state not in allowed:
            raise ValueError(
                f"Invalid transition for {ticket_id}: {current} -> {new_state}. "
                f"Allowed: {allowed}"
            )
        tkt["state"] = new_state
        self._log_activity(ticket_id, actor, new_state, detail)


# ---------------------------------------------------------------------------
# FastAPI extension helpers (for engine/api.py extension)
# ---------------------------------------------------------------------------

def get_workflow_state(ticket_id: str, registry: TicketRegistry) -> Optional[Dict[str, Any]]:
    """Return ticket dict for API GET /incidents/{id} workflow_state field."""
    tkt = registry.get_ticket(ticket_id)
    if tkt is None:
        return None
    return {
        "ticket_id": tkt["ticket_id"],
        "state": tkt["state"],
        "assigned_engineer_id": tkt.get("assigned_engineer_id"),
        "assigned_engineer_name": tkt.get("assigned_engineer_name"),
        "approved_fix_id": tkt.get("approved_fix_id"),
        "resolution_outcome": tkt.get("resolution_outcome"),
        "activity": tkt.get("activity", []),
    }
