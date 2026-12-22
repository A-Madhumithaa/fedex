"""Security audit logging utility."""

import uuid
from database.connection import get_db, rows_to_dicts
from database.models import utc_now


def log_audit_event(
    action: str,
    resource_type: str,
    details: str,
    actor: str = "system",
    resource_id: str = "",
    outcome: str = "allowed",
    severity: str = "info",
    ip_address: str = "local",
) -> dict:
    event_id = f"AUD-{uuid.uuid4().hex[:8].upper()}"
    now = utc_now()
    with get_db() as conn:
        conn.execute(
            """INSERT INTO security_audit_logs
               (id, actor, action, resource_type, resource_id, outcome, severity, details, ip_address, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (event_id, actor, action, resource_type, resource_id, outcome, severity, details, ip_address, now),
        )
    return {
        "id": event_id,
        "actor": actor,
        "action": action,
        "resource_type": resource_type,
        "resource_id": resource_id,
        "outcome": outcome,
        "severity": severity,
        "details": details,
        "created_at": now,
    }


def list_audit_logs(limit: int = 100, severity: str | None = None) -> list[dict]:
    with get_db() as conn:
        if severity:
            rows = conn.execute(
                "SELECT * FROM security_audit_logs WHERE severity = ? ORDER BY created_at DESC LIMIT ?",
                (severity, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM security_audit_logs ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return rows_to_dicts(rows)
