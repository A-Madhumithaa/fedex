import uuid
from fastapi import APIRouter, Query
from database.connection import get_db, row_to_dict, rows_to_dicts
from database.models import jdump, jload, utc_now
from schemas.evidence import ChatRequest
from services.bundle_loader import get_full_incident_bundle, hydrate_application, hydrate_incident
from services.llm_service import answer_ask_nexora, get_active_llm_provider

router = APIRouter(prefix="/api/chat", tags=["chat"])


@router.get("/history")
def list_chat_history(application_id: str | None = Query(default=None), limit: int = 40):
    with get_db() as conn:
        if application_id:
            rows = rows_to_dicts(conn.execute("SELECT * FROM chat_conversations WHERE application_id = ? OR application_id IS NULL ORDER BY created_at ASC LIMIT ?", (application_id, limit)).fetchall())
        else:
            rows = rows_to_dicts(conn.execute("SELECT * FROM chat_conversations ORDER BY created_at ASC LIMIT ?", (limit,)).fetchall())
    for r in rows:
        r["citations"] = jload(r.pop("citations_json", "[]"), [])
        r["evidence_gap_flag"] = bool(r.get("evidence_gap_flag"))
    return {"messages": rows, "llm_provider": get_active_llm_provider()}


@router.post("")
async def ask_nexora(body: ChatRequest):
    app = None
    incident_bundle = None
    incidents: list[dict] = []

    with get_db() as conn:
        if body.application_id:
            app = hydrate_application(row_to_dict(conn.execute("SELECT * FROM applications WHERE id = ?", (body.application_id,)).fetchone()))
        elif not body.incident_id:
            first_app = row_to_dict(conn.execute("SELECT * FROM applications ORDER BY created_at ASC LIMIT 1").fetchone())
            app = hydrate_application(first_app)

    if body.incident_id:
        incident_bundle = get_full_incident_bundle(body.incident_id)
        if incident_bundle and not app:
            app = incident_bundle["application"]

    if app:
        with get_db() as conn:
            inc_rows = rows_to_dicts(conn.execute("SELECT * FROM incidents WHERE application_id = ? ORDER BY detected_at DESC", (app["id"],)).fetchall())
        incidents = [hydrate_incident(r) for r in inc_rows]
        if not incident_bundle and incidents:
            # Prefer matching incident id if mentioned in question or latest active
            lower_q = body.message.lower()
            matched = next((i for i in incidents if i["id"].lower() in lower_q), None)
            if matched:
                incident_bundle = get_full_incident_bundle(matched["id"])

    context = {
        "application": app,
        "incidents": incidents,
        "incident": incident_bundle["incident"] if incident_bundle else None,
        "evidence": incident_bundle["evidence"] if incident_bundle else [],
        "hypotheses": incident_bundle["hypotheses"] if incident_bundle else [],
        "recommendations": incident_bundle["recommendations"] if incident_bundle else [],
        "findings": incident_bundle["agent_findings"] if incident_bundle else [],
        "verification": incident_bundle["verification"] if incident_bundle else None,
        "similar_incidents": incident_bundle["similar_incidents"] if incident_bundle else [],
    }

    now = utc_now()
    user_msg_id = f"MSG-{uuid.uuid4().hex[:8].upper()}"
    reply = await answer_ask_nexora(body.message, context)
    bot_msg_id = f"MSG-{uuid.uuid4().hex[:8].upper()}"

    with get_db() as conn:
        conn.execute(
            """INSERT INTO chat_conversations
               (id, application_id, incident_id, role, content, citations_json, evidence_gap_flag, provider_used, created_at)
               VALUES (?, ?, ?, 'user', ?, '[]', 0, 'user', ?)""",
            (user_msg_id, app["id"] if app else None, body.incident_id, body.message, now),
        )
        conn.execute(
            """INSERT INTO chat_conversations
               (id, application_id, incident_id, role, content, citations_json, evidence_gap_flag, provider_used, created_at)
               VALUES (?, ?, ?, 'assistant', ?, ?, ?, ?, ?)""",
            (
                bot_msg_id, app["id"] if app else None,
                incident_bundle["incident"]["id"] if incident_bundle else body.incident_id,
                reply["answer"], jdump(reply["citations"]), int(reply["evidence_gap_flag"]),
                reply["provider_used"], utc_now(),
            ),
        )

    return {
        "id": bot_msg_id,
        "role": "assistant",
        "content": reply["answer"],
        "citations": reply["citations"],
        "evidence_gap_flag": reply["evidence_gap_flag"],
        "provider_used": reply["provider_used"],
        "application_id": app["id"] if app else None,
        "incident_id": incident_bundle["incident"]["id"] if incident_bundle else body.incident_id,
    }


@router.delete("/history")
def clear_chat_history():
    with get_db() as conn:
        conn.execute("DELETE FROM chat_conversations")
    return {"cleared": True}
