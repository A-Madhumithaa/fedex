from fastapi import APIRouter, Query
from services.bundle_loader import get_full_incident_bundle
from services.prediction_service import build_predictive_overview, find_similar_incidents

router = APIRouter(prefix="/api/predictions", tags=["predictions"])


@router.get("")
def get_predictions(application_id: str | None = Query(default=None)):
    return build_predictive_overview(application_id=application_id)


@router.get("/similar/{incident_id}")
def get_similar_for_incident(incident_id: str):
    bundle = get_full_incident_bundle(incident_id)
    if not bundle:
        return {"similar_incidents": []}
    return {"similar_incidents": find_similar_incidents(bundle["incident"], application_id=bundle["application"]["id"])}
