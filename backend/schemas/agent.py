from pydantic import BaseModel


class InvestigateRequest(BaseModel):
    force_rerun: bool = False
    focus_note: str = ""
