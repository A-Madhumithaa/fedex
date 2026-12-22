"""Server-side secret encryption and masking vault.

Credentials are encrypted before persistence and NEVER returned to the frontend,
logged in audit trails, or exposed inside API responses.
"""

import base64
import hashlib
import uuid
from config import settings
from database.connection import get_db, row_to_dict, rows_to_dicts
from database.models import utc_now


def _keystream(length: int, salt: bytes) -> bytes:
    key = settings.SECRET_KEY.encode("utf-8")
    out = bytearray()
    counter = 0
    while len(out) < length:
        out.extend(hashlib.sha256(key + salt + counter.to_bytes(4, "big")).digest())
        counter += 1
    return bytes(out[:length])


def encrypt_secret(plaintext: str) -> str:
    salt = hashlib.sha256(uuid.uuid4().bytes).digest()[:16]
    data = plaintext.encode("utf-8")
    stream = _keystream(len(data), salt)
    cipher = bytes(a ^ b for a, b in zip(data, stream))
    return base64.b64encode(salt + cipher).decode("utf-8")


def decrypt_secret(token: str) -> str:
    raw = base64.b64decode(token.encode("utf-8"))
    salt, cipher = raw[:16], raw[16:]
    stream = _keystream(len(cipher), salt)
    return bytes(a ^ b for a, b in zip(cipher, stream)).decode("utf-8")


def mask_secret(value: str) -> str:
    if not value:
        return "••••••••"
    if len(value) <= 6:
        return "•" * len(value)
    return f"{value[:3]}{'•' * min(10, len(value) - 5)}{value[-2:]}"


def store_secret(name: str, provider: str, plaintext: str, permission_scope: str = "READ_ONLY") -> dict:
    secret_id = f"SEC-{uuid.uuid4().hex[:8].upper()}"
    now = utc_now()
    encrypted = encrypt_secret(plaintext)
    masked = mask_secret(plaintext)
    with get_db() as conn:
        conn.execute(
            """INSERT INTO secrets_vault (id, name, provider, encrypted_value, masked_preview, permission_scope, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (secret_id, name, provider, encrypted, masked, permission_scope, now, now),
        )
    return {
        "id": secret_id,
        "name": name,
        "provider": provider,
        "masked_preview": masked,
        "permission_scope": permission_scope,
        "created_at": now,
    }


def list_secrets_metadata() -> list[dict]:
    """Returns safe metadata only — NEVER encrypted or plaintext values."""
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, name, provider, masked_preview, permission_scope, created_at, updated_at FROM secrets_vault ORDER BY created_at DESC"
        ).fetchall()
        return rows_to_dicts(rows)


def delete_secret(secret_id: str) -> bool:
    with get_db() as conn:
        cur = conn.execute("DELETE FROM secrets_vault WHERE id = ?", (secret_id,))
        return cur.rowcount > 0


def get_secret_value(secret_id: str) -> str | None:
    """Internal server-side only helper."""
    with get_db() as conn:
        row = row_to_dict(conn.execute("SELECT encrypted_value FROM secrets_vault WHERE id = ?", (secret_id,)).fetchone())
        if not row:
            return None
        return decrypt_secret(row["encrypted_value"])
