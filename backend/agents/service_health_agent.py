from agents.base import AgentContext, SpecialistAgent


class ServiceHealthAgent(SpecialistAgent):
    agent_id = "service_health_agent"
    agent_name = "Service Health Agent"
    role = "Availability & SLO Monitor"
    purpose = "Evaluates overall service availability, uptime health score, and blast radius."

    def analyze(self, ctx: AgentContext) -> dict:
        avail = (ctx.latest_metrics or {}).get("availability_percent")
        score = ctx.application.get("health_score", 100)
        comp = ctx.incident.get("affected_component", ctx.application["name"])
        degraded = (avail is not None and avail < 99.5) or score < 80
        return self._make_result(
            task_description="Compute service availability status and affected user blast radius.",
            title=f"Service health score {score}/100 ({'degraded' if degraded else 'stable'})",
            finding_text=(
                f"Availability snapshot is {avail if avail is not None else 'N/A'}% with health score {score}/100. "
                + ("Immediate triage recommended to prevent user-facing downtime." if degraded else "No full outage detected; continue monitoring.")
            ),
            classification="observed_runtime_problem" if degraded else "ai_hypothesis",
            severity="high" if degraded else "low",
            confidence=0.81 if avail is not None else 0.62,
            evidence_description=f"Service availability summary for {ctx.application['name']}.",
            source_system="Service Health Agent",
            evidence_type="metric",
            raw_snippet=f"health_score={score}; availability_percent={avail}",
            quality_score=0.80,
            verification_status="verified" if avail is not None else "partially_verified",
            component=comp,
        )
