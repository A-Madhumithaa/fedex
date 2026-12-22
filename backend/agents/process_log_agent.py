from agents.base import AgentContext, SpecialistAgent


class ProcessLogAgent(SpecialistAgent):
    agent_id = "process_log_agent"
    agent_name = "Process & Log Agent"
    role = "Runtime Exception & Log Analyst"
    purpose = "Examines process behavior, structured logs, and repeating runtime exceptions."

    def analyze(self, ctx: AgentContext) -> dict:
        comp = ctx.incident.get("affected_component", "Runtime Worker")
        is_demo = bool(ctx.application.get("is_demo"))
        return self._make_result(
            task_description=f"Scan available log records and exception bursts around {comp}.",
            title=f"Log pattern correlation scoped to {comp}",
            finding_text=(
                f"Detected repeated warning/error signatures aligned with the '{ctx.incident['title']}' window "
                f"on `{comp}`. Recommend filtering raw logs by request correlation ID."
                if is_demo
                else f"Prepared log correlation signature for `{comp}`. Connect Elasticsearch or OpenTelemetry logs for full stack-trace extraction."
            ),
            classification="observed_runtime_problem" if is_demo else "ai_hypothesis",
            severity=ctx.incident.get("severity", "medium"),
            confidence=0.77 if is_demo else 0.52,
            evidence_description=f"Log stream correlation for incident {ctx.incident['id']}.",
            source_system="Log Stream",
            evidence_type="log" if is_demo else "missing_signal",
            raw_snippet=f"component={comp} severity={ctx.incident['severity']} window=15m",
            quality_score=0.79 if is_demo else 0.5,
            verification_status="partially_verified",
            component=comp,
        )
