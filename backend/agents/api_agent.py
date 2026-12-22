from agents.base import AgentContext, SpecialistAgent


class ApiAgent(SpecialistAgent):
    agent_id = "api_agent"
    agent_name = "API Agent"
    role = "Endpoint & Latency Specialist"
    purpose = "Investigates API failures, HTTP 5xx rates, timeouts, and response latency spikes."

    def analyze(self, ctx: AgentContext) -> dict:
        m = ctx.latest_metrics or {}
        lat = m.get("api_latency_ms")
        err = m.get("error_rate_percent")
        comp = ctx.incident.get("affected_component", "API Gateway")
        is_demo = bool(ctx.application.get("is_demo"))
        elevated = (lat is not None and lat >= 350) or (err is not None and err >= 3.0)
        return self._make_result(
            task_description="Inspect API latency percentiles and HTTP error distribution.",
            title=f"API telemetry: latency={lat if lat is not None else 'N/A'}ms, error_rate={err if err is not None else 'N/A'}%",
            finding_text=(
                f"API performance degraded (`latency={lat}ms`, `error_rate={err}%`), impacting client responsiveness."
                if elevated
                else "API error rate and latency snapshots are within baseline or awaiting live probe data."
            ),
            classification="observed_runtime_problem" if elevated else "ai_hypothesis",
            severity="high" if elevated else "medium",
            confidence=0.83 if elevated else 0.55,
            evidence_description="API latency/error observation.",
            source_system="API Telemetry",
            evidence_type="metric",
            raw_snippet=f"api_latency_ms={lat}; error_rate_percent={err}",
            quality_score=0.85 if elevated else 0.62,
            verification_status="verified" if elevated else "partially_verified",
            component=comp,
        )
