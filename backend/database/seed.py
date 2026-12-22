"""Seeds realistic, clearly labeled DEMO DATA on first boot (when ENABLE_DEMO_DATA=true).

Every demo application, metric, incident, evidence record, and historical pattern is
explicitly flagged with `is_demo = 1` so users always know simulated vs real records.
"""

from datetime import datetime, timedelta, timezone
from config import settings
from database.connection import get_db
from database.models import jdump, utc_now
from security.audit import log_audit_event
from security.permissions import ADMIN_PERMISSIONS, hash_password
from services.data_collector import generate_demo_metric_series, save_metric_point


async def seed_demo_data() -> None:
    now_dt = datetime.now(timezone.utc)
    now = now_dt.isoformat()

    # Always ensure default demo operator user exists
    with get_db() as conn:
        user_exists = conn.execute("SELECT 1 FROM users WHERE email = ?", ("demo@nexora.ai",)).fetchone()
        if not user_exists:
            conn.execute(
                """INSERT INTO users (id, email, name, role, password_hash, permissions_json, preferences_json, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    "USR-001",
                    "demo@nexora.ai",
                    "Alex Rivera",
                    "Lead Incident Architect",
                    hash_password("nexora-demo"),
                    jdump(ADMIN_PERMISSIONS),
                    jdump({"polling_seconds": 10, "reduced_motion": False, "default_mode": "demo"}),
                    now,
                ),
            )

    if not settings.ENABLE_DEMO_DATA:
        return

    with get_db() as conn:
        app_count = conn.execute("SELECT COUNT(*) as cnt FROM applications").fetchone()["cnt"]
        if app_count > 0:
            return

    demo_apps = [
        {
            "id": "APP-001",
            "name": "ShopEase Commerce",
            "description": "E-commerce platform serving checkout, inventory, and payment APIs.",
            "status": "connected",
            "health_score": 71.4,
            "health_status": "degraded",
            "primary_language": "TypeScript",
            "framework": "React, Node.js, Express",
            "frontend_tech": "React 18, Tailwind CSS",
            "backend_tech": "Node.js 20, Express",
            "package_manager": "npm",
            "databases": ["PostgreSQL", "Redis"],
            "deps": [
                {"name": "react", "version": "^18.3.1", "ecosystem": "npm", "manifest": "frontend/package.json"},
                {"name": "express", "version": "^4.18.1", "ecosystem": "npm", "manifest": "api/package.json"},
                {"name": "lodash", "version": "4.17.19", "ecosystem": "npm", "manifest": "api/package.json"},
                {"name": "pg", "version": "^8.11.3", "ecosystem": "npm", "manifest": "api/package.json"},
                {"name": "ioredis", "version": "^5.3.2", "ecosystem": "npm", "manifest": "api/package.json"},
            ],
            "api_specs": ["api/openapi.yaml"],
            "structure": ["frontend/", "api/", "workers/", "Dockerfile", "docker-compose.yml"],
            "spike": "cpu",
            "components": [
                ("CMP-001", "Checkout Frontend", "frontend", "React", "healthy", "frontend/src/checkout"),
                ("CMP-002", "Order & Payment API", "backend", "Express / Node.js", "degraded", "api/src/routes/orders.ts"),
                ("CMP-003", "Pricing Batch Worker", "worker", "Node.js Worker", "critical", "workers/pricing-sync.ts"),
                ("CMP-004", "PostgreSQL Primary", "database", "PostgreSQL", "healthy", "infra/db"),
            ],
        },
        {
            "id": "APP-002",
            "name": "Banking Portal",
            "description": "Digital banking portal with account transfers and statement export services.",
            "status": "connected",
            "health_score": 83.2,
            "health_status": "warning",
            "primary_language": "Python",
            "framework": "FastAPI, React",
            "frontend_tech": "React 18, TypeScript",
            "backend_tech": "Python 3.12, FastAPI",
            "package_manager": "pip, npm",
            "databases": ["PostgreSQL"],
            "deps": [
                {"name": "fastapi", "version": "==0.115.0", "ecosystem": "pypi", "manifest": "requirements.txt"},
                {"name": "requests", "version": "==2.28.1", "ecosystem": "pypi", "manifest": "requirements.txt"},
                {"name": "sqlalchemy", "version": "==2.0.31", "ecosystem": "pypi", "manifest": "requirements.txt"},
            ],
            "api_specs": ["docs/openapi.json"],
            "structure": ["app/", "web/", "migrations/", "requirements.txt", "Dockerfile"],
            "spike": "memory",
            "components": [
                ("CMP-005", "Account Portal UI", "frontend", "React", "healthy", "web/src"),
                ("CMP-006", "Ledger Export Worker", "worker", "Python", "warning", "app/workers/export.py"),
                ("CMP-007", "Auth & Transfer API", "backend", "FastAPI", "healthy", "app/api/transfers.py"),
            ],
        },
        {
            "id": "APP-003",
            "name": "AI Energy Manager",
            "description": "Smart-grid telemetry and forecasting service for industrial sensors.",
            "status": "connected",
            "health_score": 94.6,
            "health_status": "healthy",
            "primary_language": "Python",
            "framework": "FastAPI, PyTorch",
            "frontend_tech": "React",
            "backend_tech": "Python, FastAPI",
            "package_manager": "pip",
            "databases": ["PostgreSQL", "Redis"],
            "deps": [
                {"name": "fastapi", "version": "==0.115.6", "ecosystem": "pypi", "manifest": "requirements.txt"},
                {"name": "uvicorn", "version": "==0.34.0", "ecosystem": "pypi", "manifest": "requirements.txt"},
                {"name": "redis", "version": "==5.0.8", "ecosystem": "pypi", "manifest": "requirements.txt"},
            ],
            "api_specs": ["openapi.json"],
            "structure": ["services/", "models/", "dashboard/", "requirements.txt"],
            "spike": "api",
            "components": [
                ("CMP-008", "Sensor Ingestion Gateway", "backend", "FastAPI", "warning", "services/ingest.py"),
                ("CMP-009", "Forecast Inference Engine", "service", "Python", "healthy", "models/forecast.py"),
            ],
        },
    ]

    with get_db() as conn:
        for app in demo_apps:
            conn.execute(
                """INSERT INTO applications
                   (id, name, description, status, health_score, health_status, environment, is_demo,
                    primary_language, framework, frontend_tech, backend_tech, package_manager,
                    database_integrations_json, dependencies_json, api_specs_json, project_structure_json,
                    monitoring_available, analysis_types_json, read_only_verified, last_scan_at, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, 'demo', 1, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, 1, ?, ?, ?)""",
                (
                    app["id"], app["name"], app["description"], app["status"], app["health_score"],
                    app["health_status"], app["primary_language"], app["framework"], app["frontend_tech"],
                    app["backend_tech"], app["package_manager"], jdump(app["databases"]), jdump(app["deps"]),
                    jdump(app["api_specs"]), jdump(app["structure"]), jdump(["source_code", "runtime"]),
                    now, now, now,
                ),
            )
            conn.execute(
                """INSERT INTO application_connections
                   (id, application_id, connection_type, target_url, repository_ref, branch,
                    auth_configured, permission_scope, status, status_message, last_verified_at, created_at)
                   VALUES (?, ?, 'demo', ?, ?, 'main', 0, 'READ_ONLY', 'demo_simulated', 'Simulated DEMO connection (read-only).', ?, ?)""",
                (f"CON-{app['id']}", app["id"], f"https://demo.local/{app['id'].lower()}", f"nexora-demo/{app['id'].lower()}", now, now),
            )
            for cid, cname, ctype, ctech, cstatus, cpath in app["components"]:
                conn.execute(
                    """INSERT INTO application_components
                       (id, application_id, name, component_type, technology, status, file_path, metadata_json, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, '{}', ?)""",
                    (cid, app["id"], cname, ctype, ctech, cstatus, cpath, now),
                )
            conn.execute(
                """INSERT INTO monitoring_sources
                   (id, application_id, source_type, name, endpoint_url, status, is_demo, read_only, last_heartbeat_at, details_json, created_at)
                   VALUES (?, ?, 'demo_telemetry', ?, '', 'demo_simulated', 1, 1, ?, ?, ?)""",
                (f"MON-{app['id']}", app["id"], f"{app['name']} Telemetry Metrics", now, jdump({"label": "WORKSPACE TELEMETRY"}), now),
            )

    # Seed metric series
    for app in demo_apps:
        for point in generate_demo_metric_series(app["id"], points=36, spike_profile=app["spike"]):
            save_metric_point(point)

    # Seed realistic demo incidents
    incidents = [
        ("INC-001", "APP-001", "Sustained High CPU Usage (94.2%) on Pricing Worker",
         "CPU utilization on workers/pricing-sync.ts climbed from 41% to 94.2% over 45 minutes, coinciding with checkout API latency spikes.",
         "The background task that updates product prices is maxing out the server processor, which is slowing down checkout requests for shoppers.",
         "Performance Issues", "critical", "Pricing Batch Worker", "demo_telemetry_detector", "observed_runtime_problem", 25),
        ("INC-002", "APP-001", "Vulnerable Dependency: lodash@4.17.19 in api/package.json",
         "Manifest scanner detected lodash 4.17.19 (<4.17.21) carrying prototype pollution advisory (CVE-2021-23337).",
         "One of the app's helper libraries (lodash) is an older version with a known security flaw. Developers should review upgrading it safely.",
         "Dependency Vulnerabilities", "high", "api/package.json", "demo_static_scanner", "confirmed_tool_finding", 180),
        ("INC-003", "APP-002", "Gradual Memory Growth (88.7%) in Ledger Export Worker",
         "Heap allocation climbed steadily over 6 hours during large PDF statement exports without returning to baseline.",
         "The statement export service keeps holding onto more memory over time. If it continues, the service may restart or slow down.",
         "Performance Issues", "high", "Ledger Export Worker", "demo_telemetry_detector", "observed_runtime_problem", 95),
        ("INC-004", "APP-003", "Intermittent API Latency Spike (712 ms) on Sensor Gateway",
         "Read-only ingestion endpoint latency surged above 500 ms during peak 15-minute sensor telemetry rollup windows.",
         "Incoming sensor readings are temporarily waiting too long for a reply during busy intervals.",
         "API Failures", "medium", "Sensor Ingestion Gateway", "demo_http_probe", "observed_runtime_problem", 60),
    ]

    with get_db() as conn:
        for inc_id, app_id, title, desc, plain, cat, sev, comp, src, ftype, mins_ago in incidents:
            ts = (now_dt - timedelta(minutes=mins_ago)).isoformat()
            tl = [{"timestamp": ts, "stage": "detected", "title": "Incident Detected", "detail": desc, "actor": src}]
            ev_list = [{"description": f"Initial signal from {src} affecting {comp}", "source": "Telemetry / Scanner", "component": comp, "type": "metric" if "telemetry" in src or "probe" in src else "static_finding", "snippet": f"{comp} -> {title[:60]}"}]
            conn.execute(
                """INSERT INTO incidents
                   (id, application_id, title, description, plain_explanation, category, severity, status,
                    affected_component, detection_source, finding_type, is_demo, initial_evidence_json,
                    timeline_json, assigned_agents_json, confidence_score, detected_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 'open', ?, ?, ?, 1, ?, ?, '[]', NULL, ?, ?)""",
                (inc_id, app_id, title, desc, plain, cat, sev, comp, src, ftype, jdump(ev_list), jdump(tl), ts, ts),
            )
            conn.execute(
                """INSERT INTO evidence_records
                   (id, session_id, incident_id, application_id, description, source_system, component,
                    related_agent, evidence_type, verification_status, raw_snippet, quality_score, is_demo, observed_at, created_at)
                   VALUES (?, NULL, ?, ?, ?, ?, ?, 'Detection Engine', ?, ?, ?, ?, 1, ?, ?)""",
                (
                    f"EVD-{inc_id.replace('INC-', '')}-01",
                    inc_id, app_id, ev_list[0]["description"], "Telemetry / Scanner", comp,
                    ev_list[0]["type"], "verified" if ftype == "confirmed_tool_finding" else "partially_verified",
                    ev_list[0]["snippet"], 0.88 if ftype == "confirmed_tool_finding" else 0.78, ts, ts,
                ),
            )

    # Seed historical incident memory for recurrence & trend charts (clearly marked DEMO)
    history_rows = [
        ("HIS-D01", "APP-001", "INC-H101", "High CPU saturation during flash-sale price sync", "Performance Issues", "high", "Pricing Batch Worker", "Unbounded synchronous loop in pricing batch job", ["cpu", "pricing", "worker", "loop"], 14),
        ("HIS-D02", "APP-001", "INC-H102", "Elevated CPU during nightly catalog reindex", "Performance Issues", "high", "Pricing Batch Worker", "Batch concurrency exceeded worker core allocation", ["cpu", "batch", "pricing"], 9),
        ("HIS-D03", "APP-001", "INC-H103", "Checkout API HTTP 502 timeout burst", "API Failures", "critical", "Order & Payment API", "Upstream payment webhook timeout exhausted request pool", ["api", "timeout", "502", "checkout"], 6),
        ("HIS-D04", "APP-002", "INC-H201", "Memory climb during monthly statement export", "Performance Issues", "high", "Ledger Export Worker", "Stream buffers retained until worker recycled", ["memory", "leak", "export", "pdf"], 12),
        ("HIS-D05", "APP-002", "INC-H202", "OOM warning on Ledger Export Worker", "Performance Issues", "high", "Ledger Export Worker", "Unbounded in-memory array caching PDF pages", ["memory", "oom", "export"], 5),
        ("HIS-D06", "APP-002", "INC-H203", "Outdated requests package flagged in CI", "Dependency Vulnerabilities", "medium", "requirements.txt", "Pinned requests 2.28.1 required patch upgrade", ["dependency", "requests", "cve"], 3),
        ("HIS-D07", "APP-003", "INC-H301", "Sensor API latency spike at hour rollup", "API Failures", "medium", "Sensor Ingestion Gateway", "Unindexed time-bucket query slowed write path", ["api", "latency", "sensor"], 8),
        ("HIS-D08", "APP-003", "INC-H302", "Elevated latency on ingestion endpoint", "API Failures", "medium", "Sensor Ingestion Gateway", "Bulk JSON payload parsing delayed event loop", ["api", "latency", "ingest"], 2),
    ]
    with get_db() as conn:
        for hid, app_id, h_inc, h_title, h_cat, h_sev, h_comp, h_rc, h_kw, days_ago in history_rows:
            occ = (now_dt - timedelta(days=days_ago)).isoformat()
            res = (now_dt - timedelta(days=days_ago) + timedelta(hours=2)).isoformat()
            conn.execute(
                """INSERT INTO historical_incidents
                   (id, application_id, incident_id, title, category, severity, affected_component,
                    root_cause_summary, keywords_json, is_demo, occurred_at, resolved_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)""",
                (hid, app_id, h_inc, h_title, h_cat, h_sev, h_comp, h_rc, jdump(h_kw), occ, res),
            )

    # Pre-run investigations on INC-001 and INC-003 so the showcase shines on first open!
    from agents.supervisor import run_investigation
    await run_investigation("INC-001", actor="nexora_demo_seed", fast_mode=True)
    await run_investigation("INC-003", actor="nexora_demo_seed", fast_mode=True)

    log_audit_event(
        actor="system",
        action="seed_demo_environment",
        resource_type="workspace",
        details="Initialized workspace applications (APP-001, APP-002, APP-003) with strict READ-ONLY policy active.",
    )
