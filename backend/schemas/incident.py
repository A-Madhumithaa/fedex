from pydantic import BaseModel, Field


class IncidentCreateRequest(BaseModel):
    application_id: str
    title: str = Field(..., min_length=3, max_length=200)
    description: str = Field(..., min_length=5)
    plain_explanation: str = ""
    category: str = "Performance Issues"
    severity: str = Field(default="medium", pattern="^(critical|high|medium|low|informational)$")
    affected_component: str = "Application Runtime"
    detection_source: str = "manual_report"
    finding_type: str = "observed_runtime_problem"
    initial_evidence: list[dict] = Field(default_factory=list)


class IncidentStatusUpdateRequest(BaseModel):
    status: str = Field(..., pattern="^(open|investigating|mitigated|resolved|closed)$")
    note: str = ""


class IncidentApprovalRequest(BaseModel):
    decision: str = Field(..., pattern="^(approved|rejected|sent_back)$")
    reviewer: str = Field(default="Human Reviewer", min_length=1, max_length=120)
    note: str = Field(default="", max_length=1000)
