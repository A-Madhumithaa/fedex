"""Read-only authorized OWASP ZAP adapter."""

from config import settings


async def check_owasp_zap_status() -> dict:
    if not settings.OWASP_ZAP_URL:
        return {
            "provider": "owasp_zap",
            "status": "not_configured",
            "connected": False,
            "read_only": True,
            "message": "Optional: configure OWASP_ZAP_URL and OWASP_ZAP_API_KEY for explicitly authorized passive scans.",
        }
    return {
        "provider": "owasp_zap",
        "status": "configured_unverified",
        "connected": False,
        "read_only": True,
        "message": "OWASP ZAP passive mode configured. Active scanning requires explicit authorization.",
    }
