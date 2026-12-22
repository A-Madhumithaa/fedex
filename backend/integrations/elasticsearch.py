"""Read-only Elasticsearch logs adapter."""

import httpx
from config import settings


async def check_elasticsearch_status(url: str | None = None, api_key: str | None = None) -> dict:
    endpoint = (url or settings.ELASTICSEARCH_URL or "").strip().rstrip("/")
    if not endpoint:
        return {
            "provider": "elasticsearch",
            "status": "not_configured",
            "connected": False,
            "read_only": True,
            "message": "Set ELASTICSEARCH_URL and ELASTICSEARCH_API_KEY (read-only) in backend/.env.",
        }
    headers = {}
    key = api_key or settings.ELASTICSEARCH_API_KEY
    if key:
        headers["Authorization"] = f"ApiKey {key}"
    try:
        async with httpx.AsyncClient(timeout=6.0) as client:
            r = await client.get(endpoint, headers=headers)
            if r.status_code == 200:
                return {
                    "provider": "elasticsearch",
                    "status": "connected",
                    "connected": True,
                    "read_only": True,
                    "endpoint": endpoint,
                    "message": "Read-only Elasticsearch cluster reachable.",
                }
            return {
                "provider": "elasticsearch",
                "status": "error",
                "connected": False,
                "read_only": True,
                "message": f"Elasticsearch returned HTTP {r.status_code}.",
            }
    except Exception as exc:
        return {
            "provider": "elasticsearch",
            "status": "unreachable",
            "connected": False,
            "read_only": True,
            "message": f"Unable to reach Elasticsearch ({exc.__class__.__name__}).",
        }
