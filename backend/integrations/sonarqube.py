"""Read-only SonarQube adapter."""

from config import settings


async def check_sonarqube_status() -> dict:
    if not settings.SONARQUBE_URL:
        return {
            "provider": "sonarqube",
            "status": "not_configured",
            "connected": False,
            "read_only": True,
            "message": "Optional: configure SONARQUBE_URL and SONARQUBE_TOKEN in backend/.env.",
        }
    return {
        "provider": "sonarqube",
        "status": "configured_unverified",
        "connected": False,
        "read_only": True,
        "message": "SonarQube URL configured; run verification test with read-only token.",
    }
