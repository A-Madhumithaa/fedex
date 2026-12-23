"""Comprehensive backend test suite for NEXORA AI."""

import io
import json
import sys
import zipfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from main import app
from agents.supervisor import select_relevant_agents
from services.application_profiler import profile_from_files
from services.verification_service import verify_investigation


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def test_health_and_read_only_policy(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ok"
    assert data["strict_read_only"] is True

    # Ensure attempted destructive mutation is blocked with 403
    blocked = client.post("/api/applications/APP-001/attempt-write?action=modify_source_code")
    assert blocked.status_code == 403
    assert "Read-Only" in blocked.json()["detail"]


def test_demo_applications_seeded_and_labeled(client):
    r = client.get("/api/applications")
    assert r.status_code == 200
    apps = r.json()["applications"]
    ids = {a["id"] for a in apps}
    assert {"APP-001", "APP-002", "APP-003"}.issubset(ids)
    for a in apps:
        if a["id"] in ("APP-001", "APP-002", "APP-003"):
            assert a["is_demo"] is True


def test_application_profiler_detects_manifests_and_findings():
    files = {
        "package.json": json.dumps({"dependencies": {"react": "^18.2.0", "express": "^4.18.0", "lodash": "4.17.19", "pg": "^8.10.0"}}),
        "api/auth.js": "const apiKey = 'sk_live_verysecret123456';\neval(userInput);\n",
        "Dockerfile": "FROM node:latest\nCMD [\"node\", \"index.js\"]\n",
    }
    profile = profile_from_files(list(files.keys()), files, app_name="TestApp")
    assert "React" in profile["frontend_tech"]
    assert "Express" in profile["backend_tech"]
    assert "PostgreSQL" in profile["database_integrations"]
    assert any(f["rule_id"] == "DEP-LODASH" for f in profile["static_findings"])
    assert any(f["rule_id"] == "SEC-SECRET" for f in profile["static_findings"])
    assert any(f["rule_id"] == "SEC-EVAL" for f in profile["static_findings"])
    assert any(f["rule_id"] == "CFG-DOCKER-LATEST" for f in profile["static_findings"])


def test_zip_upload_end_to_end(client):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("requirements.txt", "fastapi==0.115.0\nrequests==2.28.1\npsycopg2-binary==2.9.9\n")
        zf.writestr("app/main.py", "def bad(x):\n    return eval(x)\n")
    buf.seek(0)
    r = client.post(
        "/api/applications/upload-zip",
        data={"name": "PyTest Upload App", "description": "Uploaded test app", "environment": "staging"},
        files={"file": ("sample.zip", buf.getvalue(), "application/zip")},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["application_id"].startswith("APP-")
    assert body["profile"]["primary_language"] == "Python"
    assert "FastAPI" in body["profile"]["backend_tech"]
    assert "PostgreSQL" in body["profile"]["database_integrations"]
    assert len(body["created_incidents"]) >= 1

    # Clean up test app so live workspace stays free of test records
    from database.connection import get_db
    with get_db() as conn:
        conn.execute("DELETE FROM applications WHERE id = ?", (body["application_id"],))


def test_supervisor_routes_only_relevant_agents():
    cpu_inc = {"title": "Sustained High CPU Usage", "category": "Performance Issues", "description": "CPU spike", "affected_component": "Worker"}
    routed_cpu = [a.agent_id for a, _ in select_relevant_agents(cpu_inc, {})]
    assert "cpu_agent" in routed_cpu
    assert "process_log_agent" in routed_cpu
    assert "verifier_agent" in routed_cpu
    assert "disk_agent" not in routed_cpu
    assert "database_agent" not in routed_cpu

    sec_inc = {"title": "Hardcoded API Secret", "category": "Security Weaknesses", "description": "secret in file", "affected_component": "auth.py"}
    routed_sec = [a.agent_id for a, _ in select_relevant_agents(sec_inc, {})]
    assert "security_agent" in routed_sec
    assert "code_analysis_agent" in routed_sec
    assert "cpu_agent" not in routed_sec


def test_end_to_end_investigation_evidence_report_and_chat(client):
    # Investigate seeded INC-002
    inv = client.post("/api/incidents/INC-002/investigate", json={"focus_note": "Verify package risk"})
    assert inv.status_code == 200
    inv_data = inv.json()
    assert inv_data["status"] == "completed"
    assert "dependency_agent" in inv_data["selected_agents"]
    assert 0.1 <= inv_data["confidence_score"] <= 0.95

    # Check hydrated bundle
    details = client.get("/api/incidents/INC-002").json()
    assert len(details["hypotheses"]) >= 1
    assert len(details["recommendations"]) >= 1
    assert all(rec["implemented"] is False for rec in details["recommendations"])
    assert all(rec["human_review_required"] is True for rec in details["recommendations"])
    assert details["verification"] is not None

    # Generate PDF report & download
    rep = client.post("/api/reports/generate", json={"incident_id": "INC-002"})
    assert rep.status_code == 200
    dl_url = rep.json()["report"]["download_url"]
    pdf_resp = client.get(dl_url)
    assert pdf_resp.status_code == 200
    assert pdf_resp.content.startswith(b"%PDF-1.4")

    # Ask NEXORA grounded Q&A
    chat = client.post("/api/chat", json={"message": "Show me the evidence for this diagnosis", "application_id": "APP-001", "incident_id": "INC-002"})
    assert chat.status_code == 200
    chat_body = chat.json()
    assert len(chat_body["citations"]) >= 1
    assert "EVD-" in chat_body["content"]


def test_verification_handles_missing_evidence_honestly():
    res = verify_investigation(
        incident={"id": "INC-X", "title": "Unknown", "category": "Performance Issues"},
        app={"id": "APP-X", "is_demo": False, "monitoring_available": False},
        evidence_records=[],
        findings=[],
        hypotheses=[],
        recommendations=[],
    )
    assert res["overall_status"] == "insufficient_evidence"
    assert len(res["missing_evidence"]) >= 2
    assert res["confidence_score"] < 0.4


def test_secret_vault_never_exposes_plaintext(client):
    add = client.post("/api/security/secrets", json={"name": "Test Token", "provider": "github", "value": "ghp_superSecretValue999"})
    assert add.status_code == 200
    sec_id = add.json()["secret"]["id"]
    overview = client.get("/api/security/overview").json()
    blob = json.dumps(overview)
    assert "ghp_superSecretValue999" not in blob
    client.delete(f"/api/security/secrets/{sec_id}")


def test_ssrf_and_zip_traversal_protections(client):
    # Block cloud metadata SSRF
    from security.validators import validate_probe_url
    ok_meta, msg_meta = validate_probe_url("http://169.254.169.254/latest/meta-data/")
    assert ok_meta is False
    assert "SSRF" in msg_meta

    # Block non-HTTP scheme
    ok_scheme, _ = validate_probe_url("file:///etc/passwd")
    assert ok_scheme is False

    # Block ZIP path traversal (Zip Slip)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("../escape.py", "print('bad')")
    buf.seek(0)
    resp = client.post(
        "/api/applications/upload-zip",
        data={"name": "Malicious Zip Test", "description": "Should be rejected", "environment": "staging"},
        files={"file": ("evil.zip", buf.getvalue(), "application/zip")},
    )
    assert resp.status_code == 400
    assert "traversal" in resp.json()["detail"].lower()


def test_scan_history_scanners_status_and_deduplication(client):
    sc_status = client.get("/api/applications/scanners/status")
    assert sc_status.status_code == 200
    assert sc_status.json()["scanners"]["nexora_builtin_static"] is True

    # Verify deduplication prevents duplicate open incident
    from services.incident_detector import create_incident
    first = create_incident(
        application_id="APP-001",
        title="Dedup Check Test Alert",
        description="First occurrence",
        category="Functional Bugs",
        severity="medium",
        affected_component="dedup_module.py",
        deduplicate=True,
    )
    second = create_incident(
        application_id="APP-001",
        title="Dedup Check Test Alert",
        description="Repeated occurrence",
        category="Functional Bugs",
        severity="medium",
        affected_component="dedup_module.py",
        deduplicate=True,
    )
    assert second["id"] == first["id"]
    assert second.get("deduplicated") is True

    # Clean up test dedup row
    from database.connection import get_db
    with get_db() as conn:
        conn.execute("DELETE FROM incidents WHERE id = ?", (first["id"],))


def test_enriched_evidence_and_agent_output_fields(client):
    # Upload real ZIP and inspect enriched evidence fields + scan history
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("package.json", json.dumps({"dependencies": {"express": "^4.18.0", "lodash": "4.17.19"}}))
        zf.writestr("server.js", "const q = 'SELECT * FROM users WHERE id=' + req.id;\n")
    buf.seek(0)
    up = client.post(
        "/api/applications/upload-zip",
        data={"name": "Node Scan E2E App", "description": "Real scan verification", "environment": "staging"},
        files={"file": ("node_app.zip", buf.getvalue(), "application/zip")},
    )
    assert up.status_code == 200
    data = up.json()
    app_id = data["application_id"]
    assert "nexora_builtin_static" in data["engines_used"]
    assert len(data["created_incidents"]) >= 1

    # Check scan history endpoint recorded this scan
    scans = client.get(f"/api/applications/{app_id}/scans").json()["scans"]
    assert len(scans) >= 1
    assert scans[0]["findings_count"] >= 1

    # Investigate first finding and verify structured agent outputs + file/line evidence
    inc_id = data["created_incidents"][0]["id"]
    inv = client.post(f"/api/incidents/{inc_id}/investigate", json={})
    assert inv.status_code == 200
    bundle = client.get(f"/api/incidents/{inc_id}").json()
    assert any(e.get("file_path") for e in bundle["evidence"])
    assert any(e.get("scanner_name") for e in bundle["evidence"])
    assert all("data_sources_inspected" in f and "limitations" in f for f in bundle["agent_findings"])

    # Clean up test app so workspace stays clean
    from database.connection import get_db
    with get_db() as conn:
        conn.execute("DELETE FROM applications WHERE id = ?", (app_id,))


def test_rerun_investigation_does_not_repeat_data(client):
    from services.incident_detector import create_incident
    from database.connection import get_db

    inc = create_incident(
        application_id="APP-001",
        title="Repeat Check CPU Spike (95.0%)",
        description="Synthetic repeat test for deduplication.",
        category="Performance Issues",
        severity="high",
        affected_component="repeat-check-worker",
        initial_evidence=[{"description": "Initial CPU reading 95%", "source": "test_probe", "snippet": "cpu=95", "type": "metric"}],
        deduplicate=True,
    )
    inc_id = inc["id"]
    try:
        r1 = client.post(f"/api/incidents/{inc_id}/investigate", json={})
        assert r1.status_code == 200
        b1 = client.get(f"/api/incidents/{inc_id}").json()
        e1 = client.get(f"/api/evidence?incident_id={inc_id}").json()["evidence"]

        # Re-run investigation a second time on the same incident
        r2 = client.post(f"/api/incidents/{inc_id}/investigate", json={})
        assert r2.status_code == 200
        b2 = client.get(f"/api/incidents/{inc_id}").json()
        e2 = client.get(f"/api/evidence?incident_id={inc_id}").json()["evidence"]

        assert len(b2["recommendations"]) == len(b1["recommendations"])
        rec_titles = [r["title"].strip().lower() for r in b2["recommendations"]]
        assert len(rec_titles) == len(set(rec_titles))

        assert len(b2["evidence"]) == len(b1["evidence"])
        assert len(e2) == len(e1)
        assert len(b2["hypotheses"]) == len(b1["hypotheses"])
        assert len(b2["agent_tasks"]) == len(b1["agent_tasks"])
        assert len(b2["agent_findings"]) == len(b1["agent_findings"])
    finally:
        with get_db() as conn:
            for tbl in ("agent_tasks", "agent_findings", "root_cause_hypotheses", "evidence_records", "recommendations", "verification_results", "investigation_sessions", "historical_incidents"):
                conn.execute(f"DELETE FROM {tbl} WHERE incident_id = ?", (inc_id,))
            conn.execute("DELETE FROM incidents WHERE id = ?", (inc_id,))


def test_probe_metric_point_handles_telemetry_and_isolation():
    from services.data_collector import build_metric_point_from_probe

    # Remote host without telemetry JSON must NOT get local host CPU/RAM/disk/network
    remote_pt = build_metric_point_from_probe(
        "APP-REMOTE",
        "2026-12-22T00:00:00+00:00",
        {"reachable": True, "status_code": 200, "latency_ms": 142.5, "telemetry": {}},
        "https://example.com/health",
    )
    assert remote_pt["api_latency_ms"] == 142.5
    assert remote_pt["availability_percent"] == 100.0
    assert remote_pt["cpu_percent"] is None
    assert remote_pt["memory_percent"] is None
    assert remote_pt["source_label"] == "real_http_probe"

    # App returning explicit telemetry JSON populates all 7 KPI fields honestly
    tel_pt = build_metric_point_from_probe(
        "APP-LIVE",
        "2026-12-22T00:00:00+00:00",
        {
            "reachable": True,
            "status_code": 200,
            "latency_ms": 18.2,
            "telemetry": {
                "cpu_percent": 27.4,
                "memory_percent": 61.2,
                "disk_percent": 44.0,
                "network_mbps": 1.35,
                "api_latency_ms": 12.6,
                "error_rate_percent": 0.0,
                "availability_percent": 100.0,
            },
        },
        "http://127.0.0.1:4100/health",
    )
    assert tel_pt["cpu_percent"] == 27.4
    assert tel_pt["memory_percent"] == 61.2
    assert tel_pt["disk_percent"] == 44.0
    assert tel_pt["network_mbps"] == 1.35
    assert tel_pt["api_latency_ms"] == 12.6
    assert tel_pt["error_rate_percent"] == 0.0
    assert tel_pt["availability_percent"] == 100.0
    assert tel_pt["source_label"] == "real_http_telemetry"


def test_profiler_and_detector_cover_all_10_categories_and_metadata():
    from services.incident_detector import create_incidents_from_static_findings

    files = {
        "package.json": json.dumps({
            "dependencies": {
                "next": "^14.0.0",
                "express": "^4.18.1",
                "lodash": "4.17.19",
                "pg": "^8.11.0",
                "prom-client": "^15.0.0",
                "@sentry/node": "^7.0.0",
            }
        }),
        "openapi.yaml": "openapi: 3.0.0\ninfo:\n  title: Test API\n",
        "Dockerfile": "FROM node:latest\nCMD [\"node\", \"app.js\"]\n",
        "docker-compose.yml": "services:\n  api:\n    image: myapp\n",
        ".env": "API_SECRET=superrealvalue123456\n",
        "src/app.js": (
            "const uri = 'postgres://admin:secretpass@db.internal:5432/shop';\n"
            "const q = 'SELECT * FROM orders WHERE id=' + req.params.id;\n"
            "const bad = fs.readFileSync('/tmp/file');\n"
            "try { JSON.parse(req.body); } catch (e) {}\n"
            "const corsCfg = { origin: '*' };\n"
            "const ep = 'http://insecure-api.example.org/v1';\n"
            "const rawHtml = el.innerHTML = userInput;\n"
            "console.log('debug');\n"
        ),
        "src/worker.py": (
            "import requests\n"
            "requests.get('https://partner.example.org/data')\n"
            "def f(items=[]):\n"
            "    try:\n"
            "        raise Exception('boom')\n"
            "    except:\n"
            "        pass\n"
        ),
    }

    profile = profile_from_files(list(files.keys()), files, app_name="FullCoverageApp")
    assert "JavaScript" in profile["languages"]
    assert "Python" in profile["languages"]
    assert "Next.js" in profile["framework"]
    assert "PostgreSQL" in profile["database_integrations"]
    assert "Prometheus" in profile["monitoring_integrations"]
    assert "Sentry" in profile["monitoring_integrations"]
    assert "openapi.yaml" in profile["api_specs"]

    expected_categories = {
        "Functional Bugs",
        "Performance Issues",
        "API Failures",
        "Database Problems",
        "Security Weaknesses",
        "Dependency Vulnerabilities",
        "Runtime Exceptions",
        "Service Failures",
        "Network Issues",
        "Configuration Problems",
    }
    detected = set(profile["detected_categories"])
    missing = expected_categories - detected
    assert not missing, f"Missing categories: {missing}"

    # Verify category-diversity ordering doesn't starve any category
    created_inc_ids = []
    from database.connection import get_db
    try:
        created, _ = create_incidents_from_static_findings("APP-001", profile["static_findings"], max_create=12)
        created_inc_ids = [i["id"] for i in created]
        created_cats = {i["category"] for i in created}
        assert expected_categories.issubset(created_cats), f"Starved categories: {expected_categories - created_cats}"
    finally:
        if created_inc_ids:
            ph = ",".join("?" * len(created_inc_ids))
            with get_db() as conn:
                conn.execute(f"DELETE FROM evidence_records WHERE incident_id IN ({ph})", created_inc_ids)
                conn.execute(f"DELETE FROM incidents WHERE id IN ({ph})", created_inc_ids)


def test_connect_reachable_url_persists_metrics_without_fk_error(client, monkeypatch):
    from database.connection import get_db
    import api.applications as apps_api

    async def fake_probe(url: str):
        return {
            "reachable": True,
            "status_code": 200,
            "latency_ms": 14.2,
            "message": "HTTP 200 received in 14.2 ms (read-only GET).",
            "content_type": "application/json",
            "telemetry": {
                "cpu_percent": 31.5,
                "memory_percent": 62.0,
                "disk_percent": 40.3,
                "network_mbps": 0.4,
                "api_latency_ms": 11.2,
                "error_rate_percent": 0.0,
                "availability_percent": 100.0,
            },
            "telemetry_history": [
                {
                    "timestamp": "2026-12-23T03:00:00+00:00",
                    "cpu_percent": 29.0,
                    "memory_percent": 61.5,
                    "disk_percent": 40.3,
                    "network_mbps": 0.2,
                    "api_latency_ms": 10.5,
                    "error_rate_percent": 0.0,
                    "availability_percent": 100.0,
                },
                {
                    "timestamp": "2026-12-23T03:00:05+00:00",
                    "cpu_percent": 31.5,
                    "memory_percent": 62.0,
                    "disk_percent": 40.3,
                    "network_mbps": 0.4,
                    "api_latency_ms": 11.2,
                    "error_rate_percent": 0.0,
                    "availability_percent": 100.0,
                },
            ],
            "runtime_info": {"language": "JavaScript", "framework": "Node.js HTTP", "backend_tech": "Node.js v26"},
            "read_only": True,
        }

    monkeypatch.setattr(apps_api, "probe_application_url", fake_probe)
    resp = client.post(
        "/api/applications/connect",
        json={
            "name": "FK Test Live App",
            "description": "Regression test for reachable URL connect",
            "connection_type": "url",
            "target_url": "http://127.0.0.1:4100/health",
            "environment": "staging",
            "analysis_types": ["runtime"],
        },
    )
    assert resp.status_code == 200, resp.text
    app_id = resp.json()["application_id"]
    try:
        dash = client.get(f"/api/dashboard?application_id={app_id}")
        assert dash.status_code == 200
        body = dash.json()
        assert body["selected_application"]["status"] == "connected"
        assert body["selected_application"]["primary_language"] == "JavaScript"
        assert body["kpis"]["cpu_percent"] == 31.5
        assert body["kpis"]["memory_percent"] == 62.0
        assert len(body["metrics_series"]) == 2
    finally:
        with get_db() as conn:
            conn.execute("DELETE FROM metrics_snapshots WHERE application_id = ?", (app_id,))
            conn.execute("DELETE FROM application_connections WHERE application_id = ?", (app_id,))
            conn.execute("DELETE FROM scan_history WHERE application_id = ?", (app_id,))
            conn.execute("DELETE FROM applications WHERE id = ?", (app_id,))
            conn.execute("DELETE FROM security_audit_logs WHERE resource_id = ?", (app_id,))


def test_triage_verdict_validation_rollback_and_approval_package(client):
    from database.connection import get_db
    from services.incident_detector import create_incident

    inc = create_incident(
        application_id="APP-001",
        title="Approval Workflow Test SQLi (orders.js:6)",
        description="Potential SQL string concatenation detected.",
        category="Security Weaknesses",
        severity="critical",
        affected_component="backend/routes/orders.js",
        detection_source="NEXORA Built-in Read-Only Static Scanner",
        finding_type="confirmed_tool_finding",
        initial_evidence=[{
            "description": "Static rule SEC-SQLI matched in backend/routes/orders.js:6",
            "source": "NEXORA Built-in Read-Only Static Scanner",
            "component": "backend/routes/orders.js",
            "snippet": "SELECT * FROM orders WHERE id= + req.params.id",
            "file_path": "backend/routes/orders.js",
            "line_number": 6,
            "type": "static_finding",
        }],
        deduplicate=False,
    )
    inc_id = inc["id"]
    try:
        inv = client.post(f"/api/incidents/{inc_id}/investigate", json={})
        assert inv.status_code == 200
        inv_json = inv.json()
        assert inv_json["triage_verdict"] in ("real_incident", "likely_real")
        assert len(inv_json["triage_reason"]) > 10

        bundle = client.get(f"/api/incidents/{inc_id}").json()
        assert bundle["incident"]["triage_verdict"] in ("real_incident", "likely_real")
        assert len(bundle["recommendations"]) >= 1
        assert all(r.get("validation_approach") and r.get("rollback_considerations") for r in bundle["recommendations"])
        assert all(r["implemented"] is False for r in bundle["recommendations"])

        # Test send_back -> approve -> reject cycle
        sb = client.post(f"/api/incidents/{inc_id}/approval", json={"decision": "sent_back", "reviewer": "QA Lead", "note": "Need DB trace"})
        assert sb.status_code == 200
        assert sb.json()["approval_status"] == "sent_back"

        ap = client.post(f"/api/incidents/{inc_id}/approval", json={"decision": "approved", "reviewer": "Staff Eng", "note": "Ready for PR"})
        assert ap.status_code == 200
        assert ap.json()["approval_status"] == "approved"
        assert ap.json()["implemented"] is False

        rj = client.post(f"/api/incidents/{inc_id}/approval", json={"decision": "rejected", "reviewer": "Staff Eng", "note": "Non-prod route"})
        assert rj.status_code == 200
        assert rj.json()["approval_status"] == "rejected"
        assert rj.json()["status"] == "closed"

        final_bundle = client.get(f"/api/incidents/{inc_id}").json()
        assert final_bundle["incident"]["approval_status"] == "rejected"
        assert final_bundle["incident"]["approval_reviewer"] == "Staff Eng"
        assert any(t["stage"] == "approval_approved" for t in final_bundle["incident"]["timeline"])
    finally:
        with get_db() as conn:
            for tbl in ("agent_tasks", "agent_findings", "root_cause_hypotheses", "evidence_records", "recommendations", "verification_results", "investigation_sessions", "historical_incidents"):
                conn.execute(f"DELETE FROM {tbl} WHERE incident_id = ?", (inc_id,))
            conn.execute("DELETE FROM incidents WHERE id = ?", (inc_id,))
            conn.execute("DELETE FROM security_audit_logs WHERE resource_id = ?", (inc_id,))
