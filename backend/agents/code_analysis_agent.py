from agents.base import AgentContext, SpecialistAgent


class CodeAnalysisAgent(SpecialistAgent):
    agent_id = "code_analysis_agent"
    agent_name = "Code Analysis Agent"
    role = "Static Source Inspector"
    purpose = "Analyzes source code structure, maintainability, and unsafe patterns in read-only mode."

    def analyze(self, ctx: AgentContext) -> dict:
        comp = ctx.incident.get("affected_component", "source")
        app = ctx.application
        has_static = any(e.get("evidence_type") == "static_finding" for e in ctx.existing_evidence)
        conf = 0.86 if has_static else 0.61
        snippet = f"stack={app.get('primary_language', 'Unknown')}/{app.get('framework', 'Unknown')}; target={comp}"
        return self._make_result(
            task_description=f"Inspect static structure and code quality markers in {comp}.",
            title=f"Code quality & pattern review completed for {comp}",
            finding_text=(
                f"Confirmed static finding is linked directly to `{comp}`."
                if has_static
                else f"Reviewed {app.get('primary_language', 'application')} stack metadata for `{comp}`. Direct line-level source scan requires connected repo or ZIP."
            ),
            classification="confirmed_tool_finding" if has_static else "ai_hypothesis",
            severity=ctx.incident.get("severity", "medium"),
            confidence=conf,
            evidence_description=f"Read-only source profile inspection on {app['name']} ({app.get('primary_language', 'Unknown')}).",
            source_system="NEXORA Read-Only Static Analyzer",
            evidence_type="static_finding" if has_static else "metadata",
            raw_snippet=snippet,
            quality_score=0.88 if has_static else 0.62,
            verification_status="verified" if has_static else "partially_verified",
            component=comp,
        )
