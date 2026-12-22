from pydantic import BaseModel, Field
from typing import Any


class ApplicationConnectRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    description: str = ""
    connection_type: str = Field(..., pattern="^(github|upload|url|monitoring)$")
    target_url: str = ""
    repository_ref: str = ""
    branch: str = "main"
    token: str = ""
    monitoring_provider: str = ""
    analysis_types: list[str] = Field(default_factory=lambda: ["source_code", "runtime"])
    environment: str = "production"


class ConnectionVerifyRequest(BaseModel):
    connection_type: str = Field(..., pattern="^(github|upload|url|monitoring)$")
    target_url: str = ""
    repository_ref: str = ""
    branch: str = "main"
    token: str = ""
    monitoring_provider: str = ""


class ApplicationSummary(BaseModel):
    id: str
    name: str
    description: str = ""
    status: str
    health_score: float
    health_status: str
    environment: str
    is_demo: bool
    primary_language: str
    framework: str
    monitoring_available: bool
    last_scan_at: str | None = None
    active_incidents: int = 0
    extra: dict[str, Any] = Field(default_factory=dict)
