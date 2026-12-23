from fastapi import APIRouter, HTTPException, Query
from agents.supervisor import run_investigation
from database.connection import get_db, row_to_dict, rows_to_dicts
from database.models import jdump, utc_now
from schemas.agent import InvestigateRequest
from schemas.incident import IncidentApprovalRequest, IncidentCreateRequest, IncidentStatusUpdateRequest
from security.audit import log_audit_event
from services.bundle_loader import get_full_incident_bundle, hydrate_incident
from services.incident_detector import create_incident

router = APIRouter(prefix="/api/incidents", tags=["incidents"])


@router.get("")
def list_incidents(
    application_id: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    category: str | None = Query(default=None),
    status: str | None = Query(default=None),
    search: str | None = Query(default=None),
):
    clauses = []
    params: list = []
    if application_id:
        clauses.append("application_id = ?")
        params.append(application_id)
    if severity:
        clauses.append("severity = ?")
        params.append(severity.lower())
    if category:
        clauses.append("category = ?")
        params.append(category)
    if status:
        clauses.append("status = ?")
        params.append(status.lower())
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with get_db() as conn:
        rows = rows_to_dicts(conn.execute(f"SELECT * FROM incidents {where} ORDER BY detected_at DESC", params).fetchall())
        apps_map = {r["id"]: r["name"] for r in conn.execute("SELECT id, name FROM applications").fetchall()}
    items = []
    q = (search or "").strip().lower()
    for r in rows:
        inc = hydrate_incident(r)
        inc["application_name"] = apps_map.get(inc["application_id"], inc["application_id"])
        if q and q not in f"{inc['id']} {inc['title']} {inc['description']} {inc['affected_component']} {inc['category']}".lower():
            continue
        items.append(inc)
    return {"incidents": items, "total": len(items)}


@router.post("")
def create_new_incident(body: IncidentCreateRequest):
    with get_db() as conn:
        app = row_to_dict(conn.execute("SELECT id, is_demo FROM applications WHERE id = ?", (body.application_id,)).fetchone())
    if not app:
        raise HTTPException(status_code=404, detail="Application not found.")
    inc = create_incident(
        application_id=body.application_id,
        title=body.title,
        description=body.description,
        plain_explanation=body.plain_explanation,
        category=body.category,
        severity=body.severity,
        affected_component=body.affected_component,
        detection_source=body.detection_source,
        finding_type=body.finding_type,
        initial_evidence=body.initial_evidence,
        is_demo=bool(app["is_demo"]),
    )
    return {"incident": inc}


@router.get("/{incident_id}")
def get_incident_details(incident_id: str):
    bundle = get_full_incident_bundle(incident_id)
    if not bundle:
        raise HTTPException(status_code=404, detail="Incident not found.")
    return bundle


@router.patch("/{incident_id}/status")
def update_incident_status(incident_id: str, body: IncidentStatusUpdateRequest):
    with get_db() as conn:
        row = row_to_dict(conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone())
        if not row:
            raise HTTPException(status_code=404, detail="Incident not found.")
        inc = hydrate_incident(row)
        tl = list(inc["timeline"])
        now = utc_now()
        tl.append({
            "timestamp": now,
            "stage": "status_change",
            "title": f"Status updated to {body.status.upper()}",
            "detail": body.note or f"Changed from {inc['status']} to {body.status} by operator.",
            "actor": "Human Reviewer",
        })
        conn.execute(
            "UPDATE incidents SET status = ?, timeline_json = ?, updated_at = ? WHERE id = ?",
            (body.status, jdump(tl), now, incident_id),
        )
    return {"incident_id": incident_id, "status": body.status}


@router.post("/{incident_id}/investigate")
async def trigger_investigation(incident_id: str, body: InvestigateRequest | None = None):
    try:
        res = await run_investigation(incident_id, focus_note=(body.focus_note if body else ""), actor="analyst")
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return res


@router.get("/{incident_id}/agents")
def get_incident_agents(incident_id: str):
    bundle = get_full_incident_bundle(incident_id)
    if not bundle:
        raise HTTPException(status_code=404, detail="Incident not found.")
    return {
        "incident_id": incident_id,
        "session": bundle["session"],
        "tasks": bundle["agent_tasks"],
        "findings": bundle["agent_findings"],
    }


@router.get("/{incident_id}/evidence")
def get_incident_evidence(incident_id: str):
    bundle = get_full_incident_bundle(incident_id)
    if not bundle:
        raise HTTPException(status_code=404, detail="Incident not found.")
    return {
        "incident_id": incident_id,
        "evidence": bundle["evidence"],
        "verification": bundle["verification"],
    }


@router.get("/{incident_id}/root-cause")
def get_incident_root_cause(incident_id: str):
    bundle = get_full_incident_bundle(incident_id)
    if not bundle:
        raise HTTPException(status_code=404, detail="Incident not found.")
    return {
        "incident_id": incident_id,
        "hypotheses": bundle["hypotheses"],
        "primary_causal_chain": bundle["hypotheses"][0]["causal_chain"] if bundle["hypotheses"] else [],
    }


@router.get("/{incident_id}/recommendations")
def get_incident_recommendations(incident_id: str):
    bundle = get_full_incident_bundle(incident_id)
    if not bundle:
        raise HTTPException(status_code=404, detail="Incident not found.")
    return {
        "incident_id": incident_id,
        "recommendations": bundle["recommendations"],
    }


@router.post("/{incident_id}/verify")
def rerun_verification(incident_id: str):
    bundle = get_full_incident_bundle(incident_id)
    if not bundle:
        raise HTTPException(status_code=404, detail="Incident not found.")
    from services.verification_service import verify_investigation

    ver = verify_investigation(
        bundle["incident"],
        bundle["application"],
        bundle["evidence"],
        bundle["agent_findings"],
        bundle["hypotheses"],
        bundle["recommendations"],
    )
    now = utc_now()
    with get_db() as conn:
        conn.execute(
            """INSERT INTO verification_results
               (id, session_id, incident_id, application_id, overall_status, confidence_score,
                confidence_breakdown_json, verified_claims_json, conflicting_evidence_json,
                missing_evidence_json, recommendation_checks_json, verified_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                ver["id"],
                bundle["session"]["id"] if bundle["session"] else None,
                incident_id,
                bundle["application"]["id"],
                ver["overall_status"],
                ver["confidence_score"],
                jdump(ver["confidence_breakdown"]),
                jdump(ver["verified_claims"]),
                jdump(ver["conflicting_evidence"]),
                jdump(ver["missing_evidence"]),
                jdump(ver["recommendation_checks"]),
                now,
            ),
        )
        conn.execute(
            "UPDATE incidents SET confidence_score = ?, triage_verdict = ?, triage_reason = ?, updated_at = ? WHERE id = ?",
            (ver["confidence_score"], ver.get("triage_verdict", "likely_real"), ver.get("triage_reason", ""), now, incident_id),
        )
    return {"verification": ver}


@router.post("/{incident_id}/approval")
def decide_approval_package(incident_id: str, body: IncidentApprovalRequest):
    """Records an explicit human decision (approved / rejected / sent_back) on an evidence-backed approval package."""
    with get_db() as conn:
        row = row_to_dict(conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone())
        if not row:
            raise HTTPException(status_code=404, detail="Incident not found.")
        inc = hydrate_incident(row)
        now = utc_now()
        tl = list(inc["timeline"])
        decision_label = {
            "approved": "Approval Package APPROVED",
            "rejected": "Approval Package REJECTED",
            "sent_back": "Approval Package SENT BACK for More Evidence",
        }[body.decision]
        detail_msg = body.note.strip() or f"Decision recorded as '{body.decision}' by {body.reviewer}. No automated code changes were executed by NEXORA."
        tl.append({
            "timestamp": now,
            "stage": f"approval_{body.decision}",
            "title": decision_label,
            "detail": detail_msg,
            "actor": body.reviewer,
        })
        new_status = inc["status"]
        if body.decision == "sent_back":
            new_status = "investigating"
        elif body.decision == "rejected":
            new_status = "closed"

        conn.execute(
            """UPDATE incidents
               SET approval_status = ?, approval_reviewer = ?, approval_note = ?, approval_decided_at = ?,
                   status = ?, timeline_json = ?, updated_at = ?
               WHERE id = ?""",
            (body.decision, body.reviewer, body.note.strip(), now, new_status, jdump(tl), now, incident_id),
        )

    log_audit_event(
        actor=body.reviewer,
        action=f"approval_decision:{body.decision}",
        resource_type="incident",
        resource_id=incident_id,
        outcome="allowed",
        severity="info" if body.decision == "approved" else "medium",
        details=f"{decision_label} for {incident_id}. Note: {detail_msg}",
    )
    return {
        "incident_id": incident_id,
        "approval_status": body.decision,
        "approval_reviewer": body.reviewer,
        "approval_note": body.note.strip(),
        "approval_decided_at": now,
        "status": new_status,
        "implemented": False,
    }
