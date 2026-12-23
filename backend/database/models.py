"""Database schema & helpers for all 16 NEXORA AI tables."""

import json
from datetime import datetime, timezone
from database.connection import get_db


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'analyst',
    password_hash TEXT NOT NULL,
    permissions_json TEXT NOT NULL DEFAULT '["read","investigate","export_report"]',
    preferences_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS applications (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'connected',
    health_score REAL DEFAULT 100.0,
    health_status TEXT NOT NULL DEFAULT 'unknown',
    environment TEXT NOT NULL DEFAULT 'demo',
    is_demo INTEGER NOT NULL DEFAULT 0,
    primary_language TEXT DEFAULT 'Unknown',
    framework TEXT DEFAULT 'Unknown',
    frontend_tech TEXT DEFAULT 'Not detected',
    backend_tech TEXT DEFAULT 'Not detected',
    package_manager TEXT DEFAULT 'Not detected',
    database_integrations_json TEXT NOT NULL DEFAULT '[]',
    dependencies_json TEXT NOT NULL DEFAULT '[]',
    api_specs_json TEXT NOT NULL DEFAULT '[]',
    project_structure_json TEXT NOT NULL DEFAULT '[]',
    monitoring_available INTEGER NOT NULL DEFAULT 0,
    analysis_types_json TEXT NOT NULL DEFAULT '["source_code","runtime"]',
    read_only_verified INTEGER NOT NULL DEFAULT 1,
    last_scan_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS application_connections (
    id TEXT PRIMARY KEY,
    application_id TEXT NOT NULL,
    connection_type TEXT NOT NULL,
    target_url TEXT DEFAULT '',
    repository_ref TEXT DEFAULT '',
    branch TEXT DEFAULT 'main',
    auth_configured INTEGER NOT NULL DEFAULT 0,
    secret_ref_id TEXT,
    permission_scope TEXT NOT NULL DEFAULT 'READ_ONLY',
    status TEXT NOT NULL DEFAULT 'pending',
    status_message TEXT DEFAULT '',
    last_verified_at TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS application_components (
    id TEXT PRIMARY KEY,
    application_id TEXT NOT NULL,
    name TEXT NOT NULL,
    component_type TEXT NOT NULL,
    technology TEXT DEFAULT 'Unknown',
    status TEXT NOT NULL DEFAULT 'healthy',
    file_path TEXT DEFAULT '',
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS monitoring_sources (
    id TEXT PRIMARY KEY,
    application_id TEXT,
    source_type TEXT NOT NULL,
    name TEXT NOT NULL,
    endpoint_url TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'not_configured',
    is_demo INTEGER NOT NULL DEFAULT 0,
    read_only INTEGER NOT NULL DEFAULT 1,
    secret_ref_id TEXT,
    last_heartbeat_at TEXT,
    details_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS metrics_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    cpu_percent REAL,
    memory_percent REAL,
    disk_percent REAL,
    network_mbps REAL,
    api_latency_ms REAL,
    error_rate_percent REAL,
    availability_percent REAL,
    is_demo INTEGER NOT NULL DEFAULT 0,
    anomaly_flag INTEGER NOT NULL DEFAULT 0,
    source_label TEXT NOT NULL DEFAULT 'unavailable',
    FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS incidents (
    id TEXT PRIMARY KEY,
    application_id TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    plain_explanation TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL,
    severity TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    affected_component TEXT NOT NULL DEFAULT 'Unknown',
    detection_source TEXT NOT NULL DEFAULT 'system',
    finding_type TEXT NOT NULL DEFAULT 'observed_runtime_problem',
    is_demo INTEGER NOT NULL DEFAULT 0,
    initial_evidence_json TEXT NOT NULL DEFAULT '[]',
    timeline_json TEXT NOT NULL DEFAULT '[]',
    assigned_agents_json TEXT NOT NULL DEFAULT '[]',
    confidence_score REAL,
    detected_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS investigation_sessions (
    id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL,
    application_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'queued',
    current_stage TEXT NOT NULL DEFAULT 'initialized',
    progress_percent INTEGER NOT NULL DEFAULT 0,
    selected_agents_json TEXT NOT NULL DEFAULT '[]',
    missing_information_json TEXT NOT NULL DEFAULT '[]',
    llm_provider_used TEXT NOT NULL DEFAULT 'local_grounded',
    summary TEXT DEFAULT '',
    confidence_score REAL,
    confidence_explanation TEXT DEFAULT '',
    is_demo INTEGER NOT NULL DEFAULT 0,
    started_at TEXT NOT NULL,
    completed_at TEXT,
    FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE CASCADE,
    FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS agent_tasks (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    incident_id TEXT NOT NULL,
    application_id TEXT NOT NULL,
    agent_id TEXT NOT NULL,
    agent_name TEXT NOT NULL,
    agent_role TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'idle',
    current_task TEXT NOT NULL DEFAULT '',
    selection_reason TEXT NOT NULL DEFAULT '',
    input_summary_json TEXT NOT NULL DEFAULT '{}',
    progress_percent INTEGER NOT NULL DEFAULT 0,
    confidence_estimate REAL,
    started_at TEXT,
    completed_at TEXT,
    FOREIGN KEY (session_id) REFERENCES investigation_sessions(id) ON DELETE CASCADE,
    FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS agent_findings (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    task_id TEXT NOT NULL,
    incident_id TEXT NOT NULL,
    application_id TEXT NOT NULL,
    agent_id TEXT NOT NULL,
    agent_name TEXT NOT NULL,
    title TEXT NOT NULL,
    finding_text TEXT NOT NULL,
    finding_classification TEXT NOT NULL DEFAULT 'ai_hypothesis',
    severity TEXT NOT NULL DEFAULT 'medium',
    component TEXT NOT NULL DEFAULT 'Unknown',
    evidence_refs_json TEXT NOT NULL DEFAULT '[]',
    confidence REAL NOT NULL DEFAULT 0.5,
    created_at TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES investigation_sessions(id) ON DELETE CASCADE,
    FOREIGN KEY (task_id) REFERENCES agent_tasks(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS root_cause_hypotheses (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    incident_id TEXT NOT NULL,
    application_id TEXT NOT NULL,
    rank INTEGER NOT NULL,
    title TEXT NOT NULL,
    explanation TEXT NOT NULL,
    causal_chain_json TEXT NOT NULL DEFAULT '[]',
    contributing_factors_json TEXT NOT NULL DEFAULT '[]',
    supporting_evidence_ids_json TEXT NOT NULL DEFAULT '[]',
    affected_components_json TEXT NOT NULL DEFAULT '[]',
    confidence_score REAL NOT NULL DEFAULT 0.0,
    hypothesis_type TEXT NOT NULL DEFAULT 'possible_cause',
    is_primary INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES investigation_sessions(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS evidence_records (
    id TEXT PRIMARY KEY,
    session_id TEXT,
    incident_id TEXT NOT NULL,
    application_id TEXT NOT NULL,
    description TEXT NOT NULL,
    source_system TEXT NOT NULL,
    component TEXT NOT NULL DEFAULT 'Unknown',
    related_agent TEXT NOT NULL DEFAULT 'System',
    evidence_type TEXT NOT NULL,
    verification_status TEXT NOT NULL DEFAULT 'unverified',
    raw_snippet TEXT DEFAULT '',
    file_path TEXT DEFAULT '',
    line_number INTEGER,
    scanner_name TEXT DEFAULT '',
    quality_score REAL NOT NULL DEFAULT 0.5,
    is_demo INTEGER NOT NULL DEFAULT 0,
    observed_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS recommendations (
    id TEXT PRIMARY KEY,
    session_id TEXT,
    incident_id TEXT NOT NULL,
    application_id TEXT NOT NULL,
    title TEXT NOT NULL,
    action_steps_json TEXT NOT NULL DEFAULT '[]',
    rationale TEXT NOT NULL,
    supporting_evidence_ids_json TEXT NOT NULL DEFAULT '[]',
    expected_impact TEXT NOT NULL,
    priority TEXT NOT NULL DEFAULT 'medium',
    risk_level TEXT NOT NULL DEFAULT 'low',
    human_review_required INTEGER NOT NULL DEFAULT 1,
    implemented INTEGER NOT NULL DEFAULT 0,
    verification_status TEXT NOT NULL DEFAULT 'pending',
    verification_notes TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS verification_results (
    id TEXT PRIMARY KEY,
    session_id TEXT,
    incident_id TEXT NOT NULL,
    application_id TEXT NOT NULL,
    overall_status TEXT NOT NULL,
    confidence_score REAL NOT NULL,
    confidence_breakdown_json TEXT NOT NULL DEFAULT '{}',
    verified_claims_json TEXT NOT NULL DEFAULT '[]',
    conflicting_evidence_json TEXT NOT NULL DEFAULT '[]',
    missing_evidence_json TEXT NOT NULL DEFAULT '[]',
    recommendation_checks_json TEXT NOT NULL DEFAULT '[]',
    verified_at TEXT NOT NULL,
    FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS historical_incidents (
    id TEXT PRIMARY KEY,
    application_id TEXT NOT NULL,
    incident_id TEXT NOT NULL,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    severity TEXT NOT NULL,
    affected_component TEXT NOT NULL,
    root_cause_summary TEXT NOT NULL,
    keywords_json TEXT NOT NULL DEFAULT '[]',
    is_demo INTEGER NOT NULL DEFAULT 0,
    occurred_at TEXT NOT NULL,
    resolved_at TEXT,
    FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS chat_conversations (
    id TEXT PRIMARY KEY,
    application_id TEXT,
    incident_id TEXT,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    citations_json TEXT NOT NULL DEFAULT '[]',
    evidence_gap_flag INTEGER NOT NULL DEFAULT 0,
    provider_used TEXT DEFAULT 'local_grounded',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS security_audit_logs (
    id TEXT PRIMARY KEY,
    actor TEXT NOT NULL DEFAULT 'system',
    action TEXT NOT NULL,
    resource_type TEXT NOT NULL,
    resource_id TEXT DEFAULT '',
    outcome TEXT NOT NULL DEFAULT 'allowed',
    severity TEXT NOT NULL DEFAULT 'info',
    details TEXT NOT NULL DEFAULT '',
    ip_address TEXT DEFAULT 'local',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS secrets_vault (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    provider TEXT NOT NULL,
    encrypted_value TEXT NOT NULL,
    masked_preview TEXT NOT NULL,
    permission_scope TEXT NOT NULL DEFAULT 'READ_ONLY',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS generated_reports (
    id TEXT PRIMARY KEY,
    application_id TEXT NOT NULL,
    incident_id TEXT NOT NULL,
    session_id TEXT,
    title TEXT NOT NULL,
    file_name TEXT NOT NULL,
    file_path TEXT NOT NULL,
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE,
    FOREIGN KEY (incident_id) REFERENCES incidents(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS scan_history (
    id TEXT PRIMARY KEY,
    application_id TEXT NOT NULL,
    scan_type TEXT NOT NULL,
    scanner_engine TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'completed',
    files_indexed INTEGER NOT NULL DEFAULT 0,
    findings_count INTEGER NOT NULL DEFAULT 0,
    new_incidents_count INTEGER NOT NULL DEFAULT 0,
    deduplicated_count INTEGER NOT NULL DEFAULT 0,
    summary TEXT DEFAULT '',
    is_demo INTEGER NOT NULL DEFAULT 0,
    started_at TEXT NOT NULL,
    completed_at TEXT NOT NULL,
    FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_metrics_app_time ON metrics_snapshots(application_id, timestamp);
CREATE INDEX IF NOT EXISTS idx_incidents_app ON incidents(application_id);
CREATE INDEX IF NOT EXISTS idx_evidence_incident ON evidence_records(incident_id);
CREATE INDEX IF NOT EXISTS idx_tasks_session ON agent_tasks(session_id);
CREATE INDEX IF NOT EXISTS idx_findings_session ON agent_findings(session_id);
CREATE INDEX IF NOT EXISTS idx_scan_history_app ON scan_history(application_id, started_at);
"""


def _safe_add_column(conn, table: str, column: str, ddl: str) -> None:
    cols = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl};")


def init_db() -> None:
    with get_db() as conn:
        conn.executescript(SCHEMA_SQL)
        # Safe additive migrations for existing SQLite databases
        _safe_add_column(conn, "evidence_records", "file_path", "TEXT DEFAULT ''")
        _safe_add_column(conn, "evidence_records", "line_number", "INTEGER")
        _safe_add_column(conn, "evidence_records", "scanner_name", "TEXT DEFAULT ''")
        _safe_add_column(conn, "agent_findings", "data_sources_inspected_json", "TEXT NOT NULL DEFAULT '[]'")
        _safe_add_column(conn, "agent_findings", "limitations_json", "TEXT NOT NULL DEFAULT '[]'")
        # Triage verdict & human approval package fields
        _safe_add_column(conn, "incidents", "triage_verdict", "TEXT NOT NULL DEFAULT 'pending_review'")
        _safe_add_column(conn, "incidents", "triage_reason", "TEXT NOT NULL DEFAULT ''")
        _safe_add_column(conn, "incidents", "approval_status", "TEXT NOT NULL DEFAULT 'pending_review'")
        _safe_add_column(conn, "incidents", "approval_reviewer", "TEXT NOT NULL DEFAULT ''")
        _safe_add_column(conn, "incidents", "approval_note", "TEXT NOT NULL DEFAULT ''")
        _safe_add_column(conn, "incidents", "approval_decided_at", "TEXT")
        # Recommendation validation & rollback guidance
        _safe_add_column(conn, "recommendations", "validation_approach", "TEXT NOT NULL DEFAULT ''")
        _safe_add_column(conn, "recommendations", "rollback_considerations", "TEXT NOT NULL DEFAULT ''")


def jdump(val) -> str:
    return json.dumps(val, ensure_ascii=False)


def jload(val, default):
    if val is None or val == "":
        return default
    if isinstance(val, (list, dict)):
        return val
    try:
        return json.loads(val)
    except Exception:
        return default
