from agents.base import AgentContext, SpecialistAgent


class CpuAgent(SpecialistAgent):
    agent_id = "cpu_agent"
    agent_name = "CPU Agent"
    role = "Compute Utilization Specialist"
    purpose = "Investigates high CPU utilization, saturation trends, and compute-bound bottlenecks."

    def analyze(self, ctx: AgentContext) -> dict:
        cpu = (ctx.latest_metrics or {}).get("cpu_percent")
        comp = ctx.incident.get("affected_component", "Compute Runtime")
        is_demo = bool(ctx.application.get("is_demo"))
        if cpu is not None:
            high = cpu >= 75
            return self._make_result(
                task_description="Evaluate CPU saturation trajectory against baseline thresholds.",
                title=f"CPU utilization observed at {cpu}% ({'above threshold' if high else 'within normal range'})",
                finding_text=(
                    f"Measured CPU at {cpu}% on {ctx.application['name']}. "
                    + ("Sustained saturation correlates with request queuing and slower API response times." if high else "Current snapshot is below critical saturation; inspect peak window.")
                ),
                classification="observed_runtime_problem" if high else "ai_hypothesis",
                severity="high" if cpu >= 85 else "medium",
                confidence=0.84 if high else 0.58,
                evidence_description=f"CPU metric reading {cpu}%.",
                source_system="Telemetry Collector",
                evidence_type="metric",
                raw_snippet=f"cpu_percent={cpu}% threshold=85%",
                quality_score=0.86 if not is_demo else 0.78,
                verification_status="verified" if high else "partially_verified",
                component=comp,
            )
        return self._make_result(
            task_description="Check CPU telemetry availability.",
            title="CPU metric telemetry unavailable for this application",
            finding_text="No CPU time-series was supplied. Connect Prometheus or local runtime monitoring for quantitative CPU attribution.",
            classification="unverified_possibility",
            severity="informational",
            confidence=0.35,
            evidence_description="Absence of CPU telemetry stream noted.",
            source_system="CPU Agent",
            evidence_type="missing_signal",
            raw_snippet="cpu_percent=unavailable",
            quality_score=0.4,
            verification_status="insufficient_evidence",
            component=comp,
        )
