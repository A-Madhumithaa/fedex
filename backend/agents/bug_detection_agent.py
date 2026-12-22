from agents.base import AgentContext, SpecialistAgent


class BugDetectionAgent(SpecialistAgent):
    agent_id = "bug_detection_agent"
    agent_name = "Bug Detection Agent"
    role = "Logic & Fault Analyst"
    purpose = "Flags suspicious logic paths, unhandled exceptions, and potential functional defects."

    def analyze(self, ctx: AgentContext) -> dict:
        comp = ctx.incident.get("affected_component", "Application Logic")
        cat = ctx.incident.get("category", "Functional Bugs")
        return self._make_result(
            task_description=f"Correlate {cat} symptoms with suspicious control-flow or error-handling paths.",
            title=f"Potential unhandled fault path scoped to {comp}",
            finding_text=(
                f"Incident characteristics in `{comp}` are consistent with an unguarded edge case, "
                "silent exception catch, or missing input validation. Confirm with targeted unit tests in staging."
            ),
            classification="ai_hypothesis",
            severity=ctx.incident.get("severity", "medium"),
            confidence=0.64,
            evidence_description=f"Bug heuristic correlation based on incident category '{cat}' and component '{comp}'.",
            source_system="Bug Detection Agent (Static Heuristics)",
            evidence_type="analysis",
            raw_snippet=f"component={comp}; category={cat}",
            quality_score=0.68,
            verification_status="partially_verified",
            component=comp,
        )
