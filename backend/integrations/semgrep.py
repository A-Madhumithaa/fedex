"""Read-only Semgrep adapter."""

import shutil
from config import settings


async def check_semgrep_status() -> dict:
    cli_available = shutil.which("semgrep") is not None
    if cli_available or settings.SEMGREP_APP_TOKEN:
        return {
            "provider": "semgrep",
            "status": "available" if cli_available else "configured_unverified",
            "connected": cli_available,
            "read_only": True,
            "message": "Local Semgrep CLI detected." if cli_available else "SEMGREP_APP_TOKEN configured; CLI not installed locally.",
        }
    return {
        "provider": "semgrep",
        "status": "not_configured",
        "connected": False,
        "read_only": True,
        "message": "Built-in read-only static analyzer active. Install Semgrep CLI or set SEMGREP_APP_TOKEN for extended rules.",
    }
