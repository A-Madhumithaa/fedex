from pydantic import BaseModel


class ReportGenerateRequest(BaseModel):
    incident_id: str
    include_evidence_snippets: bool = True
