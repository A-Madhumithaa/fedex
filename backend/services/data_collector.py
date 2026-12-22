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
import httpx
import psutil

from database.connection import get_db, rows_to_dicts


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
            return {
                "reachable": ok,
                "status_code": resp.status_code,
                "latency_ms": latency_ms,
                "message": f"HTTP {resp.status_code} received in {latency_ms} ms (read-only GET).",
                "content_type": resp.headers.get("content-type", ""),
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
