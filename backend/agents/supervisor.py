"""NEXORA Supervisor Agent – Intelligent Multi-Agent Orchestrator.

Routes ONLY relevant specialist agents based on:
- Application tech stack and available data sources
- Incident category, title, and affected component
Executes specialist agents cleanly, persists structured outputs, triggers root-cause
hypothesis generation, advisory recommendations, and transparent evidence verification.
"""

import asyncio
from typing import Any
import uuid

from agents.base import AgentContext, SpecialistAgent
from agents.code_analysis_agent import CodeAnalysisAgent
from agents.bug_detection_agent import BugDetectionAgent
from agents.cpu_agent import CpuAgent
from agents.memory_agent import MemoryAgent
from agents.disk_agent import DiskAgent
from agents.network_agent import NetworkAgent
from agents.process_log_agent import ProcessLogAgent
from agents.api_agent import ApiAgent
from agents.database_agent import DatabaseAgent
from agents.security_agent import SecurityAgent
from agents.dependency_agent import DependencyAgent
from agents.service_health_agent import ServiceHealthAgent
from agents.dependency_change_agent import DependencyChangeAgent
from agents.verifier_agent import VerifierAgent

from database.connection import get_db, row_to_dict, rows_to_dicts
from database.models import jdump, jload, utc_now
from services.llm_service import get_active_llm_provider
from services.recommendation_engine import generate_recommendations
from services.root_cause_engine import build_root_cause_hypotheses
from services.verification_service import verify_investigation
from services.websocket_manager import ws_manager
from security.audit import log_audit_event


AGENT_REGISTRY: dict[str, SpecialistAgent] = {
    a.agent_id: a
    for a in [
        CodeAnalysisAgent(),
        BugDetectionAgent(),
        CpuAgent(),
        MemoryAgent(),
        DiskAgent(),
        NetworkAgent(),
        ProcessLogAgent(),
        ApiAgent(),
        DatabaseAgent(),
        SecurityAgent(),
        DependencyAgent(),
        ServiceHealthAgent(),
        DependencyChangeAgent(),
        VerifierAgent(),
    ]
}


def get_agent_catalog() -> list[dict[str, str]]:
    items = [
        {
            "agent_id": "supervisor",
            "agent_name": "Supervisor Agent",
            "role": "Central Orchestrator",
            "purpose": "Selects relevant specialist agents, coordinates parallel tasks, collects evidence, and triggers root-cause & verification.",
        }
    ]
    for agent in AGENT_REGISTRY.values():
        items.append({
            "agent_id": agent.agent_id,
            "agent_name": agent.agent_name,
            "role": agent.role,
            "purpose": agent.purpose,
        })
    return items


def select_relevant_agents(incident: dict[str, Any], app: dict[str, Any]) -> list[tuple[SpecialistAgent, str]]:
    """Smart, context-aware routing — activates ONLY relevant specialist agents."""
    cat = (incident.get("category") or "").lower()
    text = f"{incident.get('title', '')} {incident.get('description', '')} {incident.get('affected_component', '')}".lower()
    selected: dict[str, str] = {}

    def add(agent_id: str, reason: str) -> None:
        if agent_id not in selected and agent_id in AGENT_REGISTRY:
            selected[agent_id] = reason

    if "cpu" in text:
        add("cpu_agent", "Incident explicitly involves high CPU utilization.")
        add("process_log_agent", "Checks busy processes and runtime exceptions during CPU spike.")
        add("service_health_agent", "Measures service availability impact.")
        add("dependency_change_agent", "Correlates recent releases with CPU onset.")
    elif "memory" in text or "leak" in text or "oom" in text:
        add("memory_agent", "Incident involves elevated memory consumption or leak suspicion.")
        add("process_log_agent", "Inspects GC warnings and OOM logs.")
        add("service_health_agent", "Checks service health & restart exposure.")
        add("dependency_change_agent", "Checks recent changes introducing memory retention.")
    elif "disk" in text or "storage" in text:
        add("disk_agent", "Incident involves disk utilization or storage I/O.")
        add("process_log_agent", "Checks log bloat or disk write failures.")
        add("service_health_agent", "Evaluates availability impact.")
    elif "security" in cat or "secret" in text or "sql" in text or "eval" in text or "injection" in text:
        add("security_agent", "Evaluates security weakness and exposure scope.")
        add("code_analysis_agent", "Inspects flagged source pattern in read-only mode.")
        add("dependency_agent", "Cross-checks related package vulnerabilities.")
    elif "dependency" in cat or "cve" in text or "package" in text or "outdated" in text:
        add("dependency_agent", "Audits declared dependencies against advisories.")
        add("security_agent", "Evaluates security severity and safe remediation priority.")
        add("code_analysis_agent", "Checks project structure where package is referenced.")
    elif "database" in cat or "query" in text or "postgres" in text or "mongo" in text or "mysql" in text:
        add("database_agent", "Investigates DB query latency and connection pool contention.")
        add("api_agent", "Checks cascading API latency and error impact.")
        add("process_log_agent", "Correlates DB timeout logs.")
        add("service_health_agent", "Checks service degradation.")
    elif "api" in cat or "http" in text or "latency" in text or "timeout" in text or "500" in text or "502" in text:
        add("api_agent", "Investigates HTTP errors, latency, and endpoint availability.")
        add("network_agent", "Checks connectivity and network delay indicators.")
        add("process_log_agent", "Correlates server-side exceptions.")
        add("service_health_agent", "Assesses user-facing availability.")
    elif "network" in cat:
        add("network_agent", "Investigates network errors and connectivity.")
        add("api_agent", "Checks endpoint timeouts.")
        add("service_health_agent", "Evaluates availability impact.")
    elif "bug" in cat or "exception" in cat or "functional" in cat or "runtime" in cat:
        add("code_analysis_agent", "Reviews static source patterns.")
        add("bug_detection_agent", "Analyzes suspicious logic and unhandled fault paths.")
        add("process_log_agent", "Correlates runtime exception logs.")
    else:
        # Balanced default for mixed/configuration issues
        add("code_analysis_agent", "Reviews configuration and code markers.")
        add("service_health_agent", "Checks current application health impact.")
        add("process_log_agent", "Inspects logs for matching error events.")
        add("dependency_change_agent", "Checks recent change correlation.")

    # Always include Verifier Agent as the final quality gate
    add("verifier_agent", "Audits evidence consistency, missing data, and recommendation safety.")

    return [(AGENT_REGISTRY[aid], reason) for aid, reason in selected.items()]


def _load_app_dict(app_id: str) -> dict[str, Any] | None:
    with get_db() as conn:
        row = row_to_dict(conn.execute("SELECT * FROM applications WHERE id = ?", (app_id,)).fetchone())
    if not row:
        return None
    row["database_integrations"] = jload(row.get("database_integrations_json"), [])
    row["dependencies"] = jload(row.get("dependencies_json"), [])
    row["api_specs"] = jload(row.get("api_specs_json"), [])
    row["project_structure"] = jload(row.get("project_structure_json"), [])
    row["analysis_types"] = jload(row.get("analysis_types_json"), [])
    row["is_demo"] = bool(row.get("is_demo"))
    row["monitoring_available"] = bool(row.get("monitoring_available"))
    return row


def _load_incident_dict(inc_id: str) -> dict[str, Any] | None:
    with get_db() as conn:
        row = row_to_dict(conn.execute("SELECT * FROM incidents WHERE id = ?", (inc_id,)).fetchone())
    if not row:
        return None
    row["initial_evidence"] = jload(row.get("initial_evidence_json"), [])
    row["timeline"] = jload(row.get("timeline_json"), [])
    row["assigned_agents"] = jload(row.get("assigned_agents_json"), [])
    row["is_demo"] = bool(row.get("is_demo"))
    return row


async def run_investigation(incident_id: str, focus_note: str = "", actor: str = "analyst", fast_mode: bool = False) -> dict[str, Any]:
    """Runs the complete end-to-end multi-agent investigation workflow."""
    incident = _load_incident_dict(incident_id)
    if not incident:
        raise ValueError(f"Incident {incident_id} not found")
    app = _load_app_dict(incident["application_id"])
    if not app:
        raise ValueError(f"Application {incident['application_id']} not found")

    # Fetch latest metric snapshot & pre-existing evidence
    with get_db() as conn:
        latest_m = row_to_dict(
            conn.execute(
                "SELECT * FROM metrics_snapshots WHERE application_id = ? ORDER BY timestamp DESC LIMIT 1",
                (app["id"],),
            ).fetchone()
        )
        existing_ev = rows_to_dicts(
            conn.execute(
                "SELECT * FROM evidence_records WHERE incident_id = ? ORDER BY created_at ASC",
                (incident_id,),
            ).fetchall()
        )

    routed = select_relevant_agents(incident, app)
    selected_ids = [a.agent_id for a, _ in routed]
    llm_info = get_active_llm_provider()
    session_id = f"SES-{uuid.uuid4().hex[:8].upper()}"
    now = utc_now()

    with get_db() as conn:
        conn.execute(
            """INSERT INTO investigation_sessions
               (id, incident_id, application_id, status, current_stage, progress_percent,
                selected_agents_json, missing_information_json, llm_provider_used, summary,
                confidence_score, confidence_explanation, is_demo, started_at, completed_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                session_id,
                incident_id,
                app["id"],
                "running",
                "routing_agents",
                12,
                jdump(selected_ids),
                jdump([]),
                llm_info["provider"],
                "",
                None,
                "",
                int(incident["is_demo"]),
                now,
                None,
            ),
        )
        task_ids: dict[str, str] = {}
        for agent, reason in routed:
            tid = f"TSK-{uuid.uuid4().hex[:8].upper()}"
            task_ids[agent.agent_id] = tid
            conn.execute(
                """INSERT INTO agent_tasks
                   (id, session_id, incident_id, application_id, agent_id, agent_name, agent_role,
                    status, current_task, selection_reason, input_summary_json, progress_percent,
                    confidence_estimate, started_at, completed_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    tid,
                    session_id,
                    incident_id,
                    app["id"],
                    agent.agent_id,
                    agent.agent_name,
                    agent.role,
                    "assigned",
                    f"Awaiting Supervisor dispatch for {incident['affected_component']}",
                    reason,
                    jdump({"incident_id": incident_id, "application_id": app["id"], "has_metrics": latest_m is not None}),
                    5,
                    None,
                    now,
                    None,
                ),
            )
        timeline = list(incident["timeline"])
        timeline.append({
            "timestamp": now,
            "stage": "investigation_started",
            "title": "Supervisor Routed Specialist Agents",
            "detail": f"Selected {len(routed)} relevant agent(s): {', '.join(a.agent_name for a, _ in routed)}.",
            "actor": "Supervisor Agent",
        })
        conn.execute(
            "UPDATE incidents SET status = 'investigating', assigned_agents_json = ?, timeline_json = ?, updated_at = ? WHERE id = ?",
            (jdump(selected_ids), jdump(timeline), now, incident_id),
        )

    await ws_manager.broadcast(
        "investigation_update",
        {"session_id": session_id, "incident_id": incident_id, "stage": "routing_agents", "progress": 15, "selected_agents": selected_ids},
    )

    ctx = AgentContext(
        session_id=session_id,
        incident=incident,
        application=app,
        latest_metrics=latest_m,
        existing_evidence=existing_ev,
        focus_note=focus_note,
    )

    specialist_results: list[dict[str, Any]] = []
    # Run non-verifier specialists in parallel first, then verifier
    non_verifier = [(a, r) for a, r in routed if a.agent_id != "verifier_agent"]
    verifier_pair = [(a, r) for a, r in routed if a.agent_id == "verifier_agent"]

    async def _execute_one(agent: SpecialistAgent) -> dict[str, Any]:
        tid = task_ids[agent.agent_id]
        with get_db() as conn:
            conn.execute("UPDATE agent_tasks SET status = 'running', progress_percent = 50 WHERE id = ?", (tid,))
        await ws_manager.broadcast(
            "agent_status",
            {"session_id": session_id, "incident_id": incident_id, "agent_id": agent.agent_id, "status": "running", "progress": 50},
        )
        if not fast_mode:
            await asyncio.sleep(0.08)
        result = agent.analyze(ctx)
        done_ts = utc_now()
        f = result["finding"]
        ev = result["evidence"]
        ev_status = ev["verification_status"]
        task_status = "waiting_for_evidence" if ev_status == "insufficient_evidence" else "completed"
        with get_db() as conn:
            conn.execute(
                "UPDATE agent_tasks SET status = ?, current_task = ?, progress_percent = 100, confidence_estimate = ?, completed_at = ? WHERE id = ?",
                (task_status, result["task_description"], f["confidence"], done_ts, tid),
            )
            sources_inspected = [ev["source_system"]]
            if ctx.latest_metrics:
                sources_inspected.append(ctx.latest_metrics.get("source_label", "runtime_metrics"))
            limitations = []
            if ev_status == "insufficient_evidence":
                limitations.append("Required live telemetry or source manifest was unavailable for this specialist.")
            if not app.get("monitoring_available"):
                limitations.append("External Prometheus/OpenTelemetry stream not connected.")
            conn.execute(
                """INSERT INTO agent_findings
                   (id, session_id, task_id, incident_id, application_id, agent_id, agent_name,
                    title, finding_text, finding_classification, severity, component, evidence_refs_json,
                    data_sources_inspected_json, limitations_json, confidence, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    f"FND-{uuid.uuid4().hex[:8].upper()}",
                    session_id,
                    tid,
                    incident_id,
                    app["id"],
                    agent.agent_id,
                    agent.agent_name,
                    f["title"],
                    f["finding_text"],
                    f["finding_classification"],
                    f["severity"],
                    f["component"],
                    jdump(f["evidence_refs"]),
                    jdump(sources_inspected),
                    jdump(limitations),
                    f["confidence"],
                    done_ts,
                ),
            )
            conn.execute(
                """INSERT INTO evidence_records
                   (id, session_id, incident_id, application_id, description, source_system, component,
                    related_agent, evidence_type, verification_status, raw_snippet, file_path, line_number,
                    scanner_name, quality_score, is_demo, observed_at, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    ev["id"],
                    session_id,
                    incident_id,
                    app["id"],
                    ev["description"],
                    ev["source_system"],
                    ev["component"],
                    ev["related_agent"],
                    ev["evidence_type"],
                    ev_status,
                    ev["raw_snippet"],
                    ev.get("file_path", ""),
                    ev.get("line_number"),
                    ev.get("scanner_name", ev["source_system"]),
                    ev["quality_score"],
                    int(incident["is_demo"]),
                    done_ts,
                    done_ts,
                ),
            )
        await ws_manager.broadcast(
            "agent_status",
            {"session_id": session_id, "incident_id": incident_id, "agent_id": agent.agent_id, "status": task_status, "progress": 100},
        )
        return result

    parallel_res = await asyncio.gather(*[_execute_one(a) for a, _ in non_verifier])
    specialist_results.extend(parallel_res)

    # Refresh evidence for verifier context
    with get_db() as conn:
        all_ev = rows_to_dicts(conn.execute("SELECT * FROM evidence_records WHERE incident_id = ?", (incident_id,)).fetchall())
    ctx.existing_evidence = all_ev
    for v_agent, _ in verifier_pair:
        specialist_results.append(await _execute_one(v_agent))

    # Reload persisted findings & evidence for RCA + Verification
    with get_db() as conn:
        all_ev = rows_to_dicts(conn.execute("SELECT * FROM evidence_records WHERE incident_id = ? ORDER BY created_at ASC", (incident_id,)).fetchall())
        all_findings = rows_to_dicts(conn.execute("SELECT * FROM agent_findings WHERE session_id = ? ORDER BY created_at ASC", (session_id,)).fetchall())

    hypotheses = build_root_cause_hypotheses(incident, app, all_findings, all_ev)
    recommendations = generate_recommendations(incident, hypotheses[0] if hypotheses else None, all_ev)
    verification = verify_investigation(incident, app, all_ev, all_findings, hypotheses, recommendations)

    # Sync recommendation verification checks back
    rec_check_map = {c["recommendation_id"]: c for c in verification["recommendation_checks"]}
    for r in recommendations:
        chk = rec_check_map.get(r["id"])
        if chk:
            r["verification_status"] = chk["status"]
            r["verification_notes"] = chk["notes"]

    end_ts = utc_now()
    summary = (
        f"Supervisor coordinated {len(routed)} specialist agents for {incident_id}. "
        f"Primary hypothesis: {hypotheses[0]['title'] if hypotheses else 'Insufficient data'}. "
        f"Evidence-based confidence: {round(verification['confidence_score'] * 100)}% ({verification['overall_status'].replace('_', ' ')})."
    )

    with get_db() as conn:
        for h in hypotheses:
            conn.execute(
                """INSERT INTO root_cause_hypotheses
                   (id, session_id, incident_id, application_id, rank, title, explanation, causal_chain_json,
                    contributing_factors_json, supporting_evidence_ids_json, affected_components_json,
                    confidence_score, hypothesis_type, is_primary, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    h["id"], session_id, incident_id, app["id"], h["rank"], h["title"], h["explanation"],
                    jdump(h["causal_chain"]), jdump(h["contributing_factors"]), jdump(h["supporting_evidence_ids"]),
                    jdump(h["affected_components"]), h["confidence_score"], h["hypothesis_type"], h["is_primary"], end_ts,
                ),
            )
        for r in recommendations:
            conn.execute(
                """INSERT INTO recommendations
                   (id, session_id, incident_id, application_id, title, action_steps_json, rationale,
                    supporting_evidence_ids_json, expected_impact, priority, risk_level,
                    validation_approach, rollback_considerations,
                    human_review_required, implemented, verification_status, verification_notes, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    r["id"], session_id, incident_id, app["id"], r["title"], jdump(r["action_steps"]), r["rationale"],
                    jdump(r["supporting_evidence_ids"]), r["expected_impact"], r["priority"], r["risk_level"],
                    r.get("validation_approach", ""), r.get("rollback_considerations", ""),
                    r["human_review_required"], 0, r["verification_status"], r["verification_notes"], end_ts,
                ),
            )
        conn.execute(
            """INSERT INTO verification_results
               (id, session_id, incident_id, application_id, overall_status, confidence_score,
                confidence_breakdown_json, verified_claims_json, conflicting_evidence_json,
                missing_evidence_json, recommendation_checks_json, verified_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                verification["id"], session_id, incident_id, app["id"], verification["overall_status"],
                verification["confidence_score"], jdump(verification["confidence_breakdown"]),
                jdump(verification["verified_claims"]), jdump(verification["conflicting_evidence"]),
                jdump(verification["missing_evidence"]), jdump(verification["recommendation_checks"]), end_ts,
            ),
        )
        conn.execute(
            """UPDATE investigation_sessions
               SET status = 'completed', current_stage = 'verified', progress_percent = 100,
                   missing_information_json = ?, summary = ?, confidence_score = ?,
                   confidence_explanation = ?, completed_at = ?
               WHERE id = ?""",
            (
                jdump(verification["missing_evidence"]),
                summary,
                verification["confidence_score"],
                f"Calculated transparently from evidence volume, source diversity, quality, and agent corroboration ({verification['overall_status']}).",
                end_ts,
                session_id,
            ),
        )
        timeline.append({
            "timestamp": end_ts,
            "stage": "verified",
            "title": "Investigation & Verification Completed",
            "detail": summary,
            "actor": "Verifier Agent",
        })
        conn.execute(
            """UPDATE incidents
               SET status = 'investigating', confidence_score = ?, triage_verdict = ?, triage_reason = ?,
                   approval_status = CASE WHEN approval_status = 'sent_back' THEN 'pending_review' ELSE approval_status END,
                   timeline_json = ?, updated_at = ?
               WHERE id = ?""",
            (
                verification["confidence_score"],
                verification.get("triage_verdict", "likely_real"),
                verification.get("triage_reason", ""),
                jdump(timeline),
                end_ts,
                incident_id,
            ),
        )
        # Add to incident memory if not already recorded
        exists_hist = conn.execute("SELECT 1 FROM historical_incidents WHERE incident_id = ?", (incident_id,)).fetchone()
        if not exists_hist:
            conn.execute(
                """INSERT INTO historical_incidents
                   (id, application_id, incident_id, title, category, severity, affected_component,
                    root_cause_summary, keywords_json, is_demo, occurred_at, resolved_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    f"HIS-{uuid.uuid4().hex[:8].upper()}", app["id"], incident_id, incident["title"],
                    incident["category"], incident["severity"], incident["affected_component"],
                    hypotheses[0]["title"] if hypotheses else "Pending review",
                    jdump([incident["category"].lower(), incident["affected_component"].lower()]),
                    int(incident["is_demo"]), incident["detected_at"], None,
                ),
            )

    log_audit_event(
        actor=actor,
        action="run_multi_agent_investigation",
        resource_type="incident",
        resource_id=incident_id,
        details=f"Session {session_id} completed read-only investigation with {len(routed)} agents (conf {round(verification['confidence_score']*100)}%).",
    )
    await ws_manager.broadcast(
        "investigation_complete",
        {"session_id": session_id, "incident_id": incident_id, "confidence_score": verification["confidence_score"], "status": verification["overall_status"]},
    )

    return {
        "session_id": session_id,
        "incident_id": incident_id,
        "status": "completed",
        "selected_agents": selected_ids,
        "confidence_score": verification["confidence_score"],
        "verification_status": verification["overall_status"],
        "triage_verdict": verification.get("triage_verdict", "likely_real"),
        "triage_reason": verification.get("triage_reason", ""),
        "summary": summary,
    }
