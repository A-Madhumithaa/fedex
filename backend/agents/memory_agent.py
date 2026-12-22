from agents.base import AgentContext, SpecialistAgent


class MemoryAgent(SpecialistAgent):
    agent_id = "memory_agent"
    agent_name = "Memory Agent"
    role = "Heap & Leak Specialist"
    purpose = "Analyzes memory consumption patterns, heap pressure, and potential memory leaks."

    def analyze(self, ctx: AgentContext) -> dict:
        mem = (ctx.latest_metrics or {}).get("memory_percent")
        comp = ctx.incident.get("affected_component", "Runtime Memory Heap")
        is_demo = bool(ctx.application.get("is_demo"))
        if mem is not None:
            high = mem >= 75
            return self._make_result(
                task_description="Inspect memory utilization trend and potential leak pressure.",
                title=f"Memory usage recorded at {mem}% ({'elevated' if high else 'stable'})",
                finding_text=(
                    f"Current memory footprint is {mem}%. "
                    + ("Elevated usage increases garbage-collection overhead and risk of container OOM termination." if high else "Memory headroom looks acceptable in the latest sample.")
                ),
                classification="observed_runtime_problem" if high else "ai_hypothesis",
                severity="high" if mem >= 85 else "medium",
                confidence=0.82 if high else 0.56,
                evidence_description=f"Memory snapshot {mem}%.",
                source_system="Telemetry Collector",
                evidence_type="metric",
                raw_snippet=f"memory_percent={mem}% threshold=85%",
                quality_score=0.84 if not is_demo else 0.76,
                verification_status="verified" if high else "partially_verified",
                component=comp,
            )
        return self._make_result(
            task_description="Check memory telemetry availability.",
            title="Memory telemetry not yet connected",
            finding_text="Connect runtime monitoring to track heap growth over time and verify leak hypotheses.",
            classification="unverified_possibility",
            severity="informational",
            confidence=0.34,
            evidence_description="Memory metric unavailable.",
            source_system="Memory Agent",
            evidence_type="missing_signal",
            raw_snippet="memory_percent=unavailable",
            quality_score=0.4,
            verification_status="insufficient_evidence",
            component=comp,
        )
