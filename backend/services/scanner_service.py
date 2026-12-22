"""Read-Only Scanner Orchestrator & Scan History Service.

Executes real Semgrep / Trivy CLIs when installed locally (in strict read-only mode
with safe extraction and timeouts), and transparently falls back to NEXORA's built-in
static & manifest analyzer when external CLIs are unavailable.
NEVER pretends an external scanner ran if it was not installed.
"""

import json
import shutil
import subprocess
import tempfile
import uuid
import zipfile
from pathlib import Path
from typing import Any

from database.connection import get_db, rows_to_dicts
from database.models import utc_now
from security.validators import validate_zip_archive
from services.application_profiler import profile_uploaded_zip


def get_available_scanners() -> dict[str, bool]:
    return {
        "semgrep_cli": shutil.which("semgrep") is not None,
        "trivy_cli": shutil.which("trivy") is not None,
        "nexora_builtin_static": True,
    }


def _safe_extract_for_scan(zip_path: Path, dest_dir: Path) -> None:
    """Safely extracts already-validated archive entries into an isolated temp dir."""
    validate_zip_archive(zip_path)
    root = dest_dir.resolve()
    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            name = info.filename.replace("\\", "/")
            if "__MACOSX" in name or "node_modules/" in name or "/.git/" in name or "__pycache__/" in name:
                continue
            target = (root / name).resolve()
            if not str(target).startswith(str(root)):
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info) as src, target.open("wb") as out:
                out.write(src.read())


def _run_semgrep_dir(target_dir: Path) -> tuple[list[dict[str, Any]], str]:
    if not shutil.which("semgrep"):
        return [], "semgrep_not_installed"
    try:
        proc = subprocess.run(
            ["semgrep", "--config", "auto", "--json", "--quiet", str(target_dir)],
            capture_output=True,
            text=True,
            timeout=90,
        )
        data = json.loads(proc.stdout or "{}")
        results = data.get("results") or []
        findings: list[dict[str, Any]] = []
        for item in results[:25]:
            extra = item.get("extra") or {}
            sev_raw = (extra.get("severity") or "WARNING").upper()
            sev = {"ERROR": "high", "WARNING": "medium", "INFO": "low"}.get(sev_raw, "medium")
            rel_path = str(Path(item.get("path", "")).name)
            try:
                rel_path = str(Path(item.get("path", "")).resolve().relative_to(target_dir.resolve())).replace("\\", "/")
            except Exception:
                pass
            findings.append({
                "rule_id": item.get("check_id", "semgrep-rule"),
                "category": "Security Weaknesses",
                "severity": sev,
                "file": rel_path,
                "line": (item.get("start") or {}).get("line", 1),
                "title": f"Semgrep: {item.get('check_id', 'rule').split('.')[-1]} ({rel_path})",
                "description": extra.get("message", "Semgrep static security finding."),
                "finding_type": "confirmed_tool_finding",
                "scanner_name": "Semgrep CLI",
                "snippet": str(extra.get("lines", ""))[:140],
            })
        return findings, "semgrep_cli"
    except Exception as exc:
        return [], f"semgrep_error:{exc.__class__.__name__}"


def _run_trivy_dir(target_dir: Path) -> tuple[list[dict[str, Any]], str]:
    if not shutil.which("trivy"):
        return [], "trivy_not_installed"
    try:
        proc = subprocess.run(
            ["trivy", "fs", "--scanners", "vuln", "--format", "json", "--quiet", str(target_dir)],
            capture_output=True,
            text=True,
            timeout=90,
        )
        data = json.loads(proc.stdout or "{}")
        findings: list[dict[str, Any]] = []
        for res in (data.get("Results") or []):
            target_file = res.get("Target", "manifest")
            for v in (res.get("Vulnerabilities") or [])[:15]:
                sev = (v.get("Severity") or "MEDIUM").lower()
                if sev not in ("critical", "high", "medium", "low"):
                    sev = "medium"
                findings.append({
                    "rule_id": v.get("VulnerabilityID", "CVE"),
                    "category": "Dependency Vulnerabilities",
                    "severity": sev,
                    "file": target_file,
                    "line": 1,
                    "title": f"Trivy: {v.get('VulnerabilityID')} in {v.get('PkgName')}@{v.get('InstalledVersion')}",
                    "description": v.get("Title") or v.get("Description", "Known vulnerable dependency."),
                    "finding_type": "confirmed_tool_finding",
                    "scanner_name": "Trivy CLI",
                    "snippet": f"{v.get('PkgName')} {v.get('InstalledVersion')} -> fixed in {v.get('FixedVersion', 'check advisory')}",
                })
        return findings, "trivy_cli"
    except Exception as exc:
        return [], f"trivy_error:{exc.__class__.__name__}"


def scan_uploaded_zip_with_best_engines(zip_path: Path, app_name: str = "") -> tuple[dict[str, Any], list[str]]:
    """Runs safe validation, profiler, and real Semgrep/Trivy CLIs when installed."""
    validate_zip_archive(zip_path)
    profile = profile_uploaded_zip(zip_path, app_name=app_name)
    engines_used = ["nexora_builtin_static"]

    # Stamp built-in scanner_name transparently
    for f in profile.get("static_findings", []):
        f.setdefault("scanner_name", "NEXORA Built-in Read-Only Static Scanner")

    if shutil.which("semgrep") or shutil.which("trivy"):
        with tempfile.TemporaryDirectory(prefix="nexora_scan_") as tmp:
            tdir = Path(tmp)
            _safe_extract_for_scan(zip_path, tdir)
            if shutil.which("semgrep"):
                sg_findings, sg_status = _run_semgrep_dir(tdir)
                if sg_status == "semgrep_cli":
                    engines_used.append("semgrep_cli")
                    profile["static_findings"].extend(sg_findings)
            if shutil.which("trivy"):
                tv_findings, tv_status = _run_trivy_dir(tdir)
                if tv_status == "trivy_cli":
                    engines_used.append("trivy_cli")
                    profile["static_findings"].extend(tv_findings)

    return profile, engines_used


def record_scan_history(
    application_id: str,
    scan_type: str,
    scanner_engine: str,
    files_indexed: int,
    findings_count: int,
    new_incidents_count: int,
    deduplicated_count: int,
    summary: str,
    status: str = "completed",
    is_demo: bool = False,
) -> dict[str, Any]:
    scan_id = f"SCN-{uuid.uuid4().hex[:8].upper()}"
    now = utc_now()
    with get_db() as conn:
        conn.execute(
            """INSERT INTO scan_history
               (id, application_id, scan_type, scanner_engine, status, files_indexed,
                findings_count, new_incidents_count, deduplicated_count, summary, is_demo, started_at, completed_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                scan_id, application_id, scan_type, scanner_engine, status, files_indexed,
                findings_count, new_incidents_count, deduplicated_count, summary, int(is_demo), now, now,
            ),
        )
    return {
        "id": scan_id,
        "application_id": application_id,
        "scan_type": scan_type,
        "scanner_engine": scanner_engine,
        "status": status,
        "files_indexed": files_indexed,
        "findings_count": findings_count,
        "new_incidents_count": new_incidents_count,
        "deduplicated_count": deduplicated_count,
        "summary": summary,
        "is_demo": is_demo,
        "completed_at": now,
    }


def list_scan_history(application_id: str | None = None, limit: int = 30) -> list[dict[str, Any]]:
    with get_db() as conn:
        if application_id:
            rows = rows_to_dicts(
                conn.execute(
                    "SELECT * FROM scan_history WHERE application_id = ? ORDER BY started_at DESC LIMIT ?",
                    (application_id, limit),
                ).fetchall()
            )
        else:
            rows = rows_to_dicts(
                conn.execute("SELECT * FROM scan_history ORDER BY started_at DESC LIMIT ?", (limit,)).fetchall()
            )
    for r in rows:
        r["is_demo"] = bool(r.get("is_demo"))
    return rows
