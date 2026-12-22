"""Read-only Trivy dependency/container scanner adapter."""

import shutil
from config import settings


async def check_trivy_status() -> dict:
    cli_available = shutil.which("trivy") is not None
    if cli_available or settings.TRIVY_SERVER_URL:
        return {
            "provider": "trivy",
            "status": "available" if cli_available else "configured_unverified",
            "connected": cli_available,
            "read_only": True,
            "message": "Local Trivy CLI detected." if cli_available else "TRIVY_SERVER_URL configured.",
        }
    return {
        "provider": "trivy",
        "status": "not_configured",
        "connected": False,
        "read_only": True,
        "message": "Built-in manifest vulnerability check active. Install Trivy CLI or set TRIVY_SERVER_URL for CVE database scans.",
    }
