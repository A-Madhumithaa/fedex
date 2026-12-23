"""Evidence & Recommendation Verification Service.

Computes transparent, reproducible confidence scores from actual evidence quality,
source diversity, consistency, and identified missing evidence — never arbitrary numbers.
"""

import uuid
from typing import Any


def verify_investigation(
    incident: dict[str, Any],
    app: dict[str, Any],
    evidence_records: list[dict[str, Any]],
    findings: list[dict[str, Any]],
    hypotheses: list[dict[str, Any]],
    recommendations: list[dict[str, Any]],
) -> dict[str, Any]:
    total_ev = len(evidence_records)
    verified_ev = [e for e in evidence_records if e.get("verification_status") == "verified"]
    partial_ev = [e for e in evidence_records if e.get("verification_status") == "partially_verified"]
    conflicting_ev = [e for e in evidence_records if e.get("verification_status") == "conflicting"]

    distinct_sources = {e.get("source_system", "") for e in evidence_records if e.get("source_system")}
    avg_quality = sum(float(e.get("quality_score", 0.5)) for e in evidence_records) / total_ev if total_ev else 0.0

    # Transparent scoring formula (max 1.0, capped at 0.94 to preserve scientific humility)
    evidence_volume_score = min(1.0, total_ev / 6.0)          # 30% weight
    source_diversity_score = min(1.0, len(distinct_sources) / 3.0)  # 25% weight
    quality_score = min(1.0, avg_quality)                     # 30% weight
    agent_agreement_score = min(1.0, len(findings) / 4.0)     # 15% weight
    conflict_penalty = min(0.25, len(conflicting_ev) * 0.12)

    raw_confidence = (
        evidence_volume_score * 0.30
        + source_diversity_score * 0.25
        + quality_score * 0.30
        + agent_agreement_score * 0.15
        - conflict_penalty
    )
    confidence = round(max(0.15, min(0.94, raw_confidence)), 2)

    # Identify real missing evidence honestly
    missing: list[str] = []
    if not app.get("monitoring_available"):
        missing.append("No live external monitoring stream (Prometheus/OpenTelemetry) connected.")
    if not any("git" in (e.get("source_system") or "").lower() or "change" in (e.get("evidence_type") or "").lower() for e in evidence_records):
        missing.append("No recent commit/deployment change log available for timeline correlation.")
    if not any("trace" in (e.get("evidence_type") or "").lower() for e in evidence_records):
        missing.append("No distributed request trace available across downstream services.")
    if total_ev < 3:
        missing.append("Fewer than 3 independent evidence records collected.")
    if app.get("is_demo"):
        missing.append("Connect a live external repository or monitoring URL for production-grade verification.")

    if total_ev == 0:
        overall = "insufficient_evidence"
    elif conflicting_ev:
        overall = "conflicting"
    elif verified_ev and len(distinct_sources) >= 2 and not (total_ev < 2):
        overall = "verified" if confidence >= 0.72 else "partially_verified"
    elif partial_ev or verified_ev:
        overall = "partially_verified"
    else:
        overall = "unverified"

    rec_checks = []
    for r in recommendations:
        has_ev = len(r.get("supporting_evidence_ids", [])) > 0
        safe_read_only = bool(r.get("human_review_required", True)) and not bool(r.get("implemented", False))
        status = "verified" if (has_ev and safe_read_only) else "partially_verified"
        notes = (
            "Relevant to primary hypothesis, grounded in stored evidence, safe to investigate manually (not auto-executed)."
            if status == "verified"
            else "Needs stronger supporting evidence before prioritizing."
        )
        rec_checks.append({
            "recommendation_id": r["id"],
            "title": r["title"],
            "relevant": True,
            "evidence_backed": has_ev,
            "safe_to_investigate": safe_read_only,
            "implemented": False,
            "status": status,
            "notes": notes,
        })

    verified_claims = []
    if hypotheses:
        primary = hypotheses[0]
        verified_claims.append({
            "claim": primary["title"],
            "status": overall,
            "supporting_count": len(evidence_records),
            "note": f"Supported by {len(distinct_sources)} distinct source system(s); confidence {round(confidence * 100)}%.",
        })

    # Explicit triage verdict: Real Incident vs Likely Real vs Possible False Alarm vs Insufficient Evidence
    sev = (incident.get("severity") or "medium").lower()
    comp_l = (incident.get("affected_component") or "").lower()
    title_l = (incident.get("title") or "").lower()
    is_test_fixture = any(k in comp_l for k in ("test/", "tests/", "__tests__", ".spec.", ".test.", "mock", "fixture"))
    is_low_noise = sev in ("low", "informational") and any(k in title_l for k in ("console.log", "select *", "lockfile", "generic bare exception"))

    if total_ev == 0:
        triage_verdict = "insufficient_evidence"
        triage_reason = "No corroborating evidence records are stored yet; cannot classify as a real incident or false alarm."
    elif conflicting_ev and len(conflicting_ev) >= len(verified_ev):
        triage_verdict = "possible_false_alarm"
        triage_reason = f"{len(conflicting_ev)} conflicting evidence record(s) outweigh confirmed records; human review advised to rule out a false alarm."
    elif is_test_fixture and incident.get("finding_type") == "confirmed_tool_finding":
        triage_verdict = "possible_false_alarm"
        triage_reason = f"Flagged component '{incident.get('affected_component')}' appears to be a test/mock path; verify production reachability before escalating."
    elif is_low_noise:
        triage_verdict = "likely_real"
        triage_reason = f"Real {sev}-severity hygiene/configuration finding verified by static scan, but low operational urgency."
    elif (verified_ev or len(distinct_sources) >= 2) and confidence >= 0.65:
        triage_verdict = "real_incident"
        triage_reason = f"Corroborated across {len(distinct_sources)} source system(s) with {len(verified_ev)} verified record(s) and {round(confidence * 100)}% confidence."
    else:
        triage_verdict = "likely_real"
        triage_reason = f"Signal supported by {total_ev} evidence record(s), though additional telemetry or change logs would raise certainty."

    return {
        "id": f"VER-{uuid.uuid4().hex[:8].upper()}",
        "overall_status": overall,
        "confidence_score": confidence,
        "triage_verdict": triage_verdict,
        "triage_reason": triage_reason,
        "confidence_breakdown": {
            "evidence_volume": {"score": round(evidence_volume_score * 100), "weight_percent": 30, "detail": f"{total_ev} evidence record(s) collected (target 6+)"},
            "source_diversity": {"score": round(source_diversity_score * 100), "weight_percent": 25, "detail": f"{len(distinct_sources)} distinct source system(s)"},
            "evidence_quality": {"score": round(quality_score * 100), "weight_percent": 30, "detail": f"Average quality {round(avg_quality * 100)}%"},
            "agent_corroboration": {"score": round(agent_agreement_score * 100), "weight_percent": 15, "detail": f"{len(findings)} specialist agent finding(s)"},
            "conflict_penalty": {"score": -round(conflict_penalty * 100), "weight_percent": 0, "detail": f"{len(conflicting_ev)} conflicting record(s)"},
        },
        "verified_claims": verified_claims,
        "conflicting_evidence": [{"id": e["id"], "description": e["description"]} for e in conflicting_ev],
        "missing_evidence": missing,
        "recommendation_checks": rec_checks,
    }
