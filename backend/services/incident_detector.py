"""Automatic Incident Detection Engine.

Converts abnormal runtime metrics or confirmed static-code scan findings into
structured incidents with unique INC-XXX identifiers and plain-English summaries.
"""

import uuid
from database.connection import get_db
from database.models import jdump, utc_now


def _next_incident_id() -> str:
    with get_db() as conn:
        row = conn.execute("SELECT COUNT(*) as cnt FROM incidents").fetchone()
        num = (row["cnt"] if row else 0) + 1
    candidate = f"INC-{num:03d}"
    with get_db() as conn:
        exists = conn.execute("SELECT 1 FROM incidents WHERE id = ?", (candidate,)).fetchone()
        if exists:
            return f"INC-{uuid.uuid4().hex[:5].upper()}"
    return candidate


def _find_duplicate_incident(application_id: str, title: str, affected_component: str, category: str) -> dict | None:
    """Prevents duplicate open/investigating incidents for the same app, component, and title/category."""
    norm_title = (title or "").strip().lower()
    norm_comp = (affected_component or "").strip().lower()
    with get_db() as conn:
        rows = conn.execute(
            """SELECT id, title, affected_component, category, severity, status, detected_at
               FROM incidents
               WHERE application_id = ? AND status IN ('open', 'investigating')""",
            (application_id,),
        ).fetchall()
    for r in rows:
        if (r["title"] or "").strip().lower() == norm_title and (r["affected_component"] or "").strip().lower() == norm_comp:
            return dict(r)
        # Also deduplicate identical metric-threshold alerts on same component
        if (
            category in ("Performance Issues", "API Failures")
            and r["category"] == category
            and (r["affected_component"] or "").strip().lower() == norm_comp
            and any(k in norm_title and k in (r["title"] or "").lower() for k in ("high cpu", "elevated memory", "api latency", "error rate"))
        ):
            return dict(r)
    return None


def create_incident(
    application_id: str,
    title: str,
    description: str,
    category: str,
    severity: str,
    affected_component: str,
    detection_source: str = "detection_engine",
    finding_type: str = "observed_runtime_problem",
    plain_explanation: str = "",
    initial_evidence: list[dict] | None = None,
    is_demo: bool = False,
    deduplicate: bool = True,
) -> dict:
    if deduplicate:
        dup = _find_duplicate_incident(application_id, title, affected_component, category)
        if dup:
            return {
                "id": dup["id"],
                "application_id": application_id,
                "title": dup["title"],
                "category": dup["category"],
                "severity": dup["severity"],
                "status": dup["status"],
                "affected_component": dup["affected_component"],
                "finding_type": finding_type,
                "is_demo": is_demo,
                "detected_at": dup["detected_at"],
                "deduplicated": True,
            }
    inc_id = _next_incident_id()
    now = utc_now()
    evidence_list = initial_evidence or []
    plain = plain_explanation or (
        f"NEXORA detected a {severity} {category.lower()} signal affecting {affected_component}. "
        "Click 'Start AI Investigation' to route specialist agents and inspect verified evidence."
    )
    timeline = [
        {
            "timestamp": now,
            "stage": "detected",
            "title": "Incident Detected",
            "detail": f"Created automatically via {detection_source} ({finding_type.replace('_', ' ')}).",
            "actor": "Detection Engine",
        }
    ]
    with get_db() as conn:
        conn.execute(
            """INSERT INTO incidents
               (id, application_id, title, description, plain_explanation, category, severity, status,
                affected_component, detection_source, finding_type, is_demo, initial_evidence_json,
                timeline_json, assigned_agents_json, confidence_score, detected_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                inc_id,
                application_id,
                title,
                description,
                plain,
                category,
                severity.lower(),
                "open",
                affected_component,
                detection_source,
                finding_type,
                int(is_demo),
                jdump(evidence_list),
                jdump(timeline),
                jdump([]),
                None,
                now,
                now,
            ),
        )
        # Seed initial evidence records so Module 5 immediately tracks them
        for idx, ev in enumerate(evidence_list):
            ev_id = f"EVD-{inc_id.replace('INC-', '')}-{idx + 1:02d}-{uuid.uuid4().hex[:3].upper()}"
            conn.execute(
                """INSERT INTO evidence_records
                   (id, session_id, incident_id, application_id, description, source_system, component,
                    related_agent, evidence_type, verification_status, raw_snippet, file_path, line_number,
                    scanner_name, quality_score, is_demo, observed_at, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    ev_id,
                    None,
                    inc_id,
                    application_id,
                    ev.get("description", title),
                    ev.get("source", detection_source),
                    ev.get("component", affected_component),
                    ev.get("agent", "Detection Engine"),
                    ev.get("type", "static_finding" if finding_type == "confirmed_tool_finding" else "metric"),
                    "verified" if finding_type == "confirmed_tool_finding" else "partially_verified",
                    ev.get("snippet", ""),
                    ev.get("file_path", ""),
                    ev.get("line_number"),
                    ev.get("scanner_name", detection_source),
                    float(ev.get("quality", 0.8 if finding_type == "confirmed_tool_finding" else 0.72)),
                    int(is_demo),
                    ev.get("timestamp", now),
                    now,
                ),
            )
    return {
        "id": inc_id,
        "application_id": application_id,
        "title": title,
        "category": category,
        "severity": severity.lower(),
        "status": "open",
        "affected_component": affected_component,
        "finding_type": finding_type,
        "is_demo": is_demo,
        "detected_at": now,
    }


def detect_anomalies_from_metrics(application_id: str, latest: dict, is_demo: bool = False) -> list[dict]:
    """Evaluates a metric snapshot against health thresholds and creates incidents if warranted."""
    created: list[dict] = []
    cpu = latest.get("cpu_percent")
    mem = latest.get("memory_percent")
    lat = latest.get("api_latency_ms")
    err = latest.get("error_rate_percent")

    if cpu is not None and cpu >= 85:
        created.append(
            create_incident(
                application_id=application_id,
                title=f"Sustained High CPU Usage ({cpu}%)",
                description=f"CPU utilization reached {cpu}%, exceeding the 85% operational threshold.",
                category="Performance Issues",
                severity="high" if cpu < 93 else "critical",
                affected_component="Compute / Application Worker",
                detection_source="metrics_anomaly_detector",
                finding_type="observed_runtime_problem",
                plain_explanation=f"The app's processor usage spiked to {cpu}%. That usually slows down requests for users until the busy task is identified.",
                initial_evidence=[{"description": f"CPU reading of {cpu}% recorded", "source": latest.get("source_label", "metrics"), "snippet": f"cpu_percent={cpu}", "type": "metric"}],
                is_demo=is_demo,
            )
        )
    if mem is not None and mem >= 85:
        created.append(
            create_incident(
                application_id=application_id,
                title=f"Elevated Memory Utilization ({mem}%)",
                description=f"Memory consumption reached {mem}%, increasing risk of slowdowns or out-of-memory restarts.",
                category="Performance Issues",
                severity="high" if mem < 92 else "critical",
                affected_component="Runtime Memory Heap",
                detection_source="metrics_anomaly_detector",
                finding_type="observed_runtime_problem",
                plain_explanation=f"The application is using {mem}% of available memory. If usage keeps climbing, requests may fail or slow down.",
                initial_evidence=[{"description": f"Memory reading of {mem}% recorded", "source": latest.get("source_label", "metrics"), "snippet": f"memory_percent={mem}", "type": "metric"}],
                is_demo=is_demo,
            )
        )
    if lat is not None and lat >= 500:
        created.append(
            create_incident(
                application_id=application_id,
                title=f"API Latency Spike ({lat} ms)",
                description=f"Average API response latency reached {lat} ms (threshold: 500 ms).",
                category="API Failures",
                severity="high",
                affected_component="API Gateway / Endpoints",
                detection_source="http_probe",
                finding_type="observed_runtime_problem",
                plain_explanation=f"Requests are taking around {lat} ms to reply, which feels noticeably slow to users.",
                initial_evidence=[{"description": f"Observed response time {lat} ms", "source": latest.get("source_label", "http_probe"), "snippet": f"api_latency_ms={lat}", "type": "metric"}],
                is_demo=is_demo,
            )
        )
    if err is not None and err >= 5.0:
        created.append(
            create_incident(
                application_id=application_id,
                title=f"Elevated API Error Rate ({err}%)",
                description=f"Failed request rate rose to {err}%, indicating unstable service responses.",
                category="API Failures",
                severity="critical" if err >= 10 else "high",
                affected_component="API Service Layer",
                detection_source="metrics_anomaly_detector",
                finding_type="observed_runtime_problem",
                plain_explanation=f"About {err}% of recent requests returned errors instead of working normally.",
                initial_evidence=[{"description": f"Error rate {err}% recorded", "source": latest.get("source_label", "metrics"), "snippet": f"error_rate_percent={err}", "type": "metric"}],
                is_demo=is_demo,
            )
        )
    disk = latest.get("disk_percent")
    if disk is not None and disk >= 85.0:
        created.append(
            create_incident(
                application_id=application_id,
                title=f"High Disk Utilization ({disk}%)",
                description=f"Disk consumption reached {disk}%, exceeding the 85% storage threshold.",
                category="Performance Issues",
                severity="critical" if disk >= 94 else "high",
                affected_component="Host Storage / Disk",
                detection_source="metrics_anomaly_detector",
                finding_type="observed_runtime_problem",
                plain_explanation=f"Storage usage is at {disk}%. Running out of disk space can crash databases or block log writes.",
                initial_evidence=[{"description": f"Disk usage reading of {disk}% recorded", "source": latest.get("source_label", "metrics"), "snippet": f"disk_percent={disk}", "type": "metric"}],
                is_demo=is_demo,
            )
        )
    avail = latest.get("availability_percent")
    if avail is not None and avail < 99.0:
        created.append(
            create_incident(
                application_id=application_id,
                title=f"Service Availability Degradation ({avail}%)",
                description=f"Observed service availability dropped to {avail}% (target SLA: >= 99.0%).",
                category="Service Failures",
                severity="critical" if avail < 95.0 else "high",
                affected_component="Service Endpoint / Runtime",
                detection_source="metrics_anomaly_detector",
                finding_type="observed_runtime_problem",
                plain_explanation=f"Only {avail}% of checks succeeded cleanly, indicating downtime or failing responses.",
                initial_evidence=[{"description": f"Availability dropped to {avail}%", "source": latest.get("source_label", "metrics"), "snippet": f"availability_percent={avail}", "type": "metric"}],
                is_demo=is_demo,
            )
        )
    net = latest.get("network_mbps")
    if net is not None and net >= 500.0:
        created.append(
            create_incident(
                application_id=application_id,
                title=f"High Network Throughput Spike ({net} Mbps)",
                description=f"Network throughput reached {net} Mbps, exceeding the 500 Mbps alert threshold.",
                category="Network Issues",
                severity="high",
                affected_component="Network Interface / Egress",
                detection_source="metrics_anomaly_detector",
                finding_type="observed_runtime_problem",
                plain_explanation=f"Network traffic spiked to {net} Mbps, which can saturate bandwidth or indicate retry storms.",
                initial_evidence=[{"description": f"Network reading of {net} Mbps recorded", "source": latest.get("source_label", "metrics"), "snippet": f"network_mbps={net}", "type": "metric"}],
                is_demo=is_demo,
            )
        )
    return created


def create_incidents_from_static_findings(application_id: str, findings: list[dict], max_create: int = 20) -> tuple[list[dict], int]:
    """Creates deduplicated incidents prioritizing severity and full category coverage."""
    sev_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3, "informational": 4}
    ranked = sorted(findings, key=lambda item: sev_rank.get(str(item.get("severity", "medium")).lower(), 2))

    # First pass: take the highest-severity finding from each distinct category so none are missed
    ordered: list[dict] = []
    seen_cats: set[str] = set()
    leftovers: list[dict] = []
    for f in ranked:
        cat = str(f.get("category", "General"))
        if cat not in seen_cats:
            seen_cats.add(cat)
            ordered.append(f)
        else:
            leftovers.append(f)
    ordered.extend(leftovers)

    created: list[dict] = []
    deduped = 0
    for f in ordered[:max_create]:
        scanner = f.get("scanner_name", "NEXORA Built-in Read-Only Static Scanner")
        res = create_incident(
            application_id=application_id,
            title=f["title"],
            description=f["description"],
            category=f["category"],
            severity=f["severity"],
            affected_component=f["file"],
            detection_source=scanner,
            finding_type="confirmed_tool_finding",
            plain_explanation=f"Our read-only code check ({scanner}) flagged an issue in `{f['file']}` (line {f['line']}). Review it with a developer before deploying.",
            initial_evidence=[
                {
                    "description": f"Static rule {f['rule_id']} matched in {f['file']}:{f['line']}",
                    "source": scanner,
                    "component": f["file"],
                    "agent": "Code Analysis Agent",
                    "type": "static_finding",
                    "snippet": f.get("snippet", ""),
                    "file_path": f["file"],
                    "line_number": int(f.get("line", 1)),
                    "scanner_name": scanner,
                    "quality": 0.9,
                }
            ],
            is_demo=False,
        )
        if res.get("deduplicated"):
            deduped += 1
        else:
            created.append(res)
    return created, deduped
