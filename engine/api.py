"""FastAPI REST Service for Unified Network Intelligence & Action Engine.

Exposes endpoints for:
- Incidents triage & explainability (GET /incidents, GET /incidents/{id})
- Engineer matching (GET /incidents/{id}/engineers)
- Copilot resolution recommendation (GET /incidents/{id}/recommendation)
- Dynamic learning loop ticket closure (POST /tickets/{id}/close)
- Cell topology & telemetry (GET /cells, GET /cells/{id}/kpis)
- Proactive cell optimisation (GET /optimisation/{ticket_id})
- High-level NOC summary statistics (GET /summary)
"""

from typing import Any, Dict, List, Optional
from fastapi import FastAPI, HTTPException, Query, status
from pydantic import BaseModel, Field

from engine.knowledge import KnowledgeHub
from engine.loader import DataLoader
from engine.matching import EngineerMatchingEngine
from engine.optimise import ProactiveOptimisationEngine
from engine.priority import PriorityEngine
from engine.workflow import TicketRegistry, get_workflow_state

app = FastAPI(
    title="Unified Network Intelligence & Action Engine API",
    description="AIOps platform for Telecom NOC incident prioritization, engineer matching, Copilot recommendations, and proactive cell optimisation.",
    version="0.2.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# Shared in-memory engine components
data_loader = DataLoader()
priority_engine = PriorityEngine(incidents_df=data_loader.incidents)
matching_engine = EngineerMatchingEngine(
    engineers_df=data_loader.engineers, tickets_df=data_loader.tickets
)
knowledge_hub = KnowledgeHub(
    tickets_df=data_loader.tickets,
    fixes_df=data_loader.fix_catalogue,
    cells_df=data_loader.cells,
)
optimise_engine = ProactiveOptimisationEngine(
    cells_df=data_loader.cells,
    kpi_df=data_loader.kpi_hourly,
    incidents_df=data_loader.incidents,
    tickets_df=data_loader.tickets,
    fixes_df=data_loader.fix_catalogue,
)
ticket_registry = TicketRegistry(
    incidents_df=priority_engine.get_ranked_incidents(status="live"),
    priority_engine=priority_engine,
)


class CreateTicketRequest(BaseModel):
    incident_id: Optional[str] = Field(
        None,
        description="Existing live incident ID to raise a ticket for",
        examples=["INC-0242"],
    )
    cell_id: Optional[str] = Field(
        None,
        description="Cell ID for a new manual ticket",
        examples=["Cell_1"],
    )
    issue_type: Optional[str] = Field(
        None,
        description="Issue type for a new manual ticket",
        examples=["congestion"],
    )
    symptom_text: Optional[str] = Field(
        None,
        description="Symptom description for a new manual ticket",
    )
    users_affected: Optional[int] = Field(None, ge=0)
    actor: str = "NOC_Operator"


class AssignTicketRequest(BaseModel):
    engineer_id: str
    engineer_name: Optional[str] = None
    actor: str = "NOC_Operator"


class UpdateTicketStatusRequest(BaseModel):
    status: str = Field(..., description="Target workflow state: Raised, Assigned, In progress, Closed")
    outcome: Optional[str] = None
    resolution_minutes: Optional[float] = Field(None, ge=0.0)
    fix_id: Optional[str] = None
    notes: str = ""
    actor: str = "NOC_Operator"


class CloseTicketRequest(BaseModel):
    outcome: str = Field(
        ...,
        description="Outcome of resolution: 'success' or 'escalated'",
        examples=["success"],
    )
    resolution_minutes: float = Field(
        ...,
        description="Total duration in minutes to resolve the ticket",
        ge=0.0,
        examples=[45.0],
    )
    fix_id: str = Field(
        ...,
        description="ID of the applied fix from fix catalogue",
        examples=["F06"],
    )
    engineer_id: Optional[str] = Field(
        None,
        description="Engineer who resolved the incident (optional)",
        examples=["ENG-001"],
    )


class ApplyOptimisationRequest(BaseModel):
    cell_id: str
    fix_id: str
    parameter_change: str
    approved_by: str = "NOC_Operator"
    source_ticket_id: Optional[str] = None


@app.get("/summary", tags=["NOC Overview"])
def get_summary() -> Dict[str, Any]:
    """Retrieve global NOC metrics and active operational status."""
    ranked_live = priority_engine.get_ranked_incidents(status="live")
    engineers = matching_engine.get_all_engineers()

    pri_counts = (
        ranked_live["computed_priority_label"].value_counts().to_dict()
        if not ranked_live.empty
        else {}
    )

    total_rev = (
        float(ranked_live["computed_revenue_at_risk"].sum())
        if not ranked_live.empty
        else 0.0
    )
    total_cust = (
        int(ranked_live["computed_customers_affected"].sum())
        if not ranked_live.empty
        else 0
    )
    avail_engs = sum(
        1
        for e in engineers
        if str(e.get("availability", "")).lower() == "available"
    )

    return {
        "status": "operational",
        "total_cells": len(data_loader.cells),
        "open_incidents_count": len(ranked_live),
        "closed_history_tickets_count": len(matching_engine.tickets_history),
        "priority_breakdown": {
            "Critical": int(pri_counts.get("Critical", 0)),
            "High": int(pri_counts.get("High", 0)),
            "Medium": int(pri_counts.get("Medium", 0)),
            "Low": int(pri_counts.get("Low", 0)),
        },
        "total_revenue_at_risk": round(total_rev, 2),
        "total_customers_affected": total_cust,
        "available_engineers_count": avail_engs,
        "total_engineers_count": len(engineers),
    }


@app.get("/incidents", tags=["Incidents"])
def list_incidents(
    status: Optional[str] = Query(
        None, description="Filter by status: 'live' or 'history'"
    ),
    type: Optional[str] = Query(
        None,
        description="Filter by issue type: cell_outage, congestion, quality_degradation, throughput_drop, access_failure",
    ),
    priority: Optional[str] = Query(
        None,
        description="Filter by priority label: Critical, High, Medium, Low",
    ),
) -> List[Dict[str, Any]]:
    """List incidents ranked by Priority Score descending with optional filters."""
    df = priority_engine.get_ranked_incidents(
        status=status, issue_type=type, priority_label=priority
    )
    # Format timestamps
    out = df.copy()
    if "start_time" in out.columns:
        out["start_time"] = out["start_time"].astype(str)
    if "end_time" in out.columns:
        out["end_time"] = out["end_time"].astype(str)
    return out.to_dict(orient="records")


@app.get("/incidents/{incident_id}", tags=["Incidents"])
def get_incident(incident_id: str) -> Dict[str, Any]:
    """Retrieve detailed information and Priority Score explanation for a specific incident."""
    try:
        explanation = priority_engine.explain(incident_id)
        # Find raw incident row
        matches = data_loader.incidents[
            data_loader.incidents["incident_id"] == incident_id
        ]
        raw_info = (
            matches.iloc[0].to_dict()
            if not matches.empty
            else {"incident_id": incident_id}
        )
        if "start_time" in raw_info:
            raw_info["start_time"] = str(raw_info["start_time"])
        if "end_time" in raw_info:
            raw_info["end_time"] = str(raw_info["end_time"])

        tkt = ticket_registry.get_ticket_for_incident(incident_id)
        wf_state = get_workflow_state(tkt["ticket_id"], ticket_registry) if tkt else None

        return {
            "incident": raw_info,
            "priority_explanation": explanation,
            "workflow_state": wf_state,
        }
    except KeyError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Incident '{incident_id}' not found.",
        )


@app.get("/incidents/{incident_id}/engineers", tags=["Engineer Matching"])
def get_incident_engineers(
    incident_id: str, top_k: int = Query(3, ge=1, le=12)
) -> List[Dict[str, Any]]:
    """Recommend top-k engineers for an incident with scoring and reasons."""
    try:
        return matching_engine.recommend(incident_id, top_k=top_k)
    except KeyError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Incident '{incident_id}' not found.",
        )


@app.get(
    "/incidents/{incident_id}/recommendation", tags=["Knowledge Hub (Copilot)"]
)
def get_incident_recommendation(incident_id: str) -> Dict[str, Any]:
    """Retrieve Copilot recommended fix, exact parameter change, and supporting past tickets."""
    try:
        return knowledge_hub.recommend_fix(incident_id, k=8)
    except KeyError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Incident '{incident_id}' not found.",
        )


@app.post("/tickets", tags=["Workflow"])
def create_or_raise_ticket(payload: CreateTicketRequest) -> Dict[str, Any]:
    """Raise a ticket for an existing live incident or create a new manual ticket."""
    if payload.incident_id:
        try:
            return ticket_registry.raise_ticket(
                incident_id=payload.incident_id,
                actor=payload.actor,
            )
        except KeyError as e:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
        except ValueError as e:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    if payload.cell_id and payload.issue_type and payload.symptom_text:
        return ticket_registry.new_manual_ticket(
            cell_id=payload.cell_id,
            issue_type=payload.issue_type,
            symptom_text=payload.symptom_text,
            users_affected=payload.users_affected,
            actor=payload.actor,
        )

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Provide either 'incident_id' or ('cell_id', 'issue_type', 'symptom_text').",
    )


@app.post("/tickets/{ticket_id}/assign", tags=["Workflow"])
def assign_ticket_endpoint(ticket_id: str, payload: AssignTicketRequest) -> Dict[str, Any]:
    """Assign a raised ticket to an engineer."""
    eng_name = payload.engineer_name
    if not eng_name:
        matches = matching_engine.engineers_df[
            matching_engine.engineers_df["engineer_id"] == payload.engineer_id
        ]
        eng_name = str(matches.iloc[0]["name"]) if not matches.empty else payload.engineer_id
    try:
        tkt = ticket_registry.get_ticket(ticket_id)
        if tkt and tkt["state"] == "Detected":
            ticket_registry.raise_ticket(tkt["incident_id"], actor=payload.actor)
        return ticket_registry.assign_ticket(
            ticket_id=ticket_id,
            engineer_id=payload.engineer_id,
            engineer_name=eng_name,
            actor=payload.actor,
        )
    except KeyError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@app.post("/tickets/{ticket_id}/status", tags=["Workflow"])
def update_ticket_status_endpoint(
    ticket_id: str, payload: UpdateTicketStatusRequest
) -> Dict[str, Any]:
    """Advance a ticket's workflow state."""
    try:
        target = payload.status
        if target == "Raised":
            tkt = ticket_registry.get_ticket(ticket_id)
            if tkt is None:
                raise KeyError(f"Ticket {ticket_id} not found")
            return ticket_registry.raise_ticket(tkt["incident_id"], actor=payload.actor)
        if target == "In progress":
            return ticket_registry.start_work(ticket_id, actor=payload.actor)
        if target == "Closed":
            return ticket_registry.close_ticket(
                ticket_id=ticket_id,
                outcome=payload.outcome or "success",
                resolution_minutes=payload.resolution_minutes or 60.0,
                fix_id=payload.fix_id,
                notes=payload.notes,
                actor=payload.actor,
            )
        raise ValueError(f"Unsupported target status: {target}")
    except KeyError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@app.post("/tickets/{ticket_id}/close", tags=["Learning Loop"])
def close_ticket(
    ticket_id: str, payload: CloseTicketRequest
) -> Dict[str, Any]:
    """Close an incident ticket, trigger learning loop, update engineer stats and knowledge base."""
    try:
        result = matching_engine.close_ticket(
            ticket_id=ticket_id,
            outcome=payload.outcome,
            resolution_minutes=payload.resolution_minutes,
            fix_id=payload.fix_id,
            engineer_id=payload.engineer_id,
        )

        # If outcome is success, also append to knowledge base index
        if payload.outcome.lower() == "success":
            tkt_row = matching_engine.tickets_history[
                matching_engine.tickets_history["ticket_id"] == ticket_id
            ].iloc[-1]
            knowledge_hub.add_ticket_to_index(tkt_row.to_dict())

        return result
    except KeyError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(e)
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)
        )


@app.get("/cells", tags=["Topology"])
def list_cells() -> List[Dict[str, Any]]:
    """List all 84 telecom cells with site, band, azimuth, tilt, and open incident status."""
    cells = data_loader.cells.copy()
    live_inc = priority_engine.get_ranked_incidents(status="live")

    # Map current active incident to cell
    open_map = {}
    for _, inc in live_inc.iterrows():
        cid = str(inc["cell_id"])
        open_map[cid] = {
            "incident_id": str(inc["incident_id"]),
            "priority_score": float(inc["computed_priority_score"]),
            "priority_label": str(inc["computed_priority_label"]),
            "issue_type": str(inc["issue_type"]),
        }

    records = []
    for _, row in cells.iterrows():
        cid = str(row["cell_id"])
        c_dict = row.to_dict()
        c_dict["active_incident"] = open_map.get(cid, None)
        records.append(c_dict)

    return records


@app.get("/cells/{cell_id}/kpis", tags=["Topology"])
def get_cell_kpis(
    cell_id: str,
    limit: int = Query(100, ge=1, le=1000),
) -> List[Dict[str, Any]]:
    """Retrieve hourly KPI series for a specific cell."""
    kpi_df = data_loader.kpi_hourly
    cell_kpis = kpi_df[kpi_df["cell_id"] == cell_id]
    if cell_kpis.empty:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Cell '{cell_id}' not found.",
        )

    out = cell_kpis.sort_values(by="timestamp", ascending=False).head(limit)
    out_dict = out.copy()
    out_dict["timestamp"] = out_dict["timestamp"].astype(str)
    return out_dict.to_dict(orient="records")


@app.post("/optimisation/apply", tags=["Proactive Optimisation"])
def apply_optimisation_action(
    payload: ApplyOptimisationRequest,
) -> Dict[str, Any]:
    """Simulate applying proactive parameter change and record an audit log entry."""
    return optimise_engine.apply_optimisation(
        cell_id=payload.cell_id,
        fix_id=payload.fix_id,
        parameter_change=payload.parameter_change,
        approved_by=payload.approved_by,
        ticket_id=payload.source_ticket_id,
    )


@app.get("/optimisation/audit-log", tags=["Proactive Optimisation"])
def get_optimisation_audit_log() -> List[Dict[str, Any]]:
    """Retrieve full audit log of simulated proactive changes."""
    return optimise_engine.get_audit_log()


@app.get("/optimisation/{ticket_id}", tags=["Proactive Optimisation"])
def get_proactive_optimisation(
    ticket_id: str,
    horizon_days: float = Query(7.0, ge=1.0, le=30.0),
) -> List[Dict[str, Any]]:
    """Recommend proactive parameter tuning across vulnerable cells similar to the solved ticket."""
    try:
        return optimise_engine.recommend_optimisations(
            ticket_id, horizon_days=horizon_days, top_k=3
        )
    except KeyError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=str(e)
        )


@app.get("/tickets/search", tags=["Knowledge Hub (Copilot)"])
def search_tickets(
    q: str = Query(..., min_length=2, description="Search query string"),
    top_k: int = Query(5, ge=1, le=20),
) -> List[Dict[str, Any]]:
    """Free-text search over knowledge base tickets."""
    return knowledge_hub.free_text_search(q, top_k=top_k)
