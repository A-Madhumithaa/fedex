"""Read-only OpenTelemetry collector status adapter."""

from config import settings


async def check_opentelemetry_status(url: str | None = None) -> dict:
    endpoint = (url or settings.OPENTELEMETRY_ENDPOINT or "").strip()
    if not endpoint:
        return {
            "provider": "opentelemetry",
            "status": "not_configured",
            "connected": False,
            "read_only": True,
            "message": "Set OPENTELEMETRY_ENDPOINT in backend/.env to ingest distributed traces.",
        }
    return {
        "provider": "opentelemetry",
        "status": "configured_unverified",
        "connected": False,
        "read_only": True,
        "endpoint": endpoint,
        "message": "Endpoint configured; awaiting live trace exporter verification.",
    }
