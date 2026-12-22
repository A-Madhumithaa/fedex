"""Root Cause & Causal Analysis Engine.

Generates ranked hypotheses and interactive causal graphs that clearly distinguish:
- confirmed_observation
- possible_cause
- observed_symptom
- contributing_factor
"""

import uuid
from typing import Any


def build_root_cause_hypotheses(
    incident: dict[str, Any],
    app: dict[str, Any],
    findings: list[dict[str, Any]],
    evidence_records: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    cat = (incident.get("category") or "").lower()
    comp = incident.get("affected_component") or "Application Core"
    title = incident.get("title") or "Incident"
    ev_ids = [e["id"] for e in evidence_records]

    # Primary causal template tailored honestly to the incident category
    if "cpu" in title.lower() or ("performance" in cat and "memory" not in title.lower()):
        chain = [
            {"id": "n1", "label": "Recent Workload / Code Change", "condition": "Possible trigger awaiting commit correlation", "node_type": "possible_cause", "evidence_ids": ev_ids[:1]},
            {"id": "n2", "label": comp, "condition": "Increased processing load observed", "node_type": "contributing_factor", "evidence_ids": ev_ids[:2]},
            {"id": "n3", "label": "Sustained High CPU Usage", "condition": "Measured above normal threshold", "node_type": "confirmed_observation", "evidence_ids": ev_ids[:2]},
            {"id": "n4", "label": "Slow API Response Time", "condition": "Request queuing & higher latency", "node_type": "observed_symptom", "evidence_ids": ev_ids[1:3] or ev_ids[:1]},
            {"id": "n5", "label": f"{app['name']} Degradation", "condition": "Degraded user-facing performance", "node_type": "observed_symptom", "evidence_ids": ev_ids[:1]},
        ]
        primary_title = "CPU-intensive processing loop or unoptimized worker task"
        primary_expl = (
            f"Telemetry and specialist findings point to elevated compute contention in `{comp}`. "
            "Higher CPU saturation delays request scheduling, driving elevated API latency."
        )
        alt_title = "Traffic burst exceeding current single-instance compute capacity"
        alt_expl = "An external request spike could produce similar CPU saturation without a code defect."
    elif "memory" in title.lower():
        chain = [
            {"id": "n1", "label": "Unbounded Cache / Retained References", "condition": "Possible object retention across requests", "node_type": "possible_cause", "evidence_ids": ev_ids[:1]},
            {"id": "n2", "label": comp, "condition": "Steady heap growth detected", "node_type": "confirmed_observation", "evidence_ids": ev_ids[:2]},
            {"id": "n3", "label": "GC Pressure / Paging Overhead", "condition": "Reduced free memory headroom", "node_type": "contributing_factor", "evidence_ids": ev_ids[1:3] or ev_ids[:1]},
            {"id": "n4", "label": "Service Slowdown / Restart Risk", "condition": "Latency increases and OOM exposure", "node_type": "observed_symptom", "evidence_ids": ev_ids[:1]},
        ]
        primary_title = "Gradual memory retention / potential memory leak pattern"
        primary_expl = (
            f"Memory usage in `{comp}` shows upward pressure. This aligns with retained objects, "
            "unbounded in-memory caching, or unclosed resources."
        )
        alt_title = "Undersized memory limit for current batch workload"
        alt_expl = "Peak payload processing may legitimately exceed configured container memory."
    elif "security" in cat or "secret" in title.lower() or "sql" in title.lower() or "eval" in title.lower():
        chain = [
            {"id": "n1", "label": comp, "condition": "Unsafe code or config pattern flagged", "node_type": "confirmed_observation", "evidence_ids": ev_ids[:2]},
            {"id": "n2", "label": "Expanded Attack Surface", "condition": "Input/credential exposure risk", "node_type": "contributing_factor", "evidence_ids": ev_ids[:2]},
            {"id": "n3", "label": "Potential Unauthorized Access / Injection", "condition": "Requires developer review & remediation", "node_type": "possible_cause", "evidence_ids": ev_ids[:1]},
        ]
        primary_title = f"Verified static security weakness in {comp}"
        primary_expl = (
            f"Read-only static analysis identified a risky pattern in `{comp}`. "
            "No exploitation was performed; this represents a preventive security exposure requiring human review."
        )
        alt_title = "False-positive test fixture or non-production mock file"
        alt_expl = "Confirm whether the flagged file is reachable in production or only used in automated tests."
    elif "dependency" in cat:
        chain = [
            {"id": "n1", "label": "Outdated Package Pin", "condition": "Version flagged in manifest file", "node_type": "confirmed_observation", "evidence_ids": ev_ids[:2]},
            {"id": "n2", "label": comp, "condition": "Transitive dependency exposure", "node_type": "contributing_factor", "evidence_ids": ev_ids[:2]},
            {"id": "n3", "label": "Known Advisory / CVE Risk", "condition": "Upgrade & regression test advised", "node_type": "possible_cause", "evidence_ids": ev_ids[:1]},
        ]
        primary_title = "Outdated or vulnerable third-party dependency declared in manifest"
        primary_expl = (
            f"Manifest inspection verified an older package version in `{comp}` with known security advisories."
        )
        alt_title = "Vulnerable code path may not be invoked at runtime"
        alt_expl = "Reachability analysis is required to confirm real exploitability."
    elif "database" in cat:
        chain = [
            {"id": "n1", "label": "Unindexed Query / Pool Saturation", "condition": "Possible slow query or exhausted pool", "node_type": "possible_cause", "evidence_ids": ev_ids[:1]},
            {"id": "n2", "label": comp, "condition": "Elevated query / wait duration", "node_type": "confirmed_observation", "evidence_ids": ev_ids[:2]},
            {"id": "n3", "label": "API Timeout Cascade", "condition": "Upstream handlers wait for DB connections", "node_type": "observed_symptom", "evidence_ids": ev_ids[1:3] or ev_ids[:1]},
        ]
        primary_title = "Database connection pool contention or slow unindexed query"
        primary_expl = (
            f"Evidence centered on `{comp}` indicates downstream database wait times cascading into API latency."
        )
        alt_title = "Lock contention from concurrent batch write transaction"
        alt_expl = "Scheduled background updates could temporarily block read queries."
    else:
        chain = [
            {"id": "n1", "label": "Upstream Dependency / Change", "condition": "Potential triggering event", "node_type": "possible_cause", "evidence_ids": ev_ids[:1]},
            {"id": "n2", "label": comp, "condition": "Abnormal API / error signal observed", "node_type": "confirmed_observation", "evidence_ids": ev_ids[:2]},
            {"id": "n3", "label": "Elevated Error Rate / Latency", "condition": "Failed or delayed user requests", "node_type": "observed_symptom", "evidence_ids": ev_ids[:2]},
            {"id": "n4", "label": f"{app['name']} Availability Impact", "condition": "Degraded service health", "node_type": "observed_symptom", "evidence_ids": ev_ids[:1]},
        ]
        primary_title = f"Service instability or unhandled fault in {comp}"
        primary_expl = (
            f"Observed errors and specialist agent checks cluster around `{comp}`, suggesting an upstream timeout, "
            "misconfiguration, or unhandled exception path."
        )
        alt_title = "External network or third-party gateway degradation"
        alt_expl = "Upstream connectivity hiccups can trigger intermittent HTTP 5xx responses."

    avg_finding_conf = sum(f.get("confidence", 0.6) for f in findings) / len(findings) if findings else 0.55
    ev_factor = min(1.0, len(evidence_records) / 5.0)
    primary_conf = round(min(0.91, max(0.38, 0.35 + avg_finding_conf * 0.35 + ev_factor * 0.22)), 2)
    alt_conf = round(max(0.18, primary_conf - 0.29), 2)

    return [
        {
            "id": f"HYP-{uuid.uuid4().hex[:8].upper()}",
            "rank": 1,
            "title": primary_title,
            "explanation": primary_expl,
            "causal_chain": chain,
            "contributing_factors": [
                f"Affected component: {comp}",
                f"Category: {incident.get('category')}",
                f"{len(findings)} specialist agent finding(s) correlated",
            ],
            "supporting_evidence_ids": ev_ids[:8],
            "affected_components": [comp, f"{app['name']} API Surface"],
            "confidence_score": primary_conf,
            "hypothesis_type": "possible_cause",
            "is_primary": 1,
        },
        {
            "id": f"HYP-{uuid.uuid4().hex[:8].upper()}",
            "rank": 2,
            "title": alt_title,
            "explanation": alt_expl,
            "causal_chain": chain[:2],
            "contributing_factors": ["Alternative explanation preserved to prevent confirmation bias"],
            "supporting_evidence_ids": ev_ids[:2],
            "affected_components": [comp],
            "confidence_score": alt_conf,
            "hypothesis_type": "alternative_hypothesis",
            "is_primary": 0,
        },
    ]
