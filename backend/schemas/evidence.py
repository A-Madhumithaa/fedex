from pydantic import BaseModel


class ChatRequest(BaseModel):
    message: str
    application_id: str | None = None
    incident_id: str | None = None


class SecretCreateRequest(BaseModel):
    name: str
    provider: str
    value: str
    permission_scope: str = "READ_ONLY"
