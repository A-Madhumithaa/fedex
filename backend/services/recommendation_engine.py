"""Advisory Solution Recommendation Engine.

All generated recommendations are strictly ADVISORY:
- human_review_required = True
- implemented = False
Never claims a fix has been applied automatically.
"""

import uuid
from typing import Any


def generate_recommendations(
    incident: dict[str, Any],
    primary_hypothesis: dict[str, Any] | None,
    evidence_records: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    cat = (incident.get("category") or "").lower()
    title_l = (incident.get("title") or "").lower()
    comp = incident.get("affected_component") or "target component"
    ev_ids = [e["id"] for e in evidence_records[:5]]
    hyp_title = primary_hypothesis["title"] if primary_hypothesis else incident.get("title", "reported anomaly")

    if "cpu" in title_l or ("performance" in cat and "memory" not in title_l):
        items = [
            ("Identify the CPU-intensive process or endpoint", ["Capture a read-only process snapshot during peak load.", "Rank request handlers or background jobs by CPU time.", "Cross-check timestamps against the incident window."], "Isolates the exact workload saturating compute.", "high", "low"),
            ("Review recent code and configuration changes", ["Compare recent commits touching " + comp + ".", "Look for nested loops, synchronous I/O, or missing pagination.", "Document suspect PRs for peer review."], "Connects observed spike to concrete change history.", "high", "low"),
            ("Profile & test optimization in an isolated staging environment", ["Reproduce the load pattern in non-production staging.", "Benchmark candidate fix before production approval.", "Keep rollback plan ready for human operators."], "Reduces CPU usage safely without risking live uptime.", "medium", "medium"),
        ]
    elif "memory" in title_l:
        items = [
            ("Inspect heap allocations and retained objects in staging", ["Enable read-only heap snapshot collection in a safe test environment.", "Identify caches, listeners, or arrays growing without eviction.", "Compare baseline vs post-load memory profiles."], "Pinpoints potential leak source before changing code.", "high", "low"),
            ("Audit connection and stream cleanup paths", ["Review finally/cleanup blocks around DB and HTTP streams in " + comp + ".", "Ensure bounded TTLs on in-memory caches."], "Prevents gradual memory exhaustion across long uptimes.", "medium", "low"),
        ]
    elif "security" in cat or "secret" in title_l or "sql" in title_l or "eval" in title_l:
        items = [
            ("Triage the flagged source location and assess exposure", ["Open " + comp + " and verify if code executes in production.", "Check whether any secret was committed to Git history.", "If a real credential was exposed, rotate it via the provider console."], "Addresses highest-risk security exposure first.", "critical", "low"),
            ("Replace unsafe coding pattern with parameterized/safe API", ["Replace dynamic eval/SQL concatenation with strict safe alternatives.", "Validate fix with static analysis and unit tests in staging."], "Eliminates the underlying vulnerability class.", "high", "medium"),
        ]
    elif "dependency" in cat:
        items = [
            ("Review advisory details and verify reachability", ["Confirm whether the vulnerable API in " + comp + " is actually imported and called.", "Check vendor release notes for a patched minor version."], "Avoids blind upgrades while prioritizing real exposure.", "high", "low"),
            ("Test dependency upgrade in an isolated branch", ["Bump package version in a feature branch.", "Run full unit/integration tests and static security scan before merging."], "Mitigates known CVE risk with controlled regression testing.", "medium", "medium"),
        ]
    else:
        items = [
            ("Inspect structured logs and error stack traces", ["Filter logs for " + comp + " around the detection timestamp.", "Group errors by HTTP status code and exception class.", "Correlate with upstream dependency timeouts."], "Turns raw symptoms into actionable fault locations.", "high", "low"),
            ("Verify recent deployments and environment variables", ["Check if any config or dependency update preceded the incident.", "Verify external service health and rate limits."], "Rules out common configuration-induced outages.", "medium", "low"),
            ("Reproduce and validate a safe fix in staging", ["Write a focused regression test reproducing the error.", "Have a developer review and approve the patch before rollout."], "Prevents repeat failures while maintaining human oversight.", "medium", "medium"),
        ]

    recs: list[dict[str, Any]] = []
    for title, steps, impact, priority, risk in items:
        recs.append({
            "id": f"REC-{uuid.uuid4().hex[:8].upper()}",
            "title": title,
            "action_steps": steps,
            "rationale": f"Suggested to investigate and address '{hyp_title}' grounded in {len(ev_ids)} evidence record(s).",
            "supporting_evidence_ids": ev_ids,
            "expected_impact": impact,
            "priority": priority,
            "risk_level": risk,
            "human_review_required": 1,
            "implemented": 0,
            "verification_status": "pending",
            "verification_notes": "",
        })
    return recs
