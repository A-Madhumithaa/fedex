from agents.base import AgentContext, SpecialistAgent


class NetworkAgent(SpecialistAgent):
    agent_id = "network_agent"
    agent_name = "Network Agent"
    role = "Connectivity & Latency Specialist"
    purpose = "Checks throughput, packet/error indicators, and upstream connectivity delays."

    def analyze(self, ctx: AgentContext) -> dict:
        net = (ctx.latest_metrics or {}).get("network_mbps")
        lat = (ctx.latest_metrics or {}).get("api_latency_ms")
        comp = ctx.incident.get("affected_component", "Network Layer")
        return self._make_result(
            task_description="Evaluate outbound connectivity and network throughput behavior.",
            title=f"Network throughput {net if net is not None else 'N/A'} Mbps; latency {lat if lat is not None else 'N/A'} ms",
            finding_text=(
                "Elevated response latency points to either upstream queueing or network hop delay between service tiers."
                if (lat or 0) >= 400
                else "No critical network drop signature confirmed from current telemetry."
            ),
            classification="observed_runtime_problem" if (lat or 0) >= 400 else "ai_hypothesis",
            severity="medium",
            confidence=0.71 if net is not None else 0.42,
            evidence_description="Read-only network throughput & probe latency observation.",
            source_system="Network Agent Probe",
            evidence_type="metric" if net is not None else "missing_signal",
            raw_snippet=f"network_mbps={net}; api_latency_ms={lat}",
            quality_score=0.74 if net is not None else 0.45,
            verification_status="partially_verified",
            component=comp,
        )
