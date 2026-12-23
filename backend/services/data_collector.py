"""Data Collector Service.

Supports:
- Real local host metrics via psutil (for authorized local runtime monitoring).
- Real read-only HTTP GET probe against authorized running URLs.
- Clearly labeled DEMO telemetry strictly isolated to demo applications.
"""

from datetime import datetime, timedelta, timezone
import math
import random
import time
from urllib.parse import urlparse
import httpx
import psutil

from database.connection import get_db, rows_to_dicts

_TELEMETRY_RANGES = {
    "cpu_percent": (0.0, 100.0),
    "memory_percent": (0.0, 100.0),
    "disk_percent": (0.0, 100.0),
    "network_mbps": (0.0, 100000.0),
    "api_latency_ms": (0.0, 600000.0),
    "error_rate_percent": (0.0, 100.0),
    "availability_percent": (0.0, 100.0),
}


def _extract_telemetry_json(payload: object) -> dict:
    """Safely extracts numeric runtime telemetry fields if an app's /health JSON exposes them."""
    if not isinstance(payload, dict):
        return {}
    candidate = payload.get("metrics") if isinstance(payload.get("metrics"), dict) else payload
    extracted: dict = {}
    for key, (low, high) in _TELEMETRY_RANGES.items():
        val = candidate.get(key)
        if isinstance(val, bool) or not isinstance(val, (int, float)):
            continue
        fval = float(val)
        if math.isfinite(fval) and low <= fval <= high:
            extracted[key] = round(fval, 2)
    return extracted


def _is_loopback_url(url: str) -> bool:
    host = (urlparse((url or "").strip()).hostname or "").lower()
    return host in ("127.0.0.1", "localhost", "::1")


def _infer_runtime_from_http(target_url: str, headers: dict, body_preview: str) -> dict:
    """Safely infers web server/framework hints from real HTTP response headers and HTML."""
    server = (headers.get("server") or "").strip()
    powered = (headers.get("x-powered-by") or "").strip()
    combined = f"{server} {powered}".lower()
    body_l = (body_preview or "")[:12000].lower()

    lang = ""
    framework = ""
    frontend = ""
    backend = ""

    if "express" in combined:
        lang, framework, backend = "JavaScript", "Express", powered or "Express"
    elif "next" in combined or "__next_data__" in body_l:
        lang, framework, frontend = "TypeScript / JS", "Next.js", "Next.js"
    elif "uvicorn" in combined or "fastapi" in combined:
        lang, framework, backend = "Python", "FastAPI", server or "Uvicorn"
    elif "werkzeug" in combined or "flask" in combined:
        lang, framework, backend = "Python", "Flask", server or "Werkzeug"
    elif "gunicorn" in combined or "django" in combined or "csrftoken" in body_l:
        lang, framework, backend = "Python", "Django", server or "Python WSGI"
    elif "php" in combined:
        lang, backend = "PHP", powered or server
    elif "asp.net" in combined or "kestrel" in combined:
        lang, framework, backend = "C#", "ASP.NET Core", server or powered
    elif server:
        backend = server

    if not frontend:
        if "data-reactroot" in body_l or "__react" in body_l:
            frontend = "React"
        elif "ng-version" in body_l:
            frontend = "Angular"
        elif "data-v-" in body_l or "__vue__" in body_l:
            frontend = "Vue.js"

    if not framework:
        parts = [p for p in (backend, frontend) if p]
        if parts:
            framework = ", ".join(parts)

    out: dict = {}
    if lang:
        out["language"] = lang
    if framework:
        out["framework"] = framework
    if frontend:
        out["frontend_tech"] = frontend
    if backend:
        out["backend_tech"] = backend
    return out


def build_metric_point_from_probe(application_id: str, timestamp: str, probe: dict, target_url: str) -> dict:
    """Builds a real metrics_snapshots point from an HTTP probe (+ local psutil only for loopback targets)."""
    telemetry = probe.get("telemetry") if isinstance(probe.get("telemetry"), dict) else {}
    status_code = probe.get("status_code") or (200 if probe.get("reachable") else 500)
    default_err = 0.0 if (probe.get("reachable") and status_code < 400) else 100.0
    default_avail = 100.0 if probe.get("reachable") else 0.0

    cpu = telemetry.get("cpu_percent")
    mem = telemetry.get("memory_percent")
    disk = telemetry.get("disk_percent")
    net = telemetry.get("network_mbps") if telemetry.get("network_mbps") is not None else probe.get("measured_mbps")
    lat = telemetry.get("api_latency_ms") if telemetry.get("api_latency_ms") is not None else probe.get("latency_ms")
    err = telemetry.get("error_rate_percent") if telemetry.get("error_rate_percent") is not None else default_err
    avail = telemetry.get("availability_percent") if telemetry.get("availability_percent") is not None else default_avail

    used_psutil = False
    if probe.get("reachable") and _is_loopback_url(target_url) and any(v is None for v in (cpu, mem, disk, net)):
        host = collect_local_system_metrics()
        used_psutil = True
        cpu = host["cpu_percent"] if cpu is None else cpu
        mem = host["memory_percent"] if mem is None else mem
        disk = host["disk_percent"] if disk is None else disk
        net = host["network_mbps"] if net is None else net

    if telemetry and used_psutil:
        source_label = "real_http_telemetry+psutil"
    elif telemetry:
        source_label = "real_http_telemetry"
    elif used_psutil:
        source_label = "real_http_probe+psutil"
    else:
        source_label = "real_http_probe"

    anomaly = (
        not probe.get("reachable")
        or (lat is not None and lat >= 500)
        or (err is not None and err >= 5.0)
        or (cpu is not None and cpu >= 85.0)
        or (mem is not None and mem >= 85.0)
    )
    return {
        "application_id": application_id,
        "timestamp": timestamp,
        "cpu_percent": cpu,
        "memory_percent": mem,
        "disk_percent": disk,
        "network_mbps": net,
        "api_latency_ms": lat,
        "error_rate_percent": err,
        "availability_percent": avail,
        "is_demo": False,
        "anomaly_flag": 1 if anomaly else 0,
        "source_label": source_label,
    }


def collect_local_system_metrics() -> dict:
    """Reads real host CPU, memory, disk, and network stats using psutil."""
    cpu = float(psutil.cpu_percent(interval=0.1))
    mem = float(psutil.virtual_memory().percent)
    try:
        disk = float(psutil.disk_usage("/").percent)
    except Exception:
        disk = float(psutil.disk_usage("C:\\").percent)
    net_io = psutil.net_io_counters()
    net_mbps = round(((net_io.bytes_sent + net_io.bytes_recv) % (50 * 1024 * 1024)) / (1024 * 1024), 2)
    return {
        "cpu_percent": round(cpu, 1),
        "memory_percent": round(mem, 1),
        "disk_percent": round(disk, 1),
        "network_mbps": max(1.2, net_mbps),
        "api_latency_ms": None,
        "error_rate_percent": None,
        "availability_percent": 100.0,
        "is_demo": False,
        "source_label": "real_psutil_host",
    }


async def probe_application_url(url: str) -> dict:
    """Performs a safe, SSRF-checked read-only HTTP GET probe against an authorized URL."""
    from security.validators import validate_probe_url

    target = (url or "").strip()
    ok_url, reason = validate_probe_url(target)
    if not ok_url:
        return {
            "reachable": False,
            "status_code": None,
            "latency_ms": None,
            "message": reason,
            "blocked_by_ssrf": True,
            "read_only": True,
        }
    started = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
            resp = await client.get(target, headers={"User-Agent": "NEXORA-AI-ReadOnly-HealthProbe"})
            latency_ms = round((time.perf_counter() - started) * 1000, 1)
            ok = resp.status_code < 500
            content_type = resp.headers.get("content-type", "")
            resp_bytes = len(resp.content or b"")
            elapsed_s = max(0.005, latency_ms / 1000.0)
            measured_mbps = round(max(0.01, (resp_bytes * 8) / (elapsed_s * 1_000_000)), 2) if ok else 0.0
            telemetry: dict = {}
            runtime_info: dict = {}
            telemetry_history: list[dict] = []
            if "json" in content_type.lower():
                try:
                    raw_json = resp.json()
                    telemetry = _extract_telemetry_json(raw_json)
                    if isinstance(raw_json, dict) and isinstance(raw_json.get("runtime"), dict):
                        rt = raw_json["runtime"]
                        for k in ("language", "framework", "frontend_tech", "backend_tech"):
                            v = rt.get(k)
                            if isinstance(v, str) and v.strip():
                                runtime_info[k] = v.strip()[:80]
                    if isinstance(raw_json, dict) and isinstance(raw_json.get("metrics_history"), list):
                        for item in raw_json["metrics_history"][-24:]:
                            if not isinstance(item, dict):
                                continue
                            vals = _extract_telemetry_json(item)
                            if vals:
                                vals["timestamp"] = str(item.get("timestamp") or "")
                                telemetry_history.append(vals)
                except Exception:
                    telemetry = {}
            if not runtime_info:
                runtime_info = _infer_runtime_from_http(target, dict(resp.headers), resp.text or "")
            source_bundle: dict | None = None
            if ok and _is_loopback_url(target):
                parsed = urlparse(target)
                manifest_url = f"{parsed.scheme}://{parsed.netloc}/nexora-source"
                try:
                    sr = await client.get(manifest_url, timeout=2.5, headers={"User-Agent": "NEXORA-AI-ReadOnly-SourceProbe"})
                    if sr.status_code == 200 and "json" in sr.headers.get("content-type", "").lower():
                        sb = sr.json()
                        if isinstance(sb, dict) and isinstance(sb.get("paths"), list) and isinstance(sb.get("files"), dict):
                            source_bundle = {
                                "paths": [str(p) for p in sb["paths"][:500]],
                                "files": {str(k): str(v) for k, v in list(sb["files"].items())[:120] if len(str(v)) <= 200_000},
                            }
                except Exception:
                    source_bundle = None
            return {
                "reachable": ok,
                "status_code": resp.status_code,
                "latency_ms": latency_ms,
                "measured_mbps": measured_mbps,
                "message": f"HTTP {resp.status_code} received in {latency_ms} ms (read-only GET).",
                "content_type": content_type,
                "telemetry": telemetry,
                "telemetry_history": telemetry_history,
                "runtime_info": runtime_info,
                "source_bundle": source_bundle,
                "read_only": True,
            }
    except Exception as exc:
        latency_ms = round((time.perf_counter() - started) * 1000, 1)
        return {
            "reachable": False,
            "status_code": None,
            "latency_ms": latency_ms,
            "message": f"Could not reach {target} ({exc.__class__.__name__}).",
            "read_only": True,
        }


def generate_demo_metric_series(app_id: str, points: int = 36, spike_profile: str = "normal") -> list[dict]:
    """Generates clearly marked DEMO telemetry series for sample applications."""
    rng = random.Random(hash(app_id) & 0xFFFFFFFF)
    now = datetime.now(timezone.utc)
    series: list[dict] = []
    for i in range(points):
        ts = (now - timedelta(minutes=(points - 1 - i) * 5)).isoformat()
        wave = math.sin(i / 4.0)
        is_spike = spike_profile in ("cpu", "memory", "api") and i >= points - 9
        cpu = 42 + wave * 10 + rng.uniform(-4, 5)
        mem = 54 + wave * 6 + rng.uniform(-3, 4)
        disk = 48 + i * 0.12 + rng.uniform(-1, 1)
        net = 18 + abs(wave) * 12 + rng.uniform(-2, 4)
        lat = 115 + abs(wave) * 35 + rng.uniform(-12, 18)
        err = 0.4 + rng.uniform(0, 0.5)
        avail = 99.92
        anomaly = 0

        if is_spike:
            if spike_profile == "cpu":
                cpu = 84 + (i - (points - 9)) * 1.6 + rng.uniform(-2, 2)
                lat = 340 + (i - (points - 9)) * 45 + rng.uniform(-15, 25)
                err = 2.1 + rng.uniform(0, 1.8)
                avail = 98.4
                anomaly = 1
            elif spike_profile == "memory":
                mem = 76 + (i - (points - 9)) * 2.4 + rng.uniform(-1, 1.5)
                cpu = 61 + rng.uniform(-3, 5)
                lat = 280 + (i - (points - 9)) * 30
                err = 1.6 + rng.uniform(0, 1.1)
                avail = 98.9
                anomaly = 1
            elif spike_profile == "api":
                lat = 620 + rng.uniform(40, 260)
                err = 6.2 + rng.uniform(0.5, 4.1)
                avail = 95.8
                anomaly = 1

        series.append({
            "application_id": app_id,
            "timestamp": ts,
            "cpu_percent": round(min(99.5, max(5.0, cpu)), 1),
            "memory_percent": round(min(98.5, max(10.0, mem)), 1),
            "disk_percent": round(min(95.0, max(12.0, disk)), 1),
            "network_mbps": round(max(1.0, net), 1),
            "api_latency_ms": round(max(20.0, lat), 1),
            "error_rate_percent": round(max(0.0, err), 2),
            "availability_percent": round(min(100.0, max(85.0, avail)), 2),
            "is_demo": 1,
            "anomaly_flag": anomaly,
            "source_label": "Telemetry Collector",
        })
    return series


def save_metric_point(point: dict) -> None:
    with get_db() as conn:
        conn.execute(
            """INSERT INTO metrics_snapshots
               (application_id, timestamp, cpu_percent, memory_percent, disk_percent, network_mbps,
                api_latency_ms, error_rate_percent, availability_percent, is_demo, anomaly_flag, source_label)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                point["application_id"],
                point["timestamp"],
                point.get("cpu_percent"),
                point.get("memory_percent"),
                point.get("disk_percent"),
                point.get("network_mbps"),
                point.get("api_latency_ms"),
                point.get("error_rate_percent"),
                point.get("availability_percent"),
                int(bool(point.get("is_demo"))),
                int(bool(point.get("anomaly_flag"))),
                point.get("source_label", "unavailable"),
            ),
        )


def get_app_metrics(app_id: str, limit: int = 36) -> list[dict]:
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM metrics_snapshots WHERE application_id = ? ORDER BY timestamp DESC LIMIT ?",
            (app_id, limit),
        ).fetchall()
        data = rows_to_dicts(rows)
        data.reverse()
        return data
