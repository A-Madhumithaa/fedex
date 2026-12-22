from fastapi import APIRouter, Query
from agents.supervisor import get_agent_catalog
from database.connection import get_db, rows_to_dicts
from services.bundle_loader import get_full_incident_bundle

router = APIRouter(prefix="/api/agents", tags=["agents"])


@router.get("/catalog")
def agent_catalog():
    return {"agents": get_agent_catalog()}


@router.get("/orchestration")
def get_orchestration_state(incident_id: str | None = Query(default=None)):
    catalog = get_agent_catalog()
    if not incident_id:
        with get_db() as conn:
            latest = conn.execute("SELECT incident_id FROM investigation_sessions ORDER BY started_at DESC LIMIT 1").fetchone()
            incident_id = latest["incident_id"] if latest else None
    if not incident_id:
        return {"incident": None, "session": None, "catalog": catalog, "tasks": [], "findings": []}

    bundle = get_full_incident_bundle(incident_id)
    if not bundle:
        return {"incident": None, "session": None, "catalog": catalog, "tasks": [], "findings": []}

    return {
        "incident": bundle["incident"],
        "application": bundle["application"],
        "session": bundle["session"],
        "catalog": catalog,
        "tasks": bundle["agent_tasks"],
        "findings": bundle["agent_findings"],
        "evidence": bundle["evidence"],
    }


@router.get("/history")
def list_agent_activity(limit: int = 40):
    with get_db() as conn:
        rows = rows_to_dicts(conn.execute("SELECT * FROM agent_tasks ORDER BY started_at DESC LIMIT ?", (limit,)).fetchall())
    return {"tasks": rows}
