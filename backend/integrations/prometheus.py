"""Read-only Prometheus monitoring adapter."""

import httpx
from config import settings


async def check_prometheus_status(url: str | None = None) -> dict:
    endpoint = (url or settings.PROMETHEUS_URL or "").strip().rstrip("/")
    if not endpoint:
        return {
            "provider": "prometheus",
            "status": "not_configured",
            "connected": False,
            "read_only": True,
            "message": "Set PROMETHEUS_URL in backend/.env or connect through the onboarding wizard.",
        }
    try:
        async with httpx.AsyncClient(timeout=6.0) as client:
            resp = await client.get(f"{endpoint}/api/v1/status/buildinfo")
            if resp.status_code == 200:
                return {
                    "provider": "prometheus",
                    "status": "connected",
                    "connected": True,
                    "read_only": True,
                    "endpoint": endpoint,
                    "message": "Read-only Prometheus API verified.",
                }
            return {
                "provider": "prometheus",
                "status": "error",
                "connected": False,
                "read_only": True,
                "message": f"Prometheus returned HTTP {resp.status_code}.",
            }
    except Exception as exc:
        return {
            "provider": "prometheus",
            "status": "unreachable",
            "connected": False,
            "read_only": True,
            "message": f"Unable to reach Prometheus ({exc.__class__.__name__}).",
        }


async def query_prometheus_instant(query: str, url: str | None = None) -> dict | None:
    endpoint = (url or settings.PROMETHEUS_URL or "").strip().rstrip("/")
    if not endpoint:
        return None
    try:
        async with httpx.AsyncClient(timeout=6.0) as client:
            r = await client.get(f"{endpoint}/api/v1/query", params={"query": query})
            if r.status_code == 200:
                return r.json()
    except Exception:
        return None
    return None
