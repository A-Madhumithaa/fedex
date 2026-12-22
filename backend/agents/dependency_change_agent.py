from agents.base import AgentContext, SpecialistAgent


class DependencyChangeAgent(SpecialistAgent):
    agent_id = "dependency_change_agent"
    agent_name = "Dependency & Change Agent"
    role = "Change Correlation Analyst"
    purpose = "Correlates recent code changes, deployments, or config edits with incident onset."

    def analyze(self, ctx: AgentContext) -> dict:
        comp = ctx.incident.get("affected_component", "Deployment Pipeline")
        is_demo = bool(ctx.application.get("is_demo"))
        return self._make_result(
            task_description="Check recent deployment and change history prior to detection timestamp.",
            title="Change correlation pending external Git/CI commit feed" if not is_demo else "Recent release window overlaps incident onset",
            finding_text=(
                "Demo incident timeline shows a recent background-job deployment preceding the abnormal signal. Verify exact diff before rollback consideration."
                if is_demo
                else "No CI/CD deployment history or commit webhook is connected yet. Missing change history is logged as a verification gap."
            ),
            classification="ai_hypothesis" if is_demo else "unverified_possibility",
            severity="medium" if is_demo else "informational",
            confidence=0.69 if is_demo else 0.36,
            evidence_description="Deployment timeline correlation check.",
            source_system="DEMO Change Feed" if is_demo else "Dependency & Change Agent",
            evidence_type="change_event" if is_demo else "missing_signal",
            raw_snippet=f"change_feed={'demo_available' if is_demo else 'not_connected'}",
            quality_score=0.72 if is_demo else 0.4,
            verification_status="partially_verified" if is_demo else "insufficient_evidence",
            component=comp,
        )
