"""Evidence-Grounded Advisory Solution Recommendation Engine.

Generates incident- and evidence-specific troubleshooting recommendations by extracting:
- Exact affected component, file paths, line numbers, and scanner rule IDs
- Exact measured metric values (CPU %, memory %, latency ms, error %, baseline -> peak)
- Exact package names, versions, and CVE advisories
- Matched supporting evidence IDs per recommendation (not the same generic list for all)

All generated recommendations are strictly ADVISORY:
- human_review_required = True
- implemented = False
Never claims a fix has been applied automatically.
"""

import re
import uuid
from typing import Any


def _extract_file_locs(incident: dict[str, Any], evidence_records: list[dict[str, Any]]) -> list[str]:
    locs: list[str] = []
    for e in evidence_records:
        fp = (e.get("file_path") or "").strip()
        if fp:
            ln = e.get("line_number")
            tag = f"{fp}:{ln}" if ln else fp
            if tag not in locs:
                locs.append(tag)
    corpus = f"{incident.get('title', '')} {incident.get('description', '')} {incident.get('affected_component', '')}"
    for m in re.findall(r"\b[\w./-]+\.(?:py|ts|tsx|js|jsx|json|yml|yaml|toml|java|go|rb|php|sql)(?::\d+)?\b|Dockerfile\b", corpus):
        if m not in locs:
            locs.append(m)
    return locs


def _extract_metrics(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    m_range = re.search(r"from\s+(\d+(?:\.\d+)?%)\s+to\s+(\d+(?:\.\d+)?%)", text, re.I)
    if m_range:
        out["baseline"] = m_range.group(1)
        out["peak"] = m_range.group(2)
    m_pct = re.search(r"(\d+(?:\.\d+)?)\s*%", text)
    if m_pct and "peak" not in out:
        out["peak"] = f"{m_pct.group(1)}%"
    m_ms = re.search(r"(\d+(?:\.\d+)?)\s*ms", text, re.I)
    if m_ms:
        out["latency"] = f"{m_ms.group(1)} ms"
    m_thresh = re.search(r"(?:above|threshold[:\s]+)\s*(\d+(?:\.\d+)?\s*(?:ms|%))", text, re.I)
    if m_thresh:
        out["threshold"] = m_thresh.group(1)
    m_dur = re.search(r"over\s+(\d+\s+(?:minutes?|hours?|days?))", text, re.I)
    if m_dur:
        out["duration"] = m_dur.group(1)
    m_window = re.search(r"(?:during|every)\s+([a-z0-9\- ]{4,36}?(?:windows?|exports?|rollups?|syncs?|batches?))", text, re.I)
    if m_window:
        out["window"] = m_window.group(1).strip()
    return out


def _extract_package_and_cve(text: str) -> dict[str, str]:
    out: dict[str, str] = {}
    m_pkg_at = re.search(r"\b([a-zA-Z0-9_.\-/]+)[@]([0-9]+\.[0-9]+(?:\.[0-9]+)?)\b", text)
    m_pkg_eq = re.search(r"\b([a-zA-Z0-9_.\-]+)\s*==\s*([0-9]+\.[0-9]+(?:\.[0-9]+)?)\b", text)
    if m_pkg_at:
        out["package"] = m_pkg_at.group(1)
        out["version"] = m_pkg_at.group(2)
    elif m_pkg_eq:
        out["package"] = m_pkg_eq.group(1)
        out["version"] = m_pkg_eq.group(2)
    m_fix = re.search(r"<\s*([0-9]+\.[0-9]+(?:\.[0-9]+)?)", text)
    if m_fix:
        out["patched"] = m_fix.group(1)
    m_cve = re.search(r"\bCVE-\d{4}-\d{4,7}\b", text, re.I)
    if m_cve:
        out["cve"] = m_cve.group(0).upper()
    return out


def _match_evidence(evidence_records: list[dict[str, Any]], keywords: tuple[str, ...], fallback_max: int = 3) -> list[dict[str, Any]]:
    matched: list[dict[str, Any]] = []
    for e in evidence_records:
        blob = " ".join([
            str(e.get("description") or ""),
            str(e.get("source_system") or ""),
            str(e.get("related_agent") or ""),
            str(e.get("evidence_type") or ""),
            str(e.get("raw_snippet") or ""),
            str(e.get("file_path") or ""),
        ]).lower()
        if any(k in blob for k in keywords):
            matched.append(e)
    return matched[:5] if matched else evidence_records[:fallback_max]


def _derive_validation_and_rollback(title: str, rationale: str, risk: str) -> tuple[str, str]:
    blob = f"{title} {rationale}".lower()
    if any(k in blob for k in ("secret", "credential", "key", "token", ".env")):
        return (
            "Re-run read-only secret scan on the branch and verify the app authenticates cleanly using the rotated secret from environment variables.",
            "Keep the previous key disabled once rotated; if an old service fails to authenticate, issue a temporary scoped key via secret manager instead of restoring hardcoded literals.",
        )
    if "sql" in blob or "parameterized" in blob:
        return (
            "Execute staging integration tests with normal queries plus SQL-injection payloads (quotes, OR 1=1) and confirm queries bind parameters safely.",
            "Revert the commit on the feature branch if valid queries fail formatting; do not re-expose unparameterized concatenation to public traffic.",
        )
    if "eval" in blob or "exec" in blob:
        return (
            "Run unit tests covering valid expressions and rejected malicious strings, then re-run static analysis to confirm zero eval/exec findings remain.",
            "Rollback the branch commit only in staging; keep input validation and allowlisting active if reverting.",
        )
    if "upgrade" in blob or "reachability" in blob or "lodash" in blob or "cve" in blob or "package" in blob:
        return (
            "Run the full unit/integration test suite after regenerating the lockfile and re-scan manifests (Trivy / dependency check) to confirm the advisory clears.",
            "Revert package.json and lockfile changes to the previous pinned versions in Git if regression tests fail, then document compensating controls.",
        )
    if "docker" in blob or "image" in blob or "healthcheck" in blob or "non-root" in blob:
        return (
            "Build and start the container in staging, verify HEALTHCHECK transitions to 'healthy', and confirm process UID is non-root.",
            "Roll back to the previous image tag/digest in staging deployment manifests if startup permissions or health probes fail.",
        )
    if "cpu" in blob or "batch" in blob or "throttle" in blob:
        return (
            "Replay peak load in staging and confirm sustained CPU remains below 80% with API p95 latency within target SLA for at least 15 minutes.",
            "Restore previous worker concurrency/batch size config if job backlog grows excessively or SLA deadlines slip.",
        )
    if "memory" in blob or "heap" in blob or "buffer" in blob:
        return (
            "Run a multi-hour soak test in staging comparing heap snapshots before and after GC to confirm flat memory utilization.",
            "Revert the streaming/caching change via Git release rollback if payload output corrupts or throughput drops.",
        )
    if "latency" in blob or "rollup" in blob or "decouple" in blob:
        return (
            "Benchmark p95/p99 endpoint latency in staging under synthetic burst traffic and confirm errors stay near 0%.",
            "Switch back to synchronous handling behind a feature flag only if async queue consumers stall or drop tasks.",
        )
    if "database" in blob or "explain" in blob or "pool" in blob:
        return (
            "Re-run EXPLAIN ANALYZE on a staging clone and monitor active connection counts and wait times under load.",
            "Drop newly added indexes concurrently or revert pool settings to prior known-good values if write latency regresses.",
        )
    if "cors" in blob or "timeout" in blob or "tls" in blob or "https" in blob or "xss" in blob:
        return (
            "Verify authorized frontend origins, TLS handshake success, timeout enforcement, and sanitized HTML rendering via staging smoke tests.",
            "Temporarily restore prior endpoint config in staging only if legitimate clients are blocked; preserve encryption/allowlists in production.",
        )
    if "console.log" in blob or "logger" in blob:
        return (
            "Confirm structured logs emit at expected levels without sensitive fields and ESLint/static scan reports zero stray console.log warnings.",
            "Revert the logging commit safely in Git if downstream log parsers expect the previous format.",
        )
    return (
        "Validate the change in an isolated staging environment with targeted regression tests and re-run NEXORA's read-only scan to confirm the signal clears.",
        f"Prepare a standard Git revert ({risk} risk change); verify monitoring returns to baseline if rolled back.",
    )


def _make_rec(
    title: str,
    steps: list[str],
    rationale: str,
    ev_slice: list[dict[str, Any]],
    impact: str,
    priority: str,
    risk: str,
    validation_approach: str = "",
    rollback_considerations: str = "",
) -> dict[str, Any]:
    val_text, rb_text = _derive_validation_and_rollback(title, rationale, risk)
    return {
        "id": f"REC-{uuid.uuid4().hex[:8].upper()}",
        "title": title,
        "action_steps": steps,
        "rationale": rationale,
        "supporting_evidence_ids": [e["id"] for e in ev_slice if e.get("id")],
        "expected_impact": impact,
        "priority": priority,
        "risk_level": risk,
        "validation_approach": validation_approach or val_text,
        "rollback_considerations": rollback_considerations or rb_text,
        "human_review_required": 1,
        "implemented": 0,
        "verification_status": "pending",
        "verification_notes": "",
    }


def generate_recommendations(
    incident: dict[str, Any],
    primary_hypothesis: dict[str, Any] | None,
    evidence_records: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    cat = (incident.get("category") or "").lower()
    title = incident.get("title") or "reported anomaly"
    desc = incident.get("description") or ""
    full_text = f"{title}. {desc}"
    full_l = full_text.lower()
    comp = incident.get("affected_component") or "target component"
    hyp_title = primary_hypothesis["title"] if primary_hypothesis else title

    file_locs = _extract_file_locs(incident, evidence_records)
    primary_loc = file_locs[0] if file_locs else comp
    metrics = _extract_metrics(full_text)
    pkg = _extract_package_and_cve(full_text)

    # Pull concrete evidence snippet previews to cite directly (clean internal source prefixes)
    raw_ev_summary = next(
        (e["description"].strip() for e in evidence_records if e.get("description")),
        f"initial signal on {comp}",
    )
    ev_summary = re.sub(r"\bdemo_", "", raw_ev_summary, flags=re.I)

    recs: list[dict[str, Any]] = []

    # 1. Hardcoded secret / credential exposure
    if "secret" in full_l or "api key" in full_l or "apikey" in full_l or "hardcoded" in full_l or "credential" in full_l or "token" in full_l:
        ev_sec = _match_evidence(evidence_records, ("secret", "security", "static", "key", "token", primary_loc.lower()))
        recs.append(_make_rec(
            title=f"Rotate exposed credential & remove secret from {primary_loc}",
            steps=[
                f"Open `{primary_loc}` and confirm whether the flagged literal is a live key or test placeholder.",
                "If real, revoke and rotate it immediately in the issuing provider console.",
                f"Replace the literal in `{primary_loc}` with an environment variable / secret manager reference.",
                "Verify whether the commit was pushed to Git history before closing this advisory.",
            ],
            rationale=f"Triggered by static security evidence on `{primary_loc}` ({ev_summary}). Cites {len(ev_sec)} matching record(s).",
            ev_slice=ev_sec,
            impact=f"Eliminates credential leakage exposure from `{primary_loc}` without breaking runtime config.",
            priority="critical",
            risk="low",
        ))
        recs.append(_make_rec(
            title=f"Add pre-commit secret guard for {comp}",
            steps=[
                "Enable read-only secret scanning (e.g., Gitleaks / Semgrep rule) in CI pull-request checks.",
                "Confirm `.env` and key files are listed in `.gitignore` and never bundled in builds.",
            ],
            rationale=f"Prevents repeated hardcoded credential findings like the one observed in `{primary_loc}`.",
            ev_slice=ev_sec,
            impact="Stops accidental secret commits before code review.",
            priority="high",
            risk="low",
        ))
        return recs

    # 2. Dynamic eval() / exec() code execution
    if "eval(" in full_l or "exec(" in full_l or "dynamic eval" in full_l or "code execution" in full_l:
        ev_code = _match_evidence(evidence_records, ("eval", "exec", "static", "code", "security", primary_loc.lower()))
        is_py = ".py" in primary_loc.lower() or "python" in full_l
        safe_alt = "`ast.literal_eval()` or a strict parser/mapping" if is_py else "`JSON.parse()` or an allowlisted expression parser"
        recs.append(_make_rec(
            title=f"Eliminate unsafe dynamic execution at {primary_loc}",
            steps=[
                f"Inspect `{primary_loc}` to verify whether untrusted user/request input reaches `eval()` / `exec()`.",
                f"Replace dynamic evaluation with {safe_alt}.",
                "Validate allowed input types and bounds before processing.",
            ],
            rationale=f"Flagged directly at `{primary_loc}` ({ev_summary}). Dynamic execution allows arbitrary code execution if input is attacker-controlled.",
            ev_slice=ev_code,
            impact=f"Removes remote code execution risk in `{primary_loc}` while preserving expected parsing behavior.",
            priority="critical",
            risk="medium",
        ))
        recs.append(_make_rec(
            title=f"Add regression tests for safe input handling in {primary_loc}",
            steps=[
                "Add unit tests covering valid payloads and rejected malicious expression strings.",
                "Re-run read-only static analysis in staging after the developer patch.",
            ],
            rationale=f"Confirms the replacement for `{primary_loc}` blocks code-injection inputs cleanly.",
            ev_slice=ev_code,
            impact="Prevents unsafe `eval()` patterns from returning in future commits.",
            priority="high",
            risk="low",
        ))
        return recs

    # 3. SQL injection / string-concatenated queries
    if "sql" in full_l or "injection" in full_l or "select * from" in full_l:
        ev_sql = _match_evidence(evidence_records, ("sql", "query", "database", "security", "static", primary_loc.lower()))
        recs.append(_make_rec(
            title=f"Convert concatenated SQL query in {primary_loc} to parameterized query",
            steps=[
                f"Inspect query construction at `{primary_loc}` and list every interpolated variable.",
                "Rewrite using parameterized placeholders (`?`, `$1`, or ORM bind parameters).",
                "Verify the database role used by this route has least-privilege read/write access.",
            ],
            rationale=f"Static evidence at `{primary_loc}` shows string concatenation in SQL (`{ev_summary}`).",
            ev_slice=ev_sql,
            impact="Blocks SQL injection attacks against backend data tables.",
            priority="critical",
            risk="medium",
        ))
        recs.append(_make_rec(
            title=f"Validate query inputs and add injection regression test for {comp}",
            steps=[
                "Enforce strict schema/type validation (e.g., integer/UUID check) at the API boundary.",
                "Add a staging test verifying quotes/SQL payloads are treated strictly as literal data.",
            ],
            rationale=f"Provides defense-in-depth alongside parameterized queries for `{primary_loc}`.",
            ev_slice=ev_sql,
            impact="Hardens endpoint input handling without changing valid query results.",
            priority="high",
            risk="low",
        ))
        return recs

    # 4. Dockerfile :latest / container config weakness
    if "docker" in full_l or ":latest" in full_l or "container" in cat:
        ev_cfg = _match_evidence(evidence_records, ("docker", "latest", "config", "container", "static"))
        recs.append(_make_rec(
            title=f"Pin immutable base image version in {primary_loc}",
            steps=[
                f"Replace unpinned `:latest` tag in `{primary_loc}` with an explicit version or SHA-256 digest.",
                "Confirm the container runs as a non-root user (`USER`).",
                "Test container build and startup in staging before promoting.",
            ],
            rationale=f"Configuration finding on `{primary_loc}` ({ev_summary}) risks non-reproducible builds and unreviewed upstream changes.",
            ev_slice=ev_cfg,
            impact="Ensures deterministic, auditable container deployments.",
            priority="high",
            risk="low",
        ))
        return recs

    # 5. Vulnerable / outdated dependency (exact pkg, version, CVE)
    if "dependency" in cat or "vulnerable" in full_l or "outdated" in full_l or pkg.get("package"):
        ev_dep = _match_evidence(evidence_records, ("dependency", "package", "manifest", "cve", "security", pkg.get("package", "").lower()))
        pkg_name = pkg.get("package") or "flagged package"
        pkg_ver = pkg.get("version") or "current version"
        cve_str = f" ({pkg['cve']})" if pkg.get("cve") else ""
        target_ver = f">= {pkg['patched']}" if pkg.get("patched") else "the latest patched compatible release"
        reach_hint = (
            "Search for `_.template`, `_.merge`, `_.zipObjectDeep`, or `_.set` call sites across the codebase."
            if pkg_name.lower() == "lodash"
            else f"Search imports of `{pkg_name}` across the codebase to confirm whether vulnerable functions execute on user input."
        )
        recs.append(_make_rec(
            title=f"Verify reachability of {pkg_name}@{pkg_ver}{cve_str} in {primary_loc}",
            steps=[
                f"Inspect `{primary_loc}` and lockfile to see whether `{pkg_name}@{pkg_ver}` is direct or transitive.",
                reach_hint,
                f"Review official advisory details{cve_str} to prioritize urgency before upgrading.",
            ],
            rationale=f"Manifest evidence confirmed `{pkg_name}@{pkg_ver}`{cve_str} declared in `{primary_loc}` ({ev_summary}).",
            ev_slice=ev_dep,
            impact=f"Establishes real runtime exploitability of `{pkg_name}` instead of upgrading blindly.",
            priority="high",
            risk="low",
        ))
        recs.append(_make_rec(
            title=f"Upgrade {pkg_name} to {target_ver} in an isolated branch",
            steps=[
                f"Create a feature branch and update `{pkg_name}` in `{primary_loc}` to {target_ver}.",
                "Regenerate the lockfile and run the full unit/integration test suite.",
                "Re-run dependency scanning (Trivy / manifest scan) to confirm zero remaining advisories.",
            ],
            rationale=f"Remediates the verified advisory{cve_str} in `{pkg_name}@{pkg_ver}` while protecting production from breaking changes.",
            ev_slice=ev_dep,
            impact=f"Eliminates known vulnerability exposure for `{pkg_name}` after staging verification.",
            priority="medium",
            risk="medium",
        ))
        return recs

    # 5b. Debug console.log / noisy logging left in source code
    if "console.log" in full_l or "debug log" in full_l or "perf-console" in full_l:
        ev_dbg = _match_evidence(evidence_records, ("console", "log", "static", primary_loc.lower()))
        recs.append(_make_rec(
            title=f"Replace debug console.log with structured logger at {primary_loc}",
            steps=[
                f"Review `{primary_loc}` and confirm whether the `console.log` outputs sensitive request or config details.",
                "Replace with a leveled structured logger (e.g., `pino`, `winston`, or `logging`) gated by `NODE_ENV`.",
                "Enable an ESLint `no-console` rule in CI to catch stray debug logs before merge.",
            ],
            rationale=f"Static check flagged a leftover debug `console.log` at `{primary_loc}` ({ev_summary}).",
            ev_slice=ev_dbg,
            impact=f"Reduces log noise and avoids accidental data leakage in `{primary_loc}`.",
            priority="low",
            risk="low",
        ))
        return recs

    # 5c. Committed .env / environment secrets file
    if "environment file" in full_l or ".env" in primary_loc.lower() and "cfg-env" in ev_summary.lower():
        ev_env = _match_evidence(evidence_records, ("env", "config", "secret", "static"))
        recs.append(_make_rec(
            title=f"Remove '{primary_loc}' from archive/repo and rotate listed keys",
            steps=[
                f"Rotate every real credential referenced inside `{primary_loc}` immediately.",
                "Add `.env`, `.env.local`, and `.env.production` to `.gitignore` and replace with a placeholder `.env.example`.",
                "Load secrets from your runtime environment or secret manager instead of bundling them.",
            ],
            rationale=f"Configuration scan detected populated environment variables bundled inside `{primary_loc}` ({ev_summary}).",
            ev_slice=ev_env,
            impact="Stops accidental leakage of database URIs, API keys, and tokens.",
            priority="critical",
            risk="low",
        ))
        return recs

    # 5d. XSS / Unsafe HTML sink
    if "xss" in full_l or "innerhtml" in full_l or "document.write" in full_l:
        ev_xss = _match_evidence(evidence_records, ("xss", "security", "static", primary_loc.lower()))
        recs.append(_make_rec(
            title=f"Sanitize or replace unsafe HTML sink at {primary_loc}",
            steps=[
                f"Inspect `{primary_loc}` to trace where the HTML string originates.",
                "Replace direct HTML injection with safe text rendering, or sanitize via DOMPurify before rendering.",
                "Add a Content-Security-Policy (CSP) header as defense-in-depth.",
            ],
            rationale=f"Static security finding flagged a potential XSS sink at `{primary_loc}` ({ev_summary}).",
            ev_slice=ev_xss,
            impact="Blocks injected scripts from executing in user browsers.",
            priority="high",
            risk="low",
        ))
        return recs

    # 5e. TLS verification disabled / plaintext external HTTP
    if "tls certificate" in full_l or "verify=false" in full_l or "rejectunauthorized" in full_l or "plaintext external http" in full_l:
        ev_net = _match_evidence(evidence_records, ("tls", "http", "network", "static", primary_loc.lower()))
        recs.append(_make_rec(
            title=f"Enforce encrypted & verified transport at {primary_loc}",
            steps=[
                f"Update `{primary_loc}` to use `https://` and remove `verify=False` / `rejectUnauthorized: false`.",
                "If using an internal CA, configure the trusted CA bundle instead of disabling TLS checks.",
                "Verify outbound requests in staging with certificate validation enabled.",
            ],
            rationale=f"Network scan detected insecure outbound transport configuration at `{primary_loc}` ({ev_summary}).",
            ev_slice=ev_net,
            impact="Protects credentials and payloads against man-in-the-middle interception.",
            priority="high",
            risk="low",
        ))
        return recs

    # 5f. Wildcard CORS / Missing outbound HTTP timeout
    if "cors" in full_l or "without an explicit timeout" in full_l:
        ev_api = _match_evidence(evidence_records, ("cors", "timeout", "api", "static", primary_loc.lower()))
        is_cors = "cors" in full_l
        recs.append(_make_rec(
            title=(
                f"Restrict wildcard CORS origins at {primary_loc}"
                if is_cors
                else f"Add explicit HTTP timeout at {primary_loc}"
            ),
            steps=(
                [
                    f"Replace `*` origin in `{primary_loc}` with an explicit allowlist of trusted frontend domains.",
                    "Confirm credentials (`allow_credentials=True`) are never combined with wildcard origins.",
                ]
                if is_cors
                else [
                    f"Add an explicit `timeout=(connect, read)` argument to the outbound request at `{primary_loc}`.",
                    "Add bounded retries with backoff only for idempotent GET/HEAD calls.",
                ]
            ),
            rationale=f"API reliability finding at `{primary_loc}` ({ev_summary}).",
            ev_slice=ev_api,
            impact="Prevents cross-origin abuse." if is_cors else "Prevents hung upstream APIs from blocking workers.",
            priority="medium",
            risk="low",
        ))
        return recs

    # 5g. Empty catch/except, mutable defaults, blocking sync/sleep calls
    if any(k in full_l for k in ("empty except", "empty catch", "mutable default", "readfilesync", "blocking time.sleep", "debugger breakpoint", "process.exit", "json.parse()", "string literal thrown", "generic bare exception")):
        ev_code = _match_evidence(evidence_records, ("static", "bug", "exception", "perf", primary_loc.lower()))
        recs.append(_make_rec(
            title=f"Remediate code-level flaw flagged at {primary_loc}",
            steps=[
                f"Review `{primary_loc}` directly against the flagged line snippet.",
                "Apply the language-safe pattern noted in the finding description (e.g., proper error logging, async I/O, input validation, or explicit error types).",
                "Add a targeted unit test in staging covering the failure case before deploying.",
            ],
            rationale=f"Read-only static analysis detected `{title}` at `{primary_loc}` ({ev_summary}).",
            ev_slice=ev_code,
            impact=f"Improves reliability and observability inside `{primary_loc}`.",
            priority="medium" if incident.get("severity") in ("high", "medium") else "low",
            risk="low",
        ))
        return recs

    # 5h. Dockerfile / docker-compose healthcheck & restart reliability
    if "healthcheck" in full_l or "restart policy" in full_l or "non-root user" in full_l:
        ev_svc = _match_evidence(evidence_records, ("docker", "healthcheck", "restart", "service", "config", "static"))
        recs.append(_make_rec(
            title=f"Harden container resilience & least-privilege settings in {primary_loc}",
            steps=[
                f"Inspect `{primary_loc}` and add a lightweight `HEALTHCHECK` probe and explicit non-root `USER` (for Dockerfiles).",
                "Ensure services define `restart: unless-stopped` in Compose so unexpected crashes recover cleanly.",
                "Validate container startup and health probe status in staging.",
            ],
            rationale=f"Container configuration finding on `{primary_loc}` ({ev_summary}).",
            ev_slice=ev_svc,
            impact="Improves uptime recovery and limits container blast radius.",
            priority="medium",
            risk="low",
        ))
        return recs

    # 5i. High disk utilization / network spike / availability drop (runtime)
    if "disk" in full_l or "storage" in full_l:
        ev_disk = _match_evidence(evidence_records, ("disk", "storage", "metric"))
        recs.append(_make_rec(
            title=f"Reclaim and monitor storage capacity on {comp}",
            steps=[
                "Inspect largest directories, rotated logs, caches, and temp artifacts in read-only mode.",
                "Verify automated log rotation and retention limits are configured.",
                "Confirm disk headroom stays safely below 80% after cleanup.",
            ],
            rationale=f"Runtime disk telemetry reported elevated storage consumption on `{comp}` ({ev_summary}).",
            ev_slice=ev_disk,
            impact="Prevents out-of-disk database failures and stalled writes.",
            priority="high",
            risk="low",
        ))
        return recs

    # 6. High CPU saturation (exact worker file, baseline->peak, duration)
    if "cpu" in full_l or ("performance" in cat and "memory" not in full_l):
        ev_cpu = _match_evidence(evidence_records, ("cpu", "process", "compute", "worker"))
        ev_chg = _match_evidence(evidence_records, ("change", "release", "commit", "deploy"))
        ev_health = _match_evidence(evidence_records, ("health", "latency", "api", "availability", "log"))
        peak_txt = f"{metrics['baseline']} -> {metrics['peak']}" if ("baseline" in metrics and "peak" in metrics) else metrics.get("peak", "above threshold")
        dur_txt = f" over {metrics['duration']}" if "duration" in metrics else ""
        recs.append(_make_rec(
            title=f"Profile hot functions inside {primary_loc} ({peak_txt})",
            steps=[
                f"Capture a read-only CPU flamegraph/profile on `{comp}` while CPU is at {metrics.get('peak', 'peak load')}.",
                f"Inspect `{primary_loc}` for synchronous loops, unbatched per-item processing, or heavy JSON/regex work{dur_txt}.",
                "Compare peak execution windows against overlapping user-facing API latency spikes.",
            ],
            rationale=f"CPU climbed {peak_txt}{dur_txt} in `{comp}` (`{primary_loc}`), correlating directly with request slowdowns ({ev_summary}).",
            ev_slice=ev_cpu,
            impact=f"Pinpoints the exact function inside `{primary_loc}` saturating CPU cores.",
            priority="high",
            risk="low",
        ))
        recs.append(_make_rec(
            title=f"Audit recent releases overlapping CPU onset on {comp}",
            steps=[
                f"Diff recent commits touching `{primary_loc}` and shared pricing/worker utilities.",
                "Check for newly added retries, cron frequency changes, or missing batch size limits.",
                "Flag suspect PRs for peer review before altering worker concurrency.",
            ],
            rationale=f"Change-correlation agent flagged overlap with the `{comp}` CPU climb ({peak_txt}{dur_txt}).",
            ev_slice=ev_chg,
            impact="Connects the observed saturation directly to concrete commit/config history.",
            priority="high",
            risk="low",
        ))
        recs.append(_make_rec(
            title=f"Throttle batch size & isolate {comp} load in staging",
            steps=[
                f"Reproduce the `{comp}` batch workload in non-production staging.",
                "Test chunked/yielding execution or moving heavy work off the main request event loop.",
                "Benchmark API checkout latency before requesting human approval for rollout.",
            ],
            rationale=f"Reduces contention from `{primary_loc}` so background work stops starving live API traffic.",
            ev_slice=ev_health,
            impact="Brings CPU below 80% sustained threshold and restores smooth API response times.",
            priority="medium",
            risk="medium",
        ))
        return recs

    # 7. Memory growth / potential memory leak (exact %, duration, workload)
    if "memory" in full_l or "heap" in full_l or "oom" in full_l:
        ev_mem = _match_evidence(evidence_records, ("memory", "heap", "gc", "oom"))
        ev_chg = _match_evidence(evidence_records, ("change", "release", "commit", "cleanup", "stream"))
        peak_txt = metrics.get("peak", "elevated usage")
        dur_txt = f" over {metrics['duration']}" if "duration" in metrics else ""
        win_txt = f" during {metrics['window']}" if "window" in metrics else ""
        recs.append(_make_rec(
            title=f"Capture heap diff on {comp} ({peak_txt}{win_txt})",
            steps=[
                f"Take baseline and post-run read-only heap snapshots of `{comp}`{win_txt}.",
                f"Rank retained objects driving the climb to {peak_txt}{dur_txt} (buffers, PDF byte streams, closures, or caches).",
                "Verify whether memory drops back to baseline after garbage collection.",
            ],
            rationale=f"Memory climbed to {peak_txt}{dur_txt} in `{comp}`{win_txt} without returning to baseline ({ev_summary}).",
            ev_slice=ev_mem,
            impact=f"Isolates the exact retained object type causing growth inside `{comp}`.",
            priority="high",
            risk="low",
        ))
        recs.append(_make_rec(
            title=f"Refactor {comp} cleanup & streaming buffer handling",
            steps=[
                f"Audit file handles, temp buffers, and DB/HTTP streams inside `{comp}` for missing `finally` / context-manager cleanup.",
                "Stream large payloads in bounded chunks instead of accumulating full documents in RAM.",
                "Add TTL/max-size bounds on any in-memory caches and verify soak-test memory stays flat in staging.",
            ],
            rationale=f"Prevents repeated accumulation to {peak_txt} and eliminates OOM restart risk in `{comp}`.",
            ev_slice=ev_chg,
            impact="Stabilizes heap usage across prolonged workloads and removes restart exposure.",
            priority="medium",
            risk="medium",
        ))
        return recs

    # 8. API latency spike (exact ms, threshold, rollup window)
    if "latency" in full_l or "slow" in full_l or "ms" in full_l:
        ev_api = _match_evidence(evidence_records, ("api", "latency", "probe", "http", "endpoint", "rollup"))
        ev_log = _match_evidence(evidence_records, ("log", "db", "database", "timeout", "trace"))
        lat_txt = metrics.get("latency", "elevated latency")
        thr_txt = f" (above {metrics['threshold']})" if "threshold" in metrics else ""
        win_txt = f" during {metrics['window']}" if "window" in metrics else ""
        recs.append(_make_rec(
            title=f"Break down {lat_txt} delay on {comp}{win_txt}",
            steps=[
                f"Measure handler compute vs. database/upstream wait time on `{comp}`{win_txt}.",
                f"Compare slow requests exceeding {metrics.get('threshold', 'baseline')} against non-peak intervals.",
                "Check request queue depth and connection pool wait counts during the spike.",
            ],
            rationale=f"Observed latency reached {lat_txt}{thr_txt} on `{comp}`{win_txt} ({ev_summary}).",
            ev_slice=ev_api,
            impact=f"Separates slow code in `{comp}` from database or upstream blocking.",
            priority="high",
            risk="low",
        ))
        recs.append(_make_rec(
            title=f"Decouple heavy work from {comp} request path",
            steps=[
                f"If synchronous rollup/aggregation runs inline{win_txt}, offload it to an async background queue or pre-aggregated job.",
                "Add short-lived caching or batched writes for bursty ingestion payloads.",
                f"Load-test `{comp}` in staging to confirm p95 latency stays below {metrics.get('threshold', 'target SLA')}.",
            ],
            rationale=f"Directly targets the {lat_txt} spikes correlated with bursty processing on `{comp}`.",
            ev_slice=ev_log,
            impact="Smooths tail latency and keeps ingestion endpoints responsive during peak windows.",
            priority="medium",
            risk="medium",
        ))
        return recs

    # 9. Database slow query / connection pool issue
    if "database" in cat or "db" in full_l or "query" in full_l or "pool" in full_l:
        ev_db = _match_evidence(evidence_records, ("database", "db", "query", "pool", "connection", "timeout"))
        recs.append(_make_rec(
            title=f"Run read-only EXPLAIN plan on slow queries from {comp}",
            steps=[
                f"Identify top slow or lock-waiting queries originating from `{comp}`.",
                "Inspect execution plans for sequential scans, missing composite indexes, or N+1 loops.",
                "Test proposed index or query rewrite on a staging clone before production approval.",
            ],
            rationale=f"Database evidence points to wait/timeout contention inside `{comp}` ({ev_summary}).",
            ev_slice=ev_db,
            impact="Reduces query latency and relieves connection pool exhaustion.",
            priority="high",
            risk="low",
        ))
        recs.append(_make_rec(
            title=f"Audit DB connection pool timeouts and release paths in {comp}",
            steps=[
                "Confirm connections are closed/returned on exceptions and timeouts.",
                "Review pool max size, idle timeout, and statement timeout against active worker concurrency.",
            ],
            rationale=f"Addresses downstream timeout cascades observed around `{comp}`.",
            ev_slice=ev_db,
            impact="Prevents pool starvation during concurrent bursts.",
            priority="medium",
            risk="low",
        ))
        return recs

    # 10. Specific API error rate / HTTP 5xx / generic runtime fallback (still cites real component & evidence!)
    ev_log = _match_evidence(evidence_records, ("log", "error", "http", "exception", "5xx", "api"))
    ev_chg = _match_evidence(evidence_records, ("change", "config", "deploy", "env"))
    rate_txt = f" ({metrics['peak']})" if "peak" in metrics else ""
    return [
        _make_rec(
            title=f"Triage failing exceptions and HTTP errors in {comp}{rate_txt}",
            steps=[
                f"Filter structured logs for `{comp}` around the incident timestamp and group by exception class / HTTP status.",
                f"Inspect evidence snippet: `{ev_summary}`.",
                "Trace whether failures originate internally or from a downstream timeout.",
            ],
            rationale=f"Grounded in {len(ev_log)} matching runtime/log record(s) tied to `{hyp_title}` on `{comp}`.",
            ev_slice=ev_log,
            impact=f"Isolates the exact fault path failing inside `{comp}`.",
            priority="high",
            risk="low",
        ),
        _make_rec(
            title=f"Verify config & recent deploys affecting {comp}, then test patch in staging",
            steps=[
                f"Check recent deployments, feature flags, and environment variables consumed by `{comp}`.",
                f"Write a minimal regression test reproducing `{title}` in staging before human-approved rollout.",
            ],
            rationale=f"Cross-checks change history against the confirmed signal on `{comp}` ({ev_summary}).",
            ev_slice=ev_chg,
            impact="Rules out configuration drift and prevents repeat failures safely.",
            priority="medium",
            risk="medium",
        ),
    ]
