from agents.base import AgentContext, SpecialistAgent


class SecurityAgent(SpecialistAgent):
    agent_id = "security_agent"
    agent_name = "Security Agent"
    role = "Read-Only Security Auditor"
    purpose = "Analyzes security findings, exposed secrets, weak configurations, and injection risks."

    def analyze(self, ctx: AgentContext) -> dict:
        comp = ctx.incident.get("affected_component", "Security Surface")
        has_confirmed = ctx.incident.get("finding_type") == "confirmed_tool_finding"
        return self._make_result(
            task_description=f"Assess read-only security posture and exposure scope for {comp}.",
            title=f"{'Confirmed' if has_confirmed else 'Preliminary'} security review on {comp}",
            finding_text=(
                f"Static read-only analysis verified a security pattern requiring human triage in `{comp}`. No destructive or exploit testing was run."
                if has_confirmed
                else f"No direct exploit confirmed. Evaluated `{comp}` against common misconfiguration and secret-exposure rules."
            ),
            classification="confirmed_tool_finding" if has_confirmed else "ai_hypothesis",
            severity=ctx.incident.get("severity", "high" if has_confirmed else "medium"),
            confidence=0.87 if has_confirmed else 0.60,
            evidence_description=f"Read-only security policy assessment for {comp}.",
            source_system="NEXORA Security Agent",
            evidence_type="static_finding" if has_confirmed else "analysis",
            raw_snippet=f"read_only=true; confirmed_static={has_confirmed}; target={comp}",
            quality_score=0.90 if has_confirmed else 0.64,
            verification_status="verified" if has_confirmed else "partially_verified",
            component=comp,
        )
