from fastapi import APIRouter, Query
from database.connection import get_db, row_to_dict, rows_to_dicts
from services.bundle_loader import hydrate_application, hydrate_incident
from services.data_collector import get_app_metrics
from services.llm_service import get_active_llm_provider

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("")
def get_dashboard_overview(
    application_id: str | None = Query(default=None),
    range_points: int = Query(default=36, ge=6, le=120),
):
    with get_db() as conn:
        app_rows = rows_to_dicts(conn.execute("SELECT * FROM applications ORDER BY created_at ASC").fetchall())
        apps = [hydrate_application(r) for r in app_rows]

        selected_app = None
        if application_id:
            selected_app = next((a for a in apps if a["id"] == application_id), None)
        if not selected_app and apps:
            selected_app = apps[0]

        app_filter_id = selected_app["id"] if selected_app else None

        if app_filter_id:
            inc_rows = rows_to_dicts(
                conn.execute("SELECT * FROM incidents WHERE application_id = ? ORDER BY detected_at DESC", (app_filter_id,)).fetchall()
            )
            sessions = rows_to_dicts(
                conn.execute("SELECT * FROM investigation_sessions WHERE application_id = ? ORDER BY started_at DESC LIMIT 8", (app_filter_id,)).fetchall()
            )
            latest_sess = conn.execute(
                """SELECT s.id FROM investigation_sessions s
                   INNER JOIN (
                       SELECT incident_id, MAX(started_at) AS max_started
                       FROM investigation_sessions
                       WHERE application_id = ?
                       GROUP BY incident_id
                   ) ls ON s.incident_id = ls.incident_id AND s.started_at = ls.max_started""",
                (app_filter_id,),
            ).fetchall()
            latest_ids = [r["id"] for r in latest_sess]
            if latest_ids:
                ph = ",".join("?" * len(latest_ids))
                active_tasks = rows_to_dicts(
                    conn.execute(f"SELECT * FROM agent_tasks WHERE session_id IN ({ph}) ORDER BY started_at DESC LIMIT 12", latest_ids).fetchall()
                )
            else:
                active_tasks = []
        else:
            inc_rows = []
            sessions = []
            active_tasks = []

        metrics = get_app_metrics(app_filter_id, limit=range_points) if app_filter_id else []
        all_open = conn.execute("SELECT COUNT(*) as cnt FROM incidents WHERE status IN ('open', 'investigating')").fetchone()["cnt"]
        total_evidence = conn.execute(
            """SELECT COUNT(*) as cnt FROM evidence_records e
               WHERE e.session_id IS NULL OR e.session_id = ''
                  OR e.session_id IN (
                      SELECT s.id FROM investigation_sessions s
                      INNER JOIN (
                          SELECT incident_id, MAX(started_at) AS max_started
                          FROM investigation_sessions
                          GROUP BY incident_id
                      ) ls ON s.incident_id = ls.incident_id AND s.started_at = ls.max_started
                  )"""
        ).fetchone()["cnt"]
        total_reports = conn.execute("SELECT COUNT(*) as cnt FROM generated_reports").fetchone()["cnt"]

    incidents = [hydrate_incident(r) for r in inc_rows]
    latest_metric = metrics[-1] if metrics else None
    anomalies = [m for m in metrics if m.get("anomaly_flag")]

    # Compute real summary counts for both runtime-monitored and source-only apps
    sev_counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    cat_counts: dict[str, int] = {}
    for inc in incidents:
        s = (inc.get("severity") or "low").lower()
        if s in sev_counts:
            sev_counts[s] += 1
        c = inc.get("category") or "Other"
        cat_counts[c] = cat_counts.get(c, 0) + 1

    kpis = {
        "overall_health": selected_app["health_score"] if selected_app else None,
        "cpu_percent": latest_metric["cpu_percent"] if latest_metric else None,
        "memory_percent": latest_metric["memory_percent"] if latest_metric else None,
        "disk_percent": latest_metric["disk_percent"] if latest_metric else None,
        "network_mbps": latest_metric["network_mbps"] if latest_metric else None,
        "api_latency_ms": latest_metric["api_latency_ms"] if latest_metric else None,
        "error_rate_percent": latest_metric["error_rate_percent"] if latest_metric else None,
        "availability_percent": latest_metric["availability_percent"] if latest_metric else None,
        "active_incidents": len([i for i in incidents if i["status"] in ("open", "investigating")]),
        "total_incidents": len(incidents),
        "critical_high_incidents": sev_counts["critical"] + sev_counts["high"],
        "security_config_incidents": sum(
            cnt for cat, cnt in cat_counts.items()
            if any(k in cat.lower() for k in ("security", "dependency", "configuration"))
        ),
        "dependencies_count": len(selected_app.get("dependencies") or []) if selected_app else 0,
        "structure_count": len(selected_app.get("project_structure") or []) if selected_app else 0,
        "api_specs_count": len(selected_app.get("api_specs") or []) if selected_app else 0,
        "total_workspace_incidents": all_open,
        "evidence_records": total_evidence,
        "generated_reports": total_reports,
        "data_origin": "WORKSPACE TELEMETRY" if (selected_app and selected_app["is_demo"]) else ("REAL MONITORING" if (selected_app and selected_app["monitoring_available"]) else "STATIC SOURCE SCAN"),
    }

    return {
        "selected_application": selected_app,
        "applications_count": len(apps),
        "kpis": kpis,
        "metrics_series": metrics,
        "incidents_by_severity": [
            {"name": k.title(), "count": v}
            for k, v in sev_counts.items()
        ],
        "incidents_by_category": [
            {"name": k, "count": v}
            for k, v in sorted(cat_counts.items(), key=lambda x: -x[1])[:6]
        ],
        "anomalies_count": len(anomalies),
        "recent_incidents": incidents[:6],
        "recent_alerts": [
            {
                "id": i["id"],
                "title": i["title"],
                "severity": i["severity"],
                "component": i["affected_component"],
                "timestamp": i["detected_at"],
                "is_demo": i["is_demo"],
            }
            for i in incidents[:5]
        ],
        "agent_activity": {
            "sessions_count": len(sessions),
            "completed_sessions": len([s for s in sessions if s["status"] == "completed"]),
            "recent_tasks": active_tasks[:8],
        },
        "llm_provider": get_active_llm_provider(),
    }
