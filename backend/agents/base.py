"""Base specialist agent contract for NEXORA AI."""

from dataclasses import dataclass, field
from typing import Any
import uuid


@dataclass
class AgentContext:
    session_id: str
    incident: dict[str, Any]
    application: dict[str, Any]
    latest_metrics: dict[str, Any] | None = None
    existing_evidence: list[dict[str, Any]] = field(default_factory=list)
    focus_note: str = ""


class SpecialistAgent:
    agent_id: str = "base"
    agent_name: str = "Base Agent"
    role: str = "Generalist"
    purpose: str = ""
    categories: tuple[str, ...] = ()

    def analyze(self, ctx: AgentContext) -> dict[str, Any]:
        raise NotImplementedError

    def _make_result(
        self,
        task_description: str,
        title: str,
        finding_text: str,
        classification: str,
        severity: str,
        confidence: float,
        evidence_description: str,
        source_system: str,
        evidence_type: str,
        raw_snippet: str,
        quality_score: float = 0.78,
        verification_status: str = "partially_verified",
        component: str | None = None,
    ) -> dict[str, Any]:
        comp = component or "Application Core"
        ev_id = f"EVD-{uuid.uuid4().hex[:8].upper()}"
        return {
            "agent_id": self.agent_id,
            "agent_name": self.agent_name,
            "role": self.role,
            "purpose": self.purpose,
            "task_description": task_description,
            "finding": {
                "title": title,
                "finding_text": finding_text,
                "finding_classification": classification,
                "severity": severity,
                "component": comp,
                "confidence": round(max(0.25, min(0.92, confidence)), 2),
                "evidence_refs": [ev_id],
            },
            "evidence": {
                "id": ev_id,
                "description": evidence_description,
                "source_system": source_system,
                "component": comp,
                "related_agent": self.agent_name,
                "evidence_type": evidence_type,
                "verification_status": verification_status,
                "raw_snippet": raw_snippet,
                "quality_score": quality_score,
            },
        }
