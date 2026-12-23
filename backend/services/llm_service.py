"""Evidence-Grounded LLM Service.

Supports OpenAI API, Gemini API, and a strict built-in Local Evidence-Grounded
Reasoning Engine when external API keys are not configured.
NEVER fabricates metrics, logs, incidents, or evidence.
"""

import logging
from typing import Any
import httpx
from config import settings

logger = logging.getLogger("nexora.llm")


def get_active_llm_provider() -> dict[str, Any]:
    pref = settings.LLM_PROVIDER
    if pref in ("auto", "openai") and settings.OPENAI_API_KEY:
        return {"provider": "openai", "model": settings.OPENAI_MODEL, "external_api_active": True}
    if pref in ("auto", "gemini") and settings.GEMINI_API_KEY:
        return {"provider": "gemini", "model": settings.GEMINI_MODEL, "external_api_active": True}
    info: dict[str, Any] = {
        "provider": "local_grounded",
        "model": "NEXORA Evidence-Grounded Engine v1 (Offline)",
        "external_api_active": False,
    }
    if pref == "gemini" and not settings.GEMINI_API_KEY:
        info["configured_preference"] = "gemini"
        info["note"] = "Set GEMINI_API_KEY in backend/.env and restart uvicorn to activate Gemini."
    elif pref == "openai" and not settings.OPENAI_API_KEY:
        info["configured_preference"] = "openai"
        info["note"] = "Set OPENAI_API_KEY in backend/.env and restart uvicorn to activate OpenAI."
    return info


async def generate_llm_text(system_prompt: str, user_prompt: str) -> tuple[str | None, str]:
    info = get_active_llm_provider()
    provider = info["provider"]
    if provider == "openai":
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                r = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                    json={
                        "model": settings.OPENAI_MODEL,
                        "temperature": 0.2,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                    },
                )
                if r.status_code == 200:
                    return r.json()["choices"][0]["message"]["content"], "openai"
                logger.warning("OpenAI API returned HTTP %s; falling back to local_grounded.", r.status_code)
        except Exception as exc:
            logger.warning("OpenAI API request failed (%s); falling back to local_grounded.", exc.__class__.__name__)

    if provider == "gemini":
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.GEMINI_MODEL}:generateContent"
            async with httpx.AsyncClient(timeout=20.0) as client:
                r = await client.post(
                    url,
                    headers={
                        "Content-Type": "application/json",
                        "x-goog-api-key": settings.GEMINI_API_KEY,
                    },
                    json={
                        "system_instruction": {"parts": [{"text": system_prompt}]},
                        "contents": [{"parts": [{"text": user_prompt}]}],
                        "generationConfig": {"temperature": 0.2},
                    },
                )
                if r.status_code == 200:
                    parts = r.json()["candidates"][0]["content"]["parts"]
                    return "".join(p.get("text", "") for p in parts), "gemini"
                logger.warning("Gemini API (%s) returned HTTP %s; falling back to local_grounded.", settings.GEMINI_MODEL, r.status_code)
        except Exception as exc:
            logger.warning("Gemini API request failed (%s); falling back to local_grounded.", exc.__class__.__name__)

    return None, "local_grounded"


async def answer_ask_nexora(
    question: str,
    context: dict[str, Any],
) -> dict[str, Any]:
    """Strictly answers using stored application, incident, evidence, and history records."""
    app = context.get("application")
    incident = context.get("incident")
    incidents = context.get("incidents", [])
    evidence = context.get("evidence", [])
    hypotheses = context.get("hypotheses", [])
    recommendations = context.get("recommendations", [])
    findings = context.get("findings", [])
    similar = context.get("similar_incidents", [])
    verification = context.get("verification")

    q = (question or "").strip().lower()
    citations: list[dict[str, str]] = []
    evidence_gap = False

    if not app:
        return {
            "answer": (
                "No application is currently selected, so I cannot inspect metrics or incident findings. "
                "Please select an application from the top bar or connect a new one via 'Connect Application'."
            ),
            "citations": [],
            "evidence_gap_flag": True,
            "provider_used": "local_grounded",
        }

    # Build grounded context summary for optional external LLM call
    sys_prompt = (
        "You are NEXORA AI, a strictly read-only, evidence-grounded incident intelligence assistant. "
        "ONLY use facts present in the provided CONTEXT JSON. Never invent metrics, logs, commits, or incidents. "
        "If evidence is missing, explicitly state what is missing. Keep explanations clear for non-technical users. "
        "Never claim recommendations have been executed or applied."
    )
    compact_ctx = {
        "application": {"id": app["id"], "name": app["name"], "is_demo": bool(app.get("is_demo")), "health_score": app.get("health_score"), "framework": app.get("framework")},
        "active_incident": {"id": incident["id"], "title": incident["title"], "severity": incident["severity"], "category": incident["category"], "affected_component": incident["affected_component"], "status": incident["status"]} if incident else None,
        "top_hypothesis": hypotheses[0] if hypotheses else None,
        "evidence_count": len(evidence),
        "evidence_preview": [{"id": e["id"], "description": e["description"], "status": e["verification_status"], "source": e["source_system"]} for e in evidence[:6]],
        "recommendations_preview": [{"id": r["id"], "title": r["title"], "priority": r["priority"], "verification_status": r["verification_status"], "implemented": False} for r in recommendations[:4]],
        "similar_history": similar[:3],
    }

    llm_text, provider_used = await generate_llm_text(
        sys_prompt,
        f"CONTEXT:\n{compact_ctx}\n\nUSER QUESTION: {question}",
    )
    if llm_text:
        for e in evidence[:4]:
            citations.append({"id": e["id"], "label": e["source_system"], "type": "evidence"})
        if incident:
            citations.append({"id": incident["id"], "label": incident["title"][:42], "type": "incident"})
        return {
            "answer": llm_text,
            "citations": citations,
            "evidence_gap_flag": len(evidence) == 0,
            "provider_used": provider_used,
        }

    # Deterministic, honest, evidence-grounded local reasoning
    demo_note = ""

    if any(k in q for k in ("evidence", "proof", "ledger", "verify", "verified", "confidence")):
        if not evidence:
            evidence_gap = True
            return {
                "answer": f"I found **no stored evidence records** for {app['name']} ({app['id']}) yet.{demo_note} Run a scan or start a Multi-Agent Investigation so NEXORA can collect and verify evidence before stating conclusions.",
                "citations": [],
                "evidence_gap_flag": True,
                "provider_used": "local_grounded",
            }
        lines = [f"Here is the stored evidence for **{app['name']} ({app['id']})**{f' — Incident {incident['id']}' if incident else ''}:{demo_note}\n"]
        for e in evidence[:6]:
            lines.append(f"- **`{e['id']}`** ({e['verification_status'].replace('_', ' ').title()}) — {e['description']} *(source: {e['source_system']})*")
            citations.append({"id": e["id"], "label": e["source_system"], "type": "evidence"})
        if verification:
            lines.append(f"\n**Verification status:** `{verification['overall_status'].replace('_', ' ').title()}` — **Confidence:** **{round(verification['confidence_score'] * 100)}%**")
            missing = verification.get("missing_evidence", [])
            if missing:
                evidence_gap = True
                lines.append("\n**Missing evidence noticed:** " + "; ".join(missing[:3]))
        return {"answer": "\n".join(lines), "citations": citations, "evidence_gap_flag": evidence_gap, "provider_used": "local_grounded"}

    if any(k in q for k in ("agent", "who found", "which agent", "specialist")):
        if not findings:
            return {
                "answer": f"No specialist agent findings are stored yet for this context.{demo_note} Open **Multi-Agent Investigation Center** and click **Start AI Investigation**.",
                "citations": [],
                "evidence_gap_flag": True,
                "provider_used": "local_grounded",
            }
        lines = [f"The following specialist agents reported findings{f' for **{incident['id']}**' if incident else ''}:{demo_note}\n"]
        for f in findings[:6]:
            lines.append(f"- **{f['agent_name']}** (`{f['finding_classification'].replace('_', ' ')}`): {f['title']} — confidence **{round(f['confidence'] * 100)}%**")
            citations.append({"id": f["id"], "label": f["agent_name"], "type": "finding"})
        return {"answer": "\n".join(lines), "citations": citations, "evidence_gap_flag": False, "provider_used": "local_grounded"}

    if any(k in q for k in ("before", "history", "similar", "recurring", "pattern", "previous")):
        if not similar:
            return {
                "answer": f"I checked incident memory for **{app['name']} ({app['id']})** and found **no matching prior incidents** to confirm a recurring pattern.{demo_note} That means this looks novel based on available records (though limited history reduces certainty).",
                "citations": [],
                "evidence_gap_flag": True,
                "provider_used": "local_grounded",
            }
        lines = [f"Yes — incident memory found **{len(similar)} similar historical record(s)** for comparison:{demo_note}\n"]
        for s in similar[:4]:
            lines.append(f"- **`{s['incident_id']}`** ({s['similarity_percent']}% match) — *{s['title']}* in `{s['affected_component']}` — cause noted: {s['root_cause_summary']}")
            citations.append({"id": s["incident_id"], "label": f"{s['similarity_percent']}% match", "type": "history"})
        lines.append("\n*Reminder: Historical similarity indicates a potential recurring pattern, not certainty of future failure.*")
        return {"answer": "\n".join(lines), "citations": citations, "evidence_gap_flag": False, "provider_used": "local_grounded"}

    if any(k in q for k in ("next", "recommend", "fix", "solution", "should i")):
        if not recommendations:
            return {
                "answer": f"No verified troubleshooting recommendations exist yet for this selection.{demo_note} Run an investigation on an incident first. (NEXORA is read-only and never modifies code automatically.)",
                "citations": [],
                "evidence_gap_flag": True,
                "provider_used": "local_grounded",
            }
        lines = [f"Recommended **advisory** next steps (none have been automatically applied — human review required):{demo_note}\n"]
        for r in recommendations[:5]:
            lines.append(f"- **`{r['id']}`** [{r['priority'].upper()} | check: {r['verification_status']}] **{r['title']}** — {r['rationale']}")
            citations.append({"id": r["id"], "label": r["title"][:36], "type": "recommendation"})
        return {"answer": "\n".join(lines), "citations": citations, "evidence_gap_flag": False, "provider_used": "local_grounded"}

    # Default: why / slow / cause / component / status overview
    if incident:
        primary = hypotheses[0] if hypotheses else None
        lines = [f"### Grounded Diagnosis for **{app['name']} ({app['id']}) — {incident['id']}**{demo_note}"]
        lines.append(f"- **Detected Problem:** {incident['title']} (**{incident['severity'].upper()}**, status: `{incident['status']}`)")
        lines.append(f"- **Affected Component:** `{incident['affected_component']}`")
        if primary:
            lines.append(f"- **Top Root Cause Hypothesis:** {primary['title']} — **{round(primary['confidence_score'] * 100)}%** evidence-derived confidence")
            lines.append(f"- **Explanation:** {primary['explanation']}")
            citations.append({"id": incident["id"], "label": incident["affected_component"], "type": "incident"})
        else:
            lines.append("- **Root Cause Status:** Investigation has not yet run. No causal hypothesis is stored yet.")
            evidence_gap = True
        if evidence:
            lines.append(f"- **Supporting Evidence:** {len(evidence)} record(s) stored in the Evidence Ledger.")
            for e in evidence[:3]:
                citations.append({"id": e["id"], "label": e["source_system"], "type": "evidence"})
        if recommendations:
            lines.append(f"- **Top Advisory Next Step:** {recommendations[0]['title']} *(requires human review — not implemented automatically)*")
        return {"answer": "\n".join(lines), "citations": citations, "evidence_gap_flag": evidence_gap, "provider_used": "local_grounded"}

    # App-wide summary when no specific incident selected
    open_incs = [i for i in incidents if i.get("status") in ("open", "investigating")]
    if not open_incs:
        return {
            "answer": f"**{app['name']} ({app['id']})** currently shows health score **{app.get('health_score', 'N/A')}** with **no open incidents** recorded.{demo_note} If you suspect an issue, run a new authorized scan from the Dashboard.",
            "citations": [{"id": app["id"], "label": app["name"], "type": "application"}],
            "evidence_gap_flag": False,
            "provider_used": "local_grounded",
        }
    lines = [f"**{app['name']} ({app['id']})** currently has **{len(open_incs)} active incident(s)** (health score: **{app.get('health_score')}**):{demo_note}\n"]
    for i in open_incs[:5]:
        lines.append(f"- **`{i['id']}`** [{i['severity'].upper()}] {i['title']} *(component: `{i['affected_component']}`)*")
        citations.append({"id": i["id"], "label": i["id"], "type": "incident"})
    lines.append("\nSelect a specific incident in the dropdown above if you want its full root-cause chain, evidence ledger, or verified recommendations.")
    return {"answer": "\n".join(lines), "citations": citations, "evidence_gap_flag": False, "provider_used": "local_grounded"}
