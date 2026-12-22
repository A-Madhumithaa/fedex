"""Shared loader returning full hydrated application and incident bundles."""

from database.connection import get_db, row_to_dict, rows_to_dicts
from database.models import jload
from services.prediction_service import find_similar_incidents


def hydrate_application(row: dict | None) -> dict | None:
    if not row:
        return None
    out = dict(row)
    out["is_demo"] = bool(out.get("is_demo"))
    out["monitoring_available"] = bool(out.get("monitoring_available"))
    out["read_only_verified"] = bool(out.get("read_only_verified", 1))
    out["database_integrations"] = jload(out.pop("database_integrations_json", "[]"), [])
    out["dependencies"] = jload(out.pop("dependencies_json", "[]"), [])
    out["api_specs"] = jload(out.pop("api_specs_json", "[]"), [])
    out["project_structure"] = jload(out.pop("project_structure_json", "[]"), [])
    out["analysis_types"] = jload(out.pop("analysis_types_json", "[]"), [])
    return out


def hydrate_incident(row: dict | None) -> dict | None:
    if not row:
        return None
    out = dict(row)
    out["is_demo"] = bool(out.get("is_demo"))
    out["initial_evidence"] = jload(out.pop("initial_evidence_json", "[]"), [])
    out["timeline"] = jload(out.pop("timeline_json", "[]"), [])
    out["assigned_agents"] = jload(out.pop("assigned_agents_json", "[]"), [])
    return out


def get_full_incident_bundle(incident_id: str) -> dict | None:
    with get_db() as conn:
        inc_row = row_to_dict(conn.execute("SELECT * FROM incidents WHERE id = ?", (incident_id,)).fetchone())
        if not inc_row:
            return None
        app_row = row_to_dict(conn.execute("SELECT * FROM applications WHERE id = ?", (inc_row["application_id"],)).fetchone())
        session_row = row_to_dict(
            conn.execute(
                "SELECT * FROM investigation_sessions WHERE incident_id = ? ORDER BY started_at DESC LIMIT 1",
                (incident_id,),
            ).fetchone()
        )
        raw_tasks = rows_to_dicts(
            conn.execute(
                "SELECT * FROM agent_tasks WHERE incident_id = ? AND session_id = ? ORDER BY started_at ASC",
                (incident_id, session_row["id"]),
            ).fetchall()
        ) if session_row else []
        seen_task_agents: set[str] = set()
        tasks = []
        for t in raw_tasks:
            ak = (t.get("agent_id") or "").strip().lower()
            if ak not in seen_task_agents:
                seen_task_agents.add(ak)
                tasks.append(t)

        raw_findings = rows_to_dicts(
            conn.execute(
                "SELECT * FROM agent_findings WHERE incident_id = ? AND session_id = ? ORDER BY created_at ASC",
                (incident_id, session_row["id"]),
            ).fetchall()
        ) if session_row else []
        seen_finding_agents: set[str] = set()
        findings = []
        for f in raw_findings:
            ak = (f.get("agent_id") or "").strip().lower()
            if ak not in seen_finding_agents:
                seen_finding_agents.add(ak)
                findings.append(f)

        raw_hypotheses = rows_to_dicts(
            conn.execute(
                "SELECT * FROM root_cause_hypotheses WHERE incident_id = ? AND session_id = ? ORDER BY rank ASC",
                (incident_id, session_row["id"]),
            ).fetchall()
        ) if session_row else []
        seen_hyp_titles: set[str] = set()
        hypotheses = []
        for h in raw_hypotheses:
            hk = (h.get("title") or "").strip().lower()
            if hk not in seen_hyp_titles:
                seen_hyp_titles.add(hk)
                hypotheses.append(h)

        raw_evidence = rows_to_dicts(
            conn.execute(
                """SELECT * FROM evidence_records
                   WHERE incident_id = ? AND (session_id IS NULL OR session_id = '' OR session_id = ?)
                   ORDER BY created_at ASC""",
                (incident_id, session_row["id"]),
            ).fetchall()
        ) if session_row else rows_to_dicts(
            conn.execute("SELECT * FROM evidence_records WHERE incident_id = ? ORDER BY created_at ASC", (incident_id,)).fetchall()
        )
        seen_ev_keys: set[tuple] = set()
        evidence = []
        for ev in raw_evidence:
            ek = (
                (ev.get("description") or "").strip().lower(),
                (ev.get("component") or "").strip().lower(),
                (ev.get("file_path") or "").strip().lower(),
                ev.get("line_number"),
            )
            if ek not in seen_ev_keys:
                seen_ev_keys.add(ek)
                evidence.append(ev)
        raw_recommendations = rows_to_dicts(
            conn.execute(
                """SELECT * FROM recommendations
                   WHERE incident_id = ? AND session_id = ?
                   ORDER BY CASE priority WHEN 'critical' THEN 1 WHEN 'high' THEN 2 WHEN 'medium' THEN 3 ELSE 4 END, created_at DESC""",
                (incident_id, session_row["id"]),
            ).fetchall()
        ) if session_row else []
        # Deduplicate defensively by normalized title while preserving priority order
        seen_rec_titles: set[str] = set()
        recommendations = []
        for rec in raw_recommendations:
            key = (rec.get("title") or "").strip().lower()
            if key and key not in seen_rec_titles:
                seen_rec_titles.add(key)
                recommendations.append(rec)
        verification_row = row_to_dict(
            conn.execute("SELECT * FROM verification_results WHERE incident_id = ? ORDER BY verified_at DESC LIMIT 1", (incident_id,)).fetchone()
        )

    inc = hydrate_incident(inc_row)
    app = hydrate_application(app_row)

    if session_row:
        session_row["selected_agents"] = jload(session_row.pop("selected_agents_json", "[]"), [])
        session_row["missing_information"] = jload(session_row.pop("missing_information_json", "[]"), [])
        session_row["is_demo"] = bool(session_row.get("is_demo"))

    for t in tasks:
        t["input_summary"] = jload(t.pop("input_summary_json", "{}"), {})
    for f in findings:
        f["evidence_refs"] = jload(f.pop("evidence_refs_json", "[]"), [])
        f["data_sources_inspected"] = jload(f.pop("data_sources_inspected_json", "[]"), [])
        f["limitations"] = jload(f.pop("limitations_json", "[]"), [])
    for h in hypotheses:
        h["causal_chain"] = jload(h.pop("causal_chain_json", "[]"), [])
        h["contributing_factors"] = jload(h.pop("contributing_factors_json", "[]"), [])
        h["supporting_evidence_ids"] = jload(h.pop("supporting_evidence_ids_json", "[]"), [])
        h["affected_components"] = jload(h.pop("affected_components_json", "[]"), [])
        h["is_primary"] = bool(h.get("is_primary"))
    for e in evidence:
        e["is_demo"] = bool(e.get("is_demo"))
    for r in recommendations:
        r["action_steps"] = jload(r.pop("action_steps_json", "[]"), [])
        r["supporting_evidence_ids"] = jload(r.pop("supporting_evidence_ids_json", "[]"), [])
        r["human_review_required"] = bool(r.get("human_review_required", 1))
        r["implemented"] = bool(r.get("implemented", 0))

    verification = None
    if verification_row:
        verification = dict(verification_row)
        verification["confidence_breakdown"] = jload(verification.pop("confidence_breakdown_json", "{}"), {})
        verification["verified_claims"] = jload(verification.pop("verified_claims_json", "[]"), [])
        verification["conflicting_evidence"] = jload(verification.pop("conflicting_evidence_json", "[]"), [])
        verification["missing_evidence"] = jload(verification.pop("missing_evidence_json", "[]"), [])
        verification["recommendation_checks"] = jload(verification.pop("recommendation_checks_json", "[]"), [])

    similar = find_similar_incidents(inc, application_id=app["id"] if app else None, limit=5)

    return {
        "application": app,
        "incident": inc,
        "session": session_row,
        "agent_tasks": tasks,
        "agent_findings": findings,
        "hypotheses": hypotheses,
        "evidence": evidence,
        "recommendations": recommendations,
        "verification": verification,
        "similar_incidents": similar,
    }
