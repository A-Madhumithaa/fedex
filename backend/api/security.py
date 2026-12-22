from fastapi import APIRouter, HTTPException
from config import settings
from database.connection import get_database_dialect, get_db, rows_to_dicts
from integrations.elasticsearch import check_elasticsearch_status
from integrations.opentelemetry import check_opentelemetry_status
from integrations.owasp_zap import check_owasp_zap_status
from integrations.prometheus import check_prometheus_status
from integrations.semgrep import check_semgrep_status
from integrations.sonarqube import check_sonarqube_status
from integrations.trivy import check_trivy_status
from schemas.evidence import SecretCreateRequest
from security.audit import list_audit_logs, log_audit_event
from security.permissions import get_read_only_policy_summary
from security.secrets import delete_secret, list_secrets_metadata, store_secret
from services.llm_service import get_active_llm_provider

router = APIRouter(prefix="/api/security", tags=["security"])


@router.get("/overview")
async def get_security_overview():
    integrations = [
        {"provider": "github", "status": "configured" if settings.GITHUB_TOKEN else "public_only", "connected": bool(settings.GITHUB_TOKEN), "read_only": True, "message": "Read-only GitHub token set." if settings.GITHUB_TOKEN else "Public repos supported. Set GITHUB_TOKEN in backend/.env for private read-only access."},
        await check_prometheus_status(),
        await check_opentelemetry_status(),
        await check_elasticsearch_status(),
        await check_sonarqube_status(),
        await check_semgrep_status(),
        await check_trivy_status(),
        await check_owasp_zap_status(),
    ]
    with get_db() as conn:
        connections = rows_to_dicts(
            conn.execute(
                "SELECT id, application_id, connection_type, target_url, repository_ref, permission_scope, status, status_message, last_verified_at FROM application_connections ORDER BY created_at DESC"
            ).fetchall()
        )
    return {
        "policy": get_read_only_policy_summary(),
        "integrations": integrations,
        "connections": connections,
        "secrets": list_secrets_metadata(),
        "audit_logs": list_audit_logs(limit=60),
        "llm_provider": get_active_llm_provider(),
        "database_dialect": get_database_dialect(),
    }


@router.get("/audit-logs")
def get_audit_logs(limit: int = 100, severity: str | None = None):
    return {"logs": list_audit_logs(limit=limit, severity=severity)}


@router.post("/secrets")
def add_secret(body: SecretCreateRequest):
    if not body.value.strip():
        raise HTTPException(status_code=400, detail="Secret value cannot be empty.")
    meta = store_secret(body.name, body.provider, body.value.strip(), permission_scope="READ_ONLY")
    log_audit_event(
        actor="admin",
        action="store_secret",
        resource_type="secret",
        resource_id=meta["id"],
        details=f"Stored encrypted READ_ONLY credential '{body.name}' for provider '{body.provider}'.",
    )
    return {"secret": meta}


@router.delete("/secrets/{secret_id}")
def remove_secret(secret_id: str):
    if not delete_secret(secret_id):
        raise HTTPException(status_code=404, detail="Secret not found.")
    log_audit_event(actor="admin", action="delete_secret", resource_type="secret", resource_id=secret_id, details="Removed encrypted credential from server-side vault.")
    return {"deleted": True, "id": secret_id}
