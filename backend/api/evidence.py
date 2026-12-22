from fastapi import APIRouter, Query
from database.connection import get_db, rows_to_dicts
from database.models import jload

router = APIRouter(prefix="/api/evidence", tags=["evidence"])


@router.get("")
def list_evidence(
    application_id: str | None = Query(default=None),
    incident_id: str | None = Query(default=None),
    verification_status: str | None = Query(default=None),
):
    clauses = []
    params: list = []
    if application_id:
        clauses.append("application_id = ?")
        params.append(application_id)
    if incident_id:
        clauses.append("incident_id = ?")
        params.append(incident_id)
    if verification_status:
        clauses.append("verification_status = ?")
        params.append(verification_status)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with get_db() as conn:
        raw_rows = rows_to_dicts(conn.execute(f"SELECT * FROM evidence_records {where} ORDER BY created_at DESC", params).fetchall())
        latest_sessions = {
            r["incident_id"]: r["id"]
            for r in conn.execute(
                """SELECT s.incident_id, s.id
                   FROM investigation_sessions s
                   INNER JOIN (
                       SELECT incident_id, MAX(started_at) AS max_started
                       FROM investigation_sessions
                       GROUP BY incident_id
                   ) latest
                   ON s.incident_id = latest.incident_id AND s.started_at = latest.max_started"""
            ).fetchall()
        }
        ver_row = conn.execute(
            "SELECT * FROM verification_results WHERE incident_id = ? ORDER BY verified_at DESC LIMIT 1",
            (incident_id,),
        ).fetchone() if incident_id else conn.execute("SELECT * FROM verification_results ORDER BY verified_at DESC LIMIT 1").fetchone()

    # Keep only initial detection evidence + latest session evidence per incident, deduplicated
    seen_keys: set[tuple] = set()
    rows = []
    for r in raw_rows:
        inc_id = r.get("incident_id")
        sess_id = r.get("session_id")
        latest_sess = latest_sessions.get(inc_id)
        if sess_id and latest_sess and sess_id != latest_sess:
            continue
        key = (
            inc_id,
            (r.get("description") or "").strip().lower(),
            (r.get("component") or "").strip().lower(),
            (r.get("file_path") or "").strip().lower(),
            r.get("line_number"),
        )
        if key in seen_keys:
            continue
        seen_keys.add(key)
        r["is_demo"] = bool(r.get("is_demo"))
        rows.append(r)

    verification = None
    if ver_row:
        verification = dict(ver_row)
        verification["confidence_breakdown"] = jload(verification.pop("confidence_breakdown_json", "{}"), {})
        verification["verified_claims"] = jload(verification.pop("verified_claims_json", "[]"), [])
        verification["conflicting_evidence"] = jload(verification.pop("conflicting_evidence_json", "[]"), [])
        verification["missing_evidence"] = jload(verification.pop("missing_evidence_json", "[]"), [])
        verification["recommendation_checks"] = jload(verification.pop("recommendation_checks_json", "[]"), [])

    counts = {
        "total": len(rows),
        "verified": sum(1 for r in rows if r["verification_status"] == "verified"),
        "partially_verified": sum(1 for r in rows if r["verification_status"] == "partially_verified"),
        "unverified": sum(1 for r in rows if r["verification_status"] == "unverified"),
        "conflicting": sum(1 for r in rows if r["verification_status"] == "conflicting"),
        "insufficient_evidence": sum(1 for r in rows if r["verification_status"] == "insufficient_evidence"),
    }
    return {"evidence": rows, "counts": counts, "verification": verification}
