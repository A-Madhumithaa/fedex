from pathlib import Path
import shutil
import uuid
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from config import settings
from database.connection import get_db, row_to_dict, rows_to_dicts
from database.models import jdump, utc_now
from integrations.elasticsearch import check_elasticsearch_status
from integrations.github import fetch_repo_manifest_tree, parse_github_repo, verify_github_repository
from integrations.prometheus import check_prometheus_status
from schemas.application import ApplicationConnectRequest, ConnectionVerifyRequest
from security.audit import log_audit_event
from security.permissions import enforce_read_only_action
from security.secrets import store_secret
from services.application_profiler import profile_from_files
from services.scanner_service import get_available_scanners, list_scan_history, record_scan_history, scan_uploaded_zip_with_best_engines
from services.bundle_loader import hydrate_application
from services.data_collector import build_metric_point_from_probe, collect_local_system_metrics, get_app_metrics, probe_application_url, save_metric_point
from services.incident_detector import create_incidents_from_static_findings, detect_anomalies_from_metrics

router = APIRouter(prefix="/api/applications", tags=["applications"])


def _next_app_id() -> str:
    with get_db() as conn:
        cnt = conn.execute("SELECT COUNT(*) as cnt FROM applications").fetchone()["cnt"]
    num = cnt + 1
    candidate = f"APP-{num:03d}"
    with get_db() as conn:
        if conn.execute("SELECT 1 FROM applications WHERE id = ?", (candidate,)).fetchone():
            return f"APP-{uuid.uuid4().hex[:4].upper()}"
    return candidate


@router.get("")
def list_applications():
    with get_db() as conn:
        rows = rows_to_dicts(conn.execute("SELECT * FROM applications ORDER BY is_demo ASC, created_at ASC").fetchall())
        result = []
        for r in rows:
            app = hydrate_application(r)
            active = conn.execute(
                "SELECT COUNT(*) as cnt FROM incidents WHERE application_id = ? AND status IN ('open', 'investigating')",
                (app["id"],),
            ).fetchone()["cnt"]
            conns = rows_to_dicts(conn.execute("SELECT id, connection_type, status, permission_scope, target_url, repository_ref, last_verified_at FROM application_connections WHERE application_id = ?", (app["id"],)).fetchall())
            app["active_incidents"] = active
            app["connections"] = conns
            result.append(app)
    return {"applications": result}


@router.get("/{application_id}")
def get_application(application_id: str):
    with get_db() as conn:
        row = row_to_dict(conn.execute("SELECT * FROM applications WHERE id = ?", (application_id,)).fetchone())
        if not row:
            raise HTTPException(status_code=404, detail="Application not found.")
        app = hydrate_application(row)
        app["connections"] = rows_to_dicts(
            conn.execute(
                "SELECT id, connection_type, target_url, repository_ref, branch, auth_configured, permission_scope, status, status_message, last_verified_at, created_at FROM application_connections WHERE application_id = ?",
                (application_id,),
            ).fetchall()
        )
        app["components"] = rows_to_dicts(
            conn.execute("SELECT * FROM application_components WHERE application_id = ?", (application_id,)).fetchall()
        )
        app["monitoring_sources"] = rows_to_dicts(
            conn.execute("SELECT id, source_type, name, endpoint_url, status, is_demo, read_only, last_heartbeat_at FROM monitoring_sources WHERE application_id = ?", (application_id,)).fetchall()
        )
        app["active_incidents"] = conn.execute(
            "SELECT COUNT(*) as cnt FROM incidents WHERE application_id = ? AND status IN ('open', 'investigating')",
            (application_id,),
        ).fetchone()["cnt"]
    return {"application": app}


@router.get("/scanners/status")
def scanners_status():
    return {"scanners": get_available_scanners(), "read_only": True}


@router.get("/{application_id}/scans")
def get_application_scans(application_id: str, limit: int = 25):
    return {"application_id": application_id, "scans": list_scan_history(application_id=application_id, limit=limit)}


@router.post("/verify-connection")
async def verify_connection(body: ConnectionVerifyRequest):
    if body.connection_type == "github":
        return await verify_github_repository(body.repository_ref, branch=body.branch, token=body.token or None)
    if body.connection_type == "url":
        probe = await probe_application_url(body.target_url)
        return {
            "verified": probe["reachable"],
            "status": "connected" if probe["reachable"] else "unreachable",
            "message": probe["message"],
            "latency_ms": probe["latency_ms"],
            "status_code": probe["status_code"],
            "read_only": True,
        }
    if body.connection_type == "monitoring":
        prov = (body.monitoring_provider or "prometheus").lower()
        if prov == "elasticsearch":
            res = await check_elasticsearch_status(body.target_url, body.token or None)
        else:
            res = await check_prometheus_status(body.target_url)
        return {
            "verified": res["connected"],
            "status": res["status"],
            "message": res["message"],
            "read_only": True,
        }
    return {
        "verified": True,
        "status": "ready_for_upload",
        "message": "ZIP upload mode selected. Files will be inspected read-only without executing code.",
        "read_only": True,
    }


@router.post("/connect")
async def connect_application(body: ApplicationConnectRequest):
    app_id = _next_app_id()
    now = utc_now()
    secret_ref = None
    if body.token:
        sec = store_secret(
            name=f"{body.name} ({body.connection_type})",
            provider=body.monitoring_provider or body.connection_type,
            plaintext=body.token,
            permission_scope="READ_ONLY",
        )
        secret_ref = sec["id"]

    conn_status = "pending"
    status_message = "Connection registered; awaiting verification."
    profile = {
        "primary_language": "Unknown",
        "framework": "Unknown",
        "frontend_tech": "Not detected",
        "backend_tech": "Not detected",
        "package_manager": "Not detected",
        "database_integrations": [],
        "dependencies": [],
        "api_specs": [],
        "project_structure": [],
        "components": [],
        "static_findings": [],
    }
    monitoring_available = False
    health_score = 100.0
    health_status = "unknown"
    pending_metric_points: list[dict] = []

    if body.connection_type == "github":
        ver = await verify_github_repository(body.repository_ref, body.branch, body.token or None)
        conn_status = ver["status"]
        status_message = ver["message"]
        if ver["verified"]:
            parsed = parse_github_repo(body.repository_ref)
            if parsed:
                tree = await fetch_repo_manifest_tree(parsed[0], parsed[1], ver.get("default_branch", body.branch), body.token or None)
                profile = profile_from_files(tree["paths"], tree["files"], app_name=body.name)
                if profile["primary_language"] == "Unknown" and ver.get("language"):
                    profile["primary_language"] = ver["language"]
            health_status = "healthy"
            critical_or_high = sum(1 for f in profile.get("static_findings", []) if f["severity"] in ("critical", "high"))
            if critical_or_high > 0:
                health_score = round(max(42.0, 98.0 - critical_or_high * 8.0), 1)
                health_status = "healthy" if health_score >= 85 else ("warning" if health_score >= 65 else "degraded")
        else:
            health_status = "unavailable"

    elif body.connection_type == "url":
        probe = await probe_application_url(body.target_url)
        conn_status = "connected" if probe["reachable"] else "unreachable"
        status_message = probe["message"]
        monitoring_available = probe["reachable"]
        health_status = "healthy" if probe["reachable"] else "unavailable"
        health_score = 96.0 if probe["reachable"] and (probe["latency_ms"] or 0) < 500 else (72.0 if probe["reachable"] else 0.0)
        if probe["reachable"]:
            from datetime import datetime, timezone
            hist = probe.get("telemetry_history") or []
            for h in hist[:-1]:
                raw_ts = str(h.get("timestamp") or "").strip()
                try:
                    h_ts = datetime.fromisoformat(raw_ts.replace("Z", "+00:00")).astimezone(timezone.utc).isoformat() if raw_ts else now
                except Exception:
                    h_ts = now
                h_pt = {
                    "application_id": app_id,
                    "timestamp": h_ts,
                    "cpu_percent": h.get("cpu_percent"),
                    "memory_percent": h.get("memory_percent"),
                    "disk_percent": h.get("disk_percent"),
                    "network_mbps": h.get("network_mbps"),
                    "api_latency_ms": h.get("api_latency_ms"),
                    "error_rate_percent": h.get("error_rate_percent"),
                    "availability_percent": h.get("availability_percent"),
                    "is_demo": False,
                    "anomaly_flag": 1 if (
                        (h.get("cpu_percent") or 0) >= 85
                        or (h.get("memory_percent") or 0) >= 85
                        or (h.get("api_latency_ms") or 0) >= 500
                        or (h.get("error_rate_percent") or 0) >= 5
                    ) else 0,
                    "source_label": "real_http_telemetry",
                }
                pending_metric_points.append(h_pt)
            point = build_metric_point_from_probe(app_id, now, probe, body.target_url)
            pending_metric_points.append(point)
            rt = probe.get("runtime_info") or {}
            sb = probe.get("source_bundle")
            if sb:
                profile = profile_from_files(sb["paths"], sb["files"], app_name=body.name)
            if rt.get("language") and profile.get("primary_language") == "Unknown":
                profile["primary_language"] = rt["language"]
            if rt.get("framework") and profile.get("framework") == "Unknown":
                profile["framework"] = rt["framework"]
            if rt.get("frontend_tech") and profile.get("frontend_tech") == "Not detected":
                profile["frontend_tech"] = rt["frontend_tech"]
            if rt.get("backend_tech") and profile.get("backend_tech") == "Not detected":
                profile["backend_tech"] = rt["backend_tech"]
            if rt.get("package_manager") and profile.get("package_manager") == "Not detected":
                profile["package_manager"] = rt["package_manager"]
            penalties = 0.0
            if (point.get("cpu_percent") or 0) >= 85:
                penalties += 15.0
            if (point.get("memory_percent") or 0) >= 85:
                penalties += 12.0
            if (point.get("api_latency_ms") or 0) >= 500:
                penalties += 18.0
            if (point.get("error_rate_percent") or 0) >= 5:
                penalties += 20.0
            critical_or_high = sum(1 for f in profile.get("static_findings", []) if f["severity"] in ("critical", "high"))
            penalties += min(32.0, critical_or_high * 8.0)
            health_score = round(max(40.0, 98.0 - penalties), 1)
            health_status = "healthy" if health_score >= 85 else ("warning" if health_score >= 65 else "degraded")

    elif body.connection_type == "monitoring":
        prov = (body.monitoring_provider or "prometheus").lower()
        check = await check_elasticsearch_status(body.target_url, body.token or None) if prov == "elasticsearch" else await check_prometheus_status(body.target_url)
        conn_status = check["status"]
        status_message = check["message"]
        monitoring_available = check["connected"]
        health_status = "healthy" if check["connected"] else "unavailable"

    with get_db() as conn:
        conn.execute(
            """INSERT INTO applications
               (id, name, description, status, health_score, health_status, environment, is_demo,
                primary_language, framework, frontend_tech, backend_tech, package_manager,
                database_integrations_json, dependencies_json, api_specs_json, project_structure_json,
                monitoring_available, analysis_types_json, read_only_verified, last_scan_at, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?)""",
            (
                app_id, body.name, body.description, conn_status, health_score, health_status, body.environment,
                profile["primary_language"], profile["framework"], profile["frontend_tech"], profile["backend_tech"],
                profile["package_manager"], jdump(profile["database_integrations"]), jdump(profile["dependencies"]),
                jdump(profile["api_specs"]), jdump(profile["project_structure"]), int(monitoring_available),
                jdump(body.analysis_types), now, now, now,
            ),
        )
        conn.execute(
            """INSERT INTO application_connections
               (id, application_id, connection_type, target_url, repository_ref, branch,
                auth_configured, secret_ref_id, permission_scope, status, status_message, last_verified_at, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'READ_ONLY', ?, ?, ?, ?)""",
            (
                f"CON-{uuid.uuid4().hex[:8].upper()}", app_id, body.connection_type, body.target_url,
                body.repository_ref, body.branch, int(bool(body.token)), secret_ref, conn_status, status_message,
                now if conn_status == "connected" else None, now,
            ),
        )
        for comp in profile["components"]:
            conn.execute(
                """INSERT INTO application_components
                   (id, application_id, name, component_type, technology, status, file_path, metadata_json, created_at)
                   VALUES (?, ?, ?, ?, ?, 'healthy', ?, '{}', ?)""",
                (f"CMP-{uuid.uuid4().hex[:8].upper()}", app_id, comp["name"], comp["component_type"], comp["technology"], comp.get("file_path", ""), now),
            )

    for mp in pending_metric_points:
        save_metric_point(mp)

    created_incidents, deduped_count = create_incidents_from_static_findings(app_id, profile["static_findings"], max_create=20)
    record_scan_history(
        application_id=app_id,
        scan_type=f"connect_{body.connection_type}",
        scanner_engine="nexora_builtin_static" if profile.get("static_findings") else body.connection_type,
        files_indexed=profile.get("files_indexed", 0),
        findings_count=len(profile.get("static_findings", [])),
        new_incidents_count=len(created_incidents),
        deduplicated_count=deduped_count,
        summary=status_message,
        status="completed" if conn_status == "connected" else conn_status,
        is_demo=False,
    )
    log_audit_event(
        actor="analyst",
        action=f"connect_application:{body.connection_type}",
        resource_type="application",
        resource_id=app_id,
        details=f"Connected '{body.name}' ({app_id}) in READ-ONLY mode. Status: {conn_status}. Static findings: {len(profile['static_findings'])}, deduped: {deduped_count}.",
    )
    return {
        "application_id": app_id,
        "status": conn_status,
        "status_message": status_message,
        "profile": profile,
        "created_incidents": created_incidents,
        "deduplicated_count": deduped_count,
        "read_only": True,
    }


@router.post("/upload-zip")
async def upload_project_zip(
    name: str = Form(...),
    description: str = Form(""),
    environment: str = Form("staging"),
    file: UploadFile = File(...),
):
    if not file.filename or not file.filename.lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="Only .zip project archives are supported.")
    app_id = _next_app_id()
    dest = settings.UPLOAD_DIR / f"{app_id}_{uuid.uuid4().hex[:6]}.zip"
    with dest.open("wb") as out:
        shutil.copyfileobj(file.file, out)

    try:
        profile, engines_used = scan_uploaded_zip_with_best_engines(dest, app_name=name)
    except Exception as exc:
        dest.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=f"ZIP validation/scan rejected: {exc}")

    now = utc_now()
    critical_or_high = sum(1 for f in profile["static_findings"] if f["severity"] in ("critical", "high"))
    health_score = round(max(42.0, 98.0 - critical_or_high * 8.0), 1)
    health_status = "healthy" if health_score >= 85 else ("warning" if health_score >= 65 else "degraded")

    with get_db() as conn:
        conn.execute(
            """INSERT INTO applications
               (id, name, description, status, health_score, health_status, environment, is_demo,
                primary_language, framework, frontend_tech, backend_tech, package_manager,
                database_integrations_json, dependencies_json, api_specs_json, project_structure_json,
                monitoring_available, analysis_types_json, read_only_verified, last_scan_at, created_at, updated_at)
               VALUES (?, ?, ?, 'connected', ?, ?, ?, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, 1, ?, ?, ?)""",
            (
                app_id, name, description or f"Uploaded archive: {file.filename}", health_score, health_status,
                environment, profile["primary_language"], profile["framework"], profile["frontend_tech"],
                profile["backend_tech"], profile["package_manager"], jdump(profile["database_integrations"]),
                jdump(profile["dependencies"]), jdump(profile["api_specs"]), jdump(profile["project_structure"]),
                jdump(["source_code"]), now, now, now,
            ),
        )
        conn.execute(
            """INSERT INTO application_connections
               (id, application_id, connection_type, target_url, repository_ref, branch,
                auth_configured, permission_scope, status, status_message, last_verified_at, created_at)
               VALUES (?, ?, 'upload', '', ?, '', 0, 'READ_ONLY', 'connected', ?, ?, ?)""",
            (f"CON-{uuid.uuid4().hex[:8].upper()}", app_id, file.filename, f"Read-only scan completed on {profile['files_indexed']} indexed file(s).", now, now),
        )
        for comp in profile["components"]:
            conn.execute(
                """INSERT INTO application_components
                   (id, application_id, name, component_type, technology, status, file_path, metadata_json, created_at)
                   VALUES (?, ?, ?, ?, ?, 'healthy', ?, '{}', ?)""",
                (f"CMP-{uuid.uuid4().hex[:8].upper()}", app_id, comp["name"], comp["component_type"], comp["technology"], comp.get("file_path", ""), now),
            )

    created_incidents, deduped_count = create_incidents_from_static_findings(app_id, profile["static_findings"], max_create=20)
    engine_label = ", ".join(engines_used)
    scan_rec = record_scan_history(
        application_id=app_id,
        scan_type="zip_static_scan",
        scanner_engine=engine_label,
        files_indexed=profile["files_indexed"],
        findings_count=len(profile["static_findings"]),
        new_incidents_count=len(created_incidents),
        deduplicated_count=deduped_count,
        summary=f"Read-only scan of '{file.filename}' ({profile['files_indexed']} file(s)) via {engine_label}.",
        is_demo=False,
    )
    log_audit_event(
        actor="analyst",
        action="upload_zip_scan",
        resource_type="application",
        resource_id=app_id,
        details=f"Read-only ZIP scan on '{file.filename}' ({profile['files_indexed']} files, {len(profile['static_findings'])} findings, engines: {engine_label}).",
    )
    return {
        "application_id": app_id,
        "status": "connected",
        "profile": profile,
        "engines_used": engines_used,
        "scan_record": scan_rec,
        "created_incidents": created_incidents,
        "deduplicated_count": deduped_count,
        "read_only": True,
    }


@router.post("/{application_id}/profile")
async def reprofile_application(application_id: str):
    with get_db() as conn:
        row = row_to_dict(conn.execute("SELECT * FROM applications WHERE id = ?", (application_id,)).fetchone())
    if not row:
        raise HTTPException(status_code=404, detail="Application not found.")
    return {"application": hydrate_application(row), "message": "Profile reflects latest verified manifests and metadata."}


@router.post("/{application_id}/scan")
async def start_authorized_scan(application_id: str):
    with get_db() as conn:
        app_row = row_to_dict(conn.execute("SELECT * FROM applications WHERE id = ?", (application_id,)).fetchone())
        if not app_row:
            raise HTTPException(status_code=404, detail="Application not found.")
        conns = rows_to_dicts(conn.execute("SELECT * FROM application_connections WHERE application_id = ?", (application_id,)).fetchall())

    app = hydrate_application(app_row)
    now = utc_now()
    created_incidents: list[dict] = []
    scan_note = "Read-only scan completed."

    if app["is_demo"]:
        metrics = get_app_metrics(application_id, limit=1)
        if metrics:
            created_incidents = []  # Avoid duplicating existing demo incidents on every click
        scan_note = "Health scan completed and refreshed timestamp."
    else:
        url_conn = next((c for c in conns if c["connection_type"] == "url" and c.get("target_url")), None)
        if url_conn:
            probe = await probe_application_url(url_conn["target_url"])
            point = build_metric_point_from_probe(application_id, now, probe, url_conn["target_url"])
            save_metric_point(point)
            created_incidents = detect_anomalies_from_metrics(application_id, point, is_demo=False)
            scan_note = probe["message"]
            if probe.get("telemetry"):
                scan_note += f" Captured {len(probe['telemetry'])} live telemetry metric(s)."
            # Refresh app status, monitoring availability, health score & runtime metadata honestly
            if probe["reachable"]:
                sb = probe.get("source_bundle")
                prof = profile_from_files(sb["paths"], sb["files"], app_name=app["name"]) if sb else None
                penalties = 0.0
                if (point.get("cpu_percent") or 0) >= 85:
                    penalties += 15.0
                if (point.get("memory_percent") or 0) >= 85:
                    penalties += 12.0
                if (point.get("api_latency_ms") or 0) >= 500:
                    penalties += 18.0
                if (point.get("error_rate_percent") or 0) >= 5:
                    penalties += 20.0
                if prof:
                    static_created, _static_deduped = create_incidents_from_static_findings(application_id, prof["static_findings"], max_create=20)
                    created_incidents.extend(static_created)
                    critical_or_high = sum(1 for f in prof.get("static_findings", []) if f["severity"] in ("critical", "high"))
                    penalties += min(32.0, critical_or_high * 8.0)
                    scan_note += f" Indexed {len(prof['dependencies'])} dependencies & {len(prof['static_findings'])} static finding(s)."
                new_score = round(max(40.0, 98.0 - penalties), 1)
                new_hstat = "healthy" if new_score >= 85 else ("warning" if new_score >= 65 else "degraded")
                rt = probe.get("runtime_info") or {}
                with get_db() as conn:
                    if prof:
                        conn.execute(
                            """UPDATE applications
                               SET status = 'connected', monitoring_available = 1, health_score = ?, health_status = ?,
                                   primary_language = ?, framework = ?, frontend_tech = ?, backend_tech = ?,
                                   package_manager = ?, database_integrations_json = ?, dependencies_json = ?,
                                   api_specs_json = ?, project_structure_json = ?, analysis_types_json = ?, updated_at = ?
                               WHERE id = ?""",
                            (
                                new_score, new_hstat, prof["primary_language"], prof["framework"], prof["frontend_tech"],
                                prof["backend_tech"], prof["package_manager"], jdump(prof["database_integrations"]),
                                jdump(prof["dependencies"]), jdump(prof["api_specs"]), jdump(prof["project_structure"]),
                                jdump(["source_code", "runtime"]), now, application_id,
                            ),
                        )
                    else:
                        conn.execute(
                            """UPDATE applications
                               SET status = 'connected', monitoring_available = 1, health_score = ?, health_status = ?,
                                   primary_language = COALESCE(NULLIF(?, ''), primary_language),
                                   framework = COALESCE(NULLIF(?, ''), framework),
                                   backend_tech = COALESCE(NULLIF(?, ''), backend_tech),
                                   updated_at = ?
                               WHERE id = ?""",
                            (new_score, new_hstat, rt.get("language", ""), rt.get("framework", ""), rt.get("backend_tech", ""), now, application_id),
                        )
                    conn.execute(
                        "UPDATE application_connections SET status = 'connected', status_message = ?, last_verified_at = ? WHERE id = ?",
                        (scan_note, now, url_conn["id"]),
                    )
            else:
                with get_db() as conn:
                    conn.execute(
                        "UPDATE applications SET status = 'unreachable', monitoring_available = 0, health_score = 0, health_status = 'unavailable', updated_at = ? WHERE id = ?",
                        (now, application_id),
                    )
                    conn.execute(
                        "UPDATE application_connections SET status = 'unreachable', status_message = ? WHERE id = ?",
                        (scan_note, url_conn["id"]),
                    )
        else:
            host = collect_local_system_metrics()
            host["application_id"] = application_id
            host["timestamp"] = now
            host["anomaly_flag"] = 1 if (host["cpu_percent"] >= 85 or host["memory_percent"] >= 85) else 0
            save_metric_point(host)
            created_incidents = detect_anomalies_from_metrics(application_id, host, is_demo=False)
            scan_note = f"Captured live local host snapshot via psutil (CPU {host['cpu_percent']}%, RAM {host['memory_percent']}%)."

    with get_db() as conn:
        conn.execute("UPDATE applications SET last_scan_at = ?, updated_at = ? WHERE id = ?", (now, now, application_id))

    deduped = sum(1 for i in created_incidents if i.get("deduplicated"))
    fresh_incidents = [i for i in created_incidents if not i.get("deduplicated")]
    record_scan_history(
        application_id=application_id,
        scan_type="runtime_probe" if not app["is_demo"] else "health_check",
        scanner_engine="real_http_probe_or_psutil" if not app["is_demo"] else "telemetry_collector",
        files_indexed=0,
        findings_count=len(created_incidents),
        new_incidents_count=len(fresh_incidents),
        deduplicated_count=deduped,
        summary=scan_note,
        is_demo=bool(app["is_demo"]),
    )

    log_audit_event(
        actor="analyst",
        action="authorized_scan",
        resource_type="application",
        resource_id=application_id,
        details=scan_note,
    )
    return {"application_id": application_id, "last_scan_at": now, "note": scan_note, "new_incidents": fresh_incidents, "deduplicated_count": deduped, "read_only": True}


@router.get("/{application_id}/health")
def get_application_health(application_id: str, limit: int = 36):
    with get_db() as conn:
        row = row_to_dict(conn.execute("SELECT * FROM applications WHERE id = ?", (application_id,)).fetchone())
    if not row:
        raise HTTPException(status_code=404, detail="Application not found.")
    metrics = get_app_metrics(application_id, limit=limit)
    return {
        "application_id": application_id,
        "health_score": row["health_score"],
        "health_status": row["health_status"],
        "is_demo": bool(row["is_demo"]),
        "monitoring_available": bool(row["monitoring_available"]),
        "metrics_series": metrics,
    }


@router.post("/{application_id}/disconnect")
def disconnect_application(application_id: str):
    with get_db() as conn:
        cur = conn.execute("UPDATE applications SET status = 'disconnected', updated_at = ? WHERE id = ?", (utc_now(), application_id))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Application not found.")
    log_audit_event(actor="analyst", action="disconnect_application", resource_type="application", resource_id=application_id, details="Disconnected from NEXORA read-only monitoring.")
    return {"application_id": application_id, "status": "disconnected"}


@router.post("/{application_id}/reconnect")
def reconnect_application(application_id: str):
    with get_db() as conn:
        cur = conn.execute("UPDATE applications SET status = 'connected', updated_at = ? WHERE id = ?", (utc_now(), application_id))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Application not found.")
    return {"application_id": application_id, "status": "connected"}


@router.post("/{application_id}/attempt-write")
def blocked_write_test(application_id: str, action: str = "modify_source_code"):
    """Explicit endpoint demonstrating strict READ-ONLY policy enforcement."""
    enforce_read_only_action(action, actor="policy_check")
    return {"ok": False}
