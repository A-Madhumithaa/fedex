"""Strict Read-Only Security Enforcement & Lightweight Token Auth.

Guarantees NEXORA AI never executes destructive, write, deployment, restart,
or remediation commands against connected target applications.
"""

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any

from fastapi import HTTPException, status
from config import settings

# Forbidden mutation actions blocked globally by platform policy
FORBIDDEN_TARGET_ACTIONS = {
    "modify_source_code",
    "change_configuration",
    "restart_service",
    "deploy_code",
    "delete_data",
    "modify_database",
    "execute_remediation",
    "run_shell_command",
}

DEFAULT_DEMO_PERMISSIONS = ["read", "investigate", "export_report", "connect_readonly"]
ADMIN_PERMISSIONS = ["read", "investigate", "export_report", "connect_readonly", "manage_secrets", "view_audit"]


def hash_password(password: str) -> str:
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
    return f"pbkdf2_sha256${salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        scheme, salt, expected = stored_hash.split("$", 2)
        if scheme != "pbkdf2_sha256":
            return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000).hex()
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def create_access_token(payload: dict[str, Any], expires_in_seconds: int = 86400) -> str:
    body = dict(payload)
    body["exp"] = int(time.time()) + expires_in_seconds
    encoded = base64.urlsafe_b64encode(json.dumps(body, separators=(",", ":")).encode("utf-8")).decode("utf-8")
    sig = hmac.new(settings.SECRET_KEY.encode("utf-8"), encoded.encode("utf-8"), hashlib.sha256).hexdigest()
    return f"{encoded}.{sig}"


def decode_access_token(token: str) -> dict[str, Any] | None:
    try:
        encoded, sig = token.split(".", 1)
        expected = hmac.new(settings.SECRET_KEY.encode("utf-8"), encoded.encode("utf-8"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        padded = encoded + "=" * (-len(encoded) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode("utf-8")).decode("utf-8"))
        if payload.get("exp", 0) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def enforce_read_only_action(action: str, actor: str = "system") -> None:
    """Blocks any attempted mutating action against a connected application."""
    if action.lower() in FORBIDDEN_TARGET_ACTIONS:
        from security.audit import log_audit_event

        log_audit_event(
            actor=actor,
            action=f"blocked_write_attempt:{action}",
            resource_type="policy_guard",
            outcome="blocked",
            severity="high",
            details=f"NEXORA strict READ-ONLY policy blocked action '{action}' on target application.",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"Action '{action}' is blocked by NEXORA AI Read-Only Security Policy. "
                "NEXORA can only inspect, analyze, verify, and advise — never modify target applications."
            ),
        )


def get_read_only_policy_summary() -> dict[str, Any]:
    return {
        "strict_read_only": True,
        "enforced_globally": settings.STRICT_READ_ONLY,
        "allowed_capabilities": [
            "Read authorized source code repositories and uploaded archives",
            "Probe authorized application health endpoints via HTTP GET/HEAD",
            "Ingest metrics, logs, and traces from read-only monitoring APIs",
            "Analyze findings using specialized AI agents and static scanners",
            "Generate advisory recommendations requiring human review",
            "Export audit and investigation PDF reports",
        ],
        "blocked_capabilities": sorted(FORBIDDEN_TARGET_ACTIONS),
    }
