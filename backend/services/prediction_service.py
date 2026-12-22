"""Predictive Intelligence & Incident Memory Service.

Computes transparent similarity scores against historical incidents and surfaces
recurring patterns and trend indicators while explicitly stating uncertainty.
"""

import re
from collections import Counter
from typing import Any
from database.connection import get_db, rows_to_dicts
from database.models import jload


def _tokenize(text: str) -> set[str]:
    stop = {"the", "and", "for", "with", "from", "that", "this", "into", "detected", "possible", "issue", "issues", "problem", "high"}
    return {w for w in re.findall(r"[a-z0-9]{3,}", (text or "").lower()) if w not in stop}


def find_similar_incidents(incident: dict[str, Any], application_id: str | None = None, limit: int = 5) -> list[dict[str, Any]]:
    with get_db() as conn:
        if application_id:
            rows = conn.execute(
                "SELECT * FROM historical_incidents WHERE application_id = ? ORDER BY occurred_at DESC",
                (application_id,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM historical_incidents ORDER BY occurred_at DESC").fetchall()
        history = rows_to_dicts(rows)

    q_tokens = _tokenize(f"{incident.get('title', '')} {incident.get('description', '')} {incident.get('affected_component', '')} {incident.get('category', '')}")
    results: list[dict[str, Any]] = []
    for h in history:
        if h["incident_id"] == incident.get("id"):
            continue
        kw = " ".join(jload(h.get("keywords_json"), []))
        h_tokens = _tokenize(f"{h.get('title', '')} {h.get('category', '')} {h.get('affected_component', '')} {h.get('root_cause_summary', '')} {kw}")
        overlap = len(q_tokens & h_tokens)
        union = len(q_tokens | h_tokens) or 1
        jaccard = overlap / union
        cat_bonus = 0.28 if h.get("category") == incident.get("category") else 0.0
        comp_bonus = 0.20 if (h.get("affected_component", "").lower() == incident.get("affected_component", "").lower()) else 0.0
        score = min(0.96, jaccard * 1.3 + cat_bonus + comp_bonus)
        if score >= 0.22:
            results.append({
                "id": h["id"],
                "incident_id": h["incident_id"],
                "application_id": h["application_id"],
                "title": h["title"],
                "category": h["category"],
                "severity": h["severity"],
                "affected_component": h["affected_component"],
                "root_cause_summary": h["root_cause_summary"],
                "similarity_percent": round(score * 100),
                "is_demo": bool(h.get("is_demo")),
                "occurred_at": h["occurred_at"],
            })
    results.sort(key=lambda x: x["similarity_percent"], reverse=True)
    return results[:limit]


def build_predictive_overview(application_id: str | None = None) -> dict[str, Any]:
    with get_db() as conn:
        if application_id:
            hist_rows = rows_to_dicts(conn.execute("SELECT * FROM historical_incidents WHERE application_id = ? ORDER BY occurred_at ASC", (application_id,)).fetchall())
            inc_rows = rows_to_dicts(conn.execute("SELECT * FROM incidents WHERE application_id = ? ORDER BY detected_at DESC", (application_id,)).fetchall())
        else:
            hist_rows = rows_to_dicts(conn.execute("SELECT * FROM historical_incidents ORDER BY occurred_at ASC").fetchall())
            inc_rows = rows_to_dicts(conn.execute("SELECT * FROM incidents ORDER BY detected_at DESC").fetchall())

    # Recurrence detection by (category, component)
    comp_counts = Counter((h["category"], h["affected_component"]) for h in hist_rows)
    recurring_warnings = []
    for (cat, comp), count in comp_counts.most_common(6):
        if count >= 2:
            examples = [h for h in hist_rows if h["category"] == cat and h["affected_component"] == comp]
            is_demo = any(bool(e.get("is_demo")) for e in examples)
            recurring_warnings.append({
                "pattern_title": f"Potential recurring {cat.lower()} in {comp}",
                "occurrences": count,
                "category": cat,
                "affected_component": comp,
                "risk_level": "high" if count >= 3 else "medium",
                "uncertainty_note": (
                    "Based on historical frequency only — does not guarantee a future failure will occur."
                ),
                "supporting_incidents": [e["incident_id"] for e in examples[-4:]],
                "is_demo": is_demo,
            })

    # Trend series grouped by date label (YYYY-MM-DD)
    by_day: dict[str, dict[str, Any]] = {}
    for h in hist_rows:
        day = (h.get("occurred_at") or "")[:10]
        if not day:
            continue
        bucket = by_day.setdefault(day, {"date": day, "incidents": 0, "high_or_critical": 0})
        bucket["incidents"] += 1
        if h.get("severity") in ("high", "critical"):
            bucket["high_or_critical"] += 1
    trends = [by_day[k] for k in sorted(by_day.keys())]

    cat_dist = [{"category": k, "count": v} for k, v in Counter(h["category"] for h in hist_rows).most_common()]

    return {
        "total_historical_records": len(hist_rows),
        "active_incidents_count": len([i for i in inc_rows if i.get("status") in ("open", "investigating")]),
        "recurring_warnings": recurring_warnings,
        "incident_trends": trends,
        "category_distribution": cat_dist,
        "recent_history": [
            {
                "id": h["id"],
                "incident_id": h["incident_id"],
                "application_id": h["application_id"],
                "title": h["title"],
                "category": h["category"],
                "severity": h["severity"],
                "affected_component": h["affected_component"],
                "root_cause_summary": h["root_cause_summary"],
                "is_demo": bool(h.get("is_demo")),
                "occurred_at": h["occurred_at"],
            }
            for h in list(reversed(hist_rows))[:12]
        ],
        "disclaimer": "Predictive warnings highlight recurring historical patterns and carry inherent uncertainty.",
    }
