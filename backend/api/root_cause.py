from fastapi import APIRouter, Query
from database.connection import get_db
from services.bundle_loader import get_full_incident_bundle

router = APIRouter(prefix="/api/root-cause", tags=["root-cause"])


@router.get("")
def get_root_cause_overview(incident_id: str | None = Query(default=None)):
    if not incident_id:
        with get_db() as conn:
            row = conn.execute("SELECT incident_id FROM root_cause_hypotheses ORDER BY created_at DESC LIMIT 1").fetchone()
            incident_id = row["incident_id"] if row else None
    if not incident_id:
        return {"incident": None, "hypotheses": [], "recommendations": [], "evidence": []}
    bundle = get_full_incident_bundle(incident_id)
    if not bundle:
        return {"incident": None, "hypotheses": [], "recommendations": [], "evidence": []}
    return {
        "incident": bundle["incident"],
        "application": bundle["application"],
        "hypotheses": bundle["hypotheses"],
        "recommendations": bundle["recommendations"],
        "evidence": bundle["evidence"],
        "verification": bundle["verification"],
    }
