from pydantic import BaseModel
from fastapi import APIRouter, HTTPException, Header
from database.connection import get_db, row_to_dict
from database.models import jdump, jload, utc_now
from security.audit import log_audit_event
from security.permissions import DEFAULT_DEMO_PERMISSIONS, create_access_token, decode_access_token, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: str
    password: str


class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str


class PreferencesUpdateRequest(BaseModel):
    polling_seconds: int = 10
    reduced_motion: bool = False
    default_mode: str = "demo"


def _public_user(row: dict) -> dict:
    return {
        "id": row["id"],
        "email": row["email"],
        "name": row["name"],
        "role": row["role"],
        "permissions": jload(row.get("permissions_json"), DEFAULT_DEMO_PERMISSIONS),
        "preferences": jload(row.get("preferences_json"), {}),
        "created_at": row["created_at"],
    }


@router.post("/login")
def login(body: LoginRequest):
    with get_db() as conn:
        user = row_to_dict(conn.execute("SELECT * FROM users WHERE email = ?", (body.email.strip().lower(),)).fetchone())
    if not user or not verify_password(body.password, user["password_hash"]):
        log_audit_event(actor=body.email, action="login_failed", resource_type="auth", outcome="denied", severity="medium", details="Invalid credentials supplied.")
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    token = create_access_token({"sub": user["id"], "email": user["email"], "role": user["role"]})
    log_audit_event(actor=user["email"], action="login_success", resource_type="auth", resource_id=user["id"], details="Authenticated into NEXORA AI workspace.")
    return {"access_token": token, "token_type": "bearer", "user": _public_user(user)}


@router.post("/demo-login")
def demo_login():
    with get_db() as conn:
        user = row_to_dict(conn.execute("SELECT * FROM users WHERE email = 'demo@nexora.ai'").fetchone())
    if not user:
        raise HTTPException(status_code=404, detail="Demo user not available.")
    token = create_access_token({"sub": user["id"], "email": user["email"], "role": user["role"]})
    log_audit_event(actor=user["email"], action="demo_login", resource_type="auth", resource_id=user["id"], details="Entered DEMO workspace (read-only enforced).")
    return {"access_token": token, "token_type": "bearer", "user": _public_user(user)}


@router.post("/register")
def register(body: RegisterRequest):
    email = body.email.strip().lower()
    if len(body.password) < 6:
        raise HTTPException(status_code=400, detail="Password must be at least 6 characters.")
    with get_db() as conn:
        exists = conn.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone()
        if exists:
            raise HTTPException(status_code=409, detail="An account with that email already exists.")
        uid = f"USR-{utc_now().replace(':', '').replace('-', '')[:12]}"
        now = utc_now()
        conn.execute(
            """INSERT INTO users (id, email, name, role, password_hash, permissions_json, preferences_json, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (uid, email, body.name.strip(), "Incident Analyst", hash_password(body.password), jdump(DEFAULT_DEMO_PERMISSIONS), jdump({"polling_seconds": 10, "reduced_motion": False}), now),
        )
        user = row_to_dict(conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone())
    token = create_access_token({"sub": user["id"], "email": user["email"], "role": user["role"]})
    return {"access_token": token, "token_type": "bearer", "user": _public_user(user)}


@router.get("/me")
def get_me(authorization: str | None = Header(default=None)):
    if not authorization or not authorization.startswith("Bearer "):
        # Provide safe demo user context metadata if called without token in local dev UI
        with get_db() as conn:
            user = row_to_dict(conn.execute("SELECT * FROM users WHERE email = 'demo@nexora.ai'").fetchone())
        if not user:
            raise HTTPException(status_code=401, detail="Not authenticated.")
        return {"user": _public_user(user), "authenticated_via": "default_local"}
    payload = decode_access_token(authorization.split(" ", 1)[1])
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")
    with get_db() as conn:
        user = row_to_dict(conn.execute("SELECT * FROM users WHERE id = ?", (payload["sub"],)).fetchone())
    if not user:
        raise HTTPException(status_code=404, detail="User not found.")
    return {"user": _public_user(user), "authenticated_via": "bearer_token"}


@router.put("/preferences")
def update_preferences(body: PreferencesUpdateRequest):
    with get_db() as conn:
        user = row_to_dict(conn.execute("SELECT * FROM users WHERE email = 'demo@nexora.ai'").fetchone())
        if not user:
            raise HTTPException(status_code=404, detail="User not found.")
        conn.execute("UPDATE users SET preferences_json = ? WHERE id = ?", (jdump(body.model_dump()), user["id"]))
        updated = row_to_dict(conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone())
    return {"user": _public_user(updated)}
