from agents.base import AgentContext, SpecialistAgent


class DiskAgent(SpecialistAgent):
    agent_id = "disk_agent"
    agent_name = "Disk Agent"
    role = "Storage & I/O Specialist"
    purpose = "Investigates storage capacity, disk exhaustion risk, and I/O bottlenecks."

    def analyze(self, ctx: AgentContext) -> dict:
        disk = (ctx.latest_metrics or {}).get("disk_percent")
        comp = ctx.incident.get("affected_component", "Storage Volume")
        val = f"{disk}%" if disk is not None else "unavailable"
        high = disk is not None and disk >= 80
        return self._make_result(
            task_description="Inspect storage capacity and growth trend.",
            title=f"Disk utilization status: {val}",
            finding_text=(
                "Disk utilization is nearing capacity; check log rotation and temporary artifacts."
                if high
                else "No immediate storage exhaustion observed in the latest reading."
            ),
            classification="observed_runtime_problem" if high else "ai_hypothesis",
            severity="high" if high else "low",
            confidence=0.78 if disk is not None else 0.36,
            evidence_description=f"Storage usage reading: {val}.",
            source_system="Disk Agent Telemetry",
            evidence_type="metric" if disk is not None else "missing_signal",
            raw_snippet=f"disk_percent={val}",
            quality_score=0.78 if disk is not None else 0.42,
            verification_status="verified" if disk is not None else "insufficient_evidence",
            component=comp,
        )
