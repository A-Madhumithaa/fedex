from agents.base import AgentContext, SpecialistAgent


class DatabaseAgent(SpecialistAgent):
    agent_id = "database_agent"
    agent_name = "Database Agent"
    role = "Query & Connection Pool Analyst"
    purpose = "Investigates slow database queries, pool exhaustion, and connection timeouts."

    def analyze(self, ctx: AgentContext) -> dict:
        dbs = ctx.application.get("database_integrations") or []
        comp = ctx.incident.get("affected_component", "Database Layer")
        if dbs:
            return self._make_result(
                task_description=f"Analyze database integration health for {', '.join(dbs)}.",
                title=f"Database contention suspected in {', '.join(dbs)}",
                finding_text=(
                    f"Application profile confirms {', '.join(dbs)} integration. Correlate slow query logs and active pool utilization during the incident window."
                ),
                classification="ai_hypothesis",
                severity=ctx.incident.get("severity", "medium"),
                confidence=0.72,
                evidence_description=f"Verified DB integration detected: {', '.join(dbs)}.",
                source_system="Database Agent Profiler",
                evidence_type="metadata",
                raw_snippet=f"databases={dbs}; component={comp}",
                quality_score=0.74,
                verification_status="partially_verified",
                component=comp,
            )
        return self._make_result(
            task_description="Check verified database integrations.",
            title="No database integration verified in application profile",
            finding_text="Cannot confirm a database bottleneck without verified DB manifest entries or read-only query telemetry.",
            classification="unverified_possibility",
            severity="informational",
            confidence=0.38,
            evidence_description="Database integration metadata not present.",
            source_system="Database Agent",
            evidence_type="missing_signal",
            raw_snippet="databases=[]",
            quality_score=0.42,
            verification_status="insufficient_evidence",
            component=comp,
        )
