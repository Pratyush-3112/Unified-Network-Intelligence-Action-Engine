"""Smoke and integration tests for FastAPI REST API endpoints."""

import pytest
from fastapi.testclient import TestClient

from engine.api import app

client = TestClient(app)


def test_api_summary():
    """Test GET /summary endpoint."""
    response = client.get("/summary")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "operational"
    assert data["total_cells"] == 84
    assert data["open_incidents_count"] == 60
    assert "priority_breakdown" in data
    assert "total_revenue_at_risk" in data


def test_api_incidents_list_and_filters():
    """Test GET /incidents with and without query filters."""
    # All incidents
    res = client.get("/incidents")
    assert res.status_code == 200
    all_incs = res.json()
    assert len(all_incs) == 301

    # Filter by status=live
    res_live = client.get("/incidents?status=live")
    assert res_live.status_code == 200
    live_incs = res_live.json()
    assert len(live_incs) == 60

    # Filter by priority=Critical
    res_crit = client.get("/incidents?priority=Critical")
    assert res_crit.status_code == 200
    crit_incs = res_crit.json()
    assert all(i["computed_priority_label"] == "Critical" for i in crit_incs)


def test_api_incident_detail_and_explanation():
    """Test GET /incidents/{id} returns detail and score explanation."""
    res = client.get("/incidents/INC-0001")
    assert res.status_code == 200
    data = res.json()
    assert "incident" in data
    assert "priority_explanation" in data
    assert data["priority_explanation"]["incident_id"] == "INC-0001"
    assert "components" in data["priority_explanation"]

    # 404 on nonexistent incident
    res_404 = client.get("/incidents/INC-999999")
    assert res_404.status_code == 404


def test_api_incident_engineers():
    """Test GET /incidents/{id}/engineers returns top 3 engineers."""
    res = client.get("/incidents/INC-0001/engineers")
    assert res.status_code == 200
    engs = res.json()
    assert len(engs) == 3
    assert len(set(e["engineer_id"] for e in engs)) == 3


def test_api_incident_recommendation():
    """Test GET /incidents/{id}/recommendation returns Copilot advice."""
    res = client.get("/incidents/INC-0001/recommendation")
    assert res.status_code == 200
    data = res.json()
    assert "fix_id" in data
    assert "parameter_change" in data
    assert 0.0 <= data["confidence"] <= 1.0
    assert len(data["supporting_tickets"]) <= 3


def test_api_cells_and_kpis():
    """Test GET /cells and GET /cells/{id}/kpis."""
    res_cells = client.get("/cells")
    assert res_cells.status_code == 200
    cells = res_cells.json()
    assert len(cells) == 84

    res_kpis = client.get("/cells/Cell_1/kpis?limit=50")
    assert res_kpis.status_code == 200
    kpis = res_kpis.json()
    assert len(kpis) == 50
    assert "load_users" in kpis[0]


def test_api_proactive_optimisation_and_apply():
    """Test GET /optimisation/{ticket_id} and POST /optimisation/apply."""
    res = client.get("/optimisation/TKT-0001")
    assert res.status_code == 200
    recs = res.json()
    assert len(recs) <= 3
    assert len(recs) > 0

    # Apply optimisation simulation
    apply_payload = {
        "cell_id": recs[0]["cell_id"],
        "fix_id": recs[0]["fix_id"],
        "parameter_change": recs[0]["recommended_parameter_change"],
        "approved_by": "Senior_NOC_Lead",
        "source_ticket_id": "TKT-0001",
    }
    res_apply = client.post("/optimisation/apply", json=apply_payload)
    assert res_apply.status_code == 200
    applied_data = res_apply.json()
    assert applied_data["status"] == "applied_simulated"
    assert applied_data["cell_id"] == recs[0]["cell_id"]

    # Audit log check
    res_audit = client.get("/optimisation/audit-log")
    assert res_audit.status_code == 200
    log = res_audit.json()
    assert any(entry["action_id"] == applied_data["action_id"] for entry in log)


def test_api_ticket_search():
    """Test GET /tickets/search free-text query."""
    res = client.get("/tickets/search?q=interference")
    assert res.status_code == 200
    items = res.json()
    assert len(items) > 0
    assert "ticket_id" in items[0]


def test_api_close_ticket():
    """Test POST /tickets/{id}/close learning loop."""
    payload = {
        "outcome": "success",
        "resolution_minutes": 35.0,
        "fix_id": "F12",
        "engineer_id": "ENG-002",
    }
    res = client.post("/tickets/TKT-0243/close", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "closed"
    assert data["outcome"] == "success"


def test_api_workflow_endpoints():
    """Test POST /tickets, POST /tickets/{id}/assign, POST /tickets/{id}/status, and workflow_state."""
    # 1. Manual ticket creation
    res_new = client.post(
        "/tickets",
        json={
            "cell_id": "Cell_5",
            "issue_type": "congestion",
            "symptom_text": "Slow downlink speed reported",
            "users_affected": 300,
        },
    )
    assert res_new.status_code == 200
    tkt = res_new.json()
    tkt_id = tkt["ticket_id"]
    assert tkt["state"] == "Detected"

    # 2. Assign (auto-raises from Detected -> Raised -> Assigned)
    res_assign = client.post(
        f"/tickets/{tkt_id}/assign",
        json={"engineer_id": "ENG-001"},
    )
    assert res_assign.status_code == 200
    assert res_assign.json()["state"] == "Assigned"

    # 3. Advance status -> In progress -> Closed
    res_prog = client.post(f"/tickets/{tkt_id}/status", json={"status": "In progress"})
    assert res_prog.status_code == 200
    assert res_prog.json()["state"] == "In progress"

    res_closed = client.post(
        f"/tickets/{tkt_id}/status",
        json={"status": "Closed", "outcome": "success", "resolution_minutes": 40.0, "fix_id": "F09"},
    )
    assert res_closed.status_code == 200
    assert res_closed.json()["state"] == "Closed"

    # 4. GET /incidents/{id} includes workflow_state
    res_live = client.get("/incidents?status=live")
    live_id = res_live.json()[0]["incident_id"]
    res_inc = client.get(f"/incidents/{live_id}")
    assert res_inc.status_code == 200
    assert "workflow_state" in res_inc.json()
    assert res_inc.json()["workflow_state"]["state"] in ("Detected", "Raised", "Assigned", "In progress", "Closed")
