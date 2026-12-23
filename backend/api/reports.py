from pathlib import Path
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse
from database.connection import get_db, row_to_dict, rows_to_dicts
from database.models import jload
from schemas.report import ReportGenerateRequest
from security.audit import log_audit_event
from services.bundle_loader import get_full_incident_bundle
from services.report_service import generate_incident_pdf_report

router = APIRouter(tags=["reports"])


@router.get("/api/history")
def get_investigation_history(
    application_id: str | None = Query(default=None),
    status: str | None = Query(default=None),
):
    clauses = []
    params: list = []
    if application_id:
        clauses.append("application_id = ?")
        params.append(application_id)
    if status:
        clauses.append("status = ?")
        params.append(status)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with get_db() as conn:
        sessions = rows_to_dicts(conn.execute(f"SELECT * FROM investigation_sessions {where} ORDER BY started_at DESC", params).fetchall())
        apps_map = {r["id"]: r["name"] for r in conn.execute("SELECT id, name FROM applications").fetchall()}
        incs_map = {r["id"]: r["title"] for r in conn.execute("SELECT id, title FROM incidents").fetchall()}
    for s in sessions:
        s["selected_agents"] = jload(s.pop("selected_agents_json", "[]"), [])
        s["missing_information"] = jload(s.pop("missing_information_json", "[]"), [])
        s["is_demo"] = bool(s.get("is_demo"))
        s["application_name"] = apps_map.get(s["application_id"], s["application_id"])
        s["incident_title"] = incs_map.get(s["incident_id"], s["incident_id"])
    return {"sessions": sessions}


@router.get("/api/history/{session_id}/replay")
def replay_session(session_id: str):
    with get_db() as conn:
        session = row_to_dict(conn.execute("SELECT * FROM investigation_sessions WHERE id = ?", (session_id,)).fetchone())
        if not session:
            raise HTTPException(status_code=404, detail="Investigation session not found.")
    bundle = get_full_incident_bundle(session["incident_id"])
    return {
        "session_id": session_id,
        "incident": bundle["incident"] if bundle else None,
        "application": bundle["application"] if bundle else None,
        "timeline": bundle["incident"]["timeline"] if bundle else [],
        "agent_tasks": bundle["agent_tasks"] if bundle else [],
        "agent_findings": bundle["agent_findings"] if bundle else [],
        "hypotheses": bundle["hypotheses"] if bundle else [],
        "verification": bundle["verification"] if bundle else None,
    }


@router.get("/api/reports")
def list_reports(application_id: str | None = Query(default=None)):
    with get_db() as conn:
        if application_id:
            raw_rows = rows_to_dicts(conn.execute("SELECT * FROM generated_reports WHERE application_id = ? ORDER BY created_at DESC", (application_id,)).fetchall())
        else:
            raw_rows = rows_to_dicts(conn.execute("SELECT * FROM generated_reports ORDER BY created_at DESC").fetchall())
    # Keep only the latest generated report per incident so documents never repeat
    seen_incidents: set[str] = set()
    rows = []
    for r in raw_rows:
        inc_key = r.get("incident_id") or r.get("id")
        if inc_key in seen_incidents:
            continue
        seen_incidents.add(inc_key)
        r["is_demo"] = bool(r.get("is_demo"))
        r["download_url"] = f"/api/reports/{r['id']}/download"
        r.pop("file_path", None)
        rows.append(r)
    return {"reports": rows}


@router.post("/api/reports/generate")
def generate_report(body: ReportGenerateRequest):
    bundle = get_full_incident_bundle(body.incident_id)
    if not bundle:
        raise HTTPException(status_code=404, detail="Incident not found.")
    report = generate_incident_pdf_report(bundle)
    # Remove older duplicate report records/files for the same incident
    with get_db() as conn:
        old_rows = rows_to_dicts(
            conn.execute(
                "SELECT id, file_path FROM generated_reports WHERE incident_id = ? AND id != ?",
                (body.incident_id, report["id"]),
            ).fetchall()
        )
        conn.execute(
            "DELETE FROM generated_reports WHERE incident_id = ? AND id != ?",
            (body.incident_id, report["id"]),
        )
    for old in old_rows:
        try:
            p = Path(old["file_path"])
            if p.exists():
                p.unlink()
        except OSError:
            pass
    log_audit_event(
        actor="analyst",
        action="generate_pdf_report",
        resource_type="report",
        resource_id=report["id"],
        details=f"Generated downloadable PDF report for {body.incident_id}.",
    )
    return {"report": report}


@router.get("/api/reports/{report_id}/download")
def download_report(report_id: str):
    with get_db() as conn:
        row = row_to_dict(conn.execute("SELECT * FROM generated_reports WHERE id = ?", (report_id,)).fetchone())
    if not row:
        raise HTTPException(status_code=404, detail="Report not found.")
    path = Path(row["file_path"])
    if not path.exists():
        raise HTTPException(status_code=404, detail="PDF file missing on disk.")
    return FileResponse(path=str(path), media_type="application/pdf", filename=row["file_name"])
