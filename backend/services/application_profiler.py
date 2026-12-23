"""Application Profiler & Read-Only Static Code Flaw Scanner.

Detects real languages, frameworks, package managers, dependencies, API specs,
database integrations, observability/monitoring libraries, and static findings
across all 10 incident categories strictly from verified repository files or
uploaded ZIP archives. Never fabricates technologies or runtime data.
"""

from pathlib import Path
import json
import re
import zipfile
from typing import Any


KNOWN_RISKY_PACKAGES = {
    # npm
    "lodash": ("<4.17.21", "Prototype Pollution risk in older lodash versions (CVE-2021-23337)."),
    "axios": ("<1.6.0", "Potential SSRF / CSRF header exposure in older axios releases."),
    "express": ("<4.18.2", "Check for open redirect / qs parsing issues in older express versions."),
    "jsonwebtoken": ("<9.0.0", "Algorithm confusion & insecure defaults in jsonwebtoken <9.0."),
    "minimist": ("<1.2.6", "Prototype pollution vulnerability in minimist <1.2.6 (CVE-2021-44906)."),
    "qs": ("<6.10.3", "Prototype pollution issue in qs <6.10.3 (CVE-2022-24999)."),
    "node-fetch": ("<2.6.7", "Exposure of sensitive headers on redirects in older node-fetch."),
    "semver": ("<7.5.2", "ReDoS vulnerability in older semver versions (CVE-2022-25883)."),
    "tar": ("<6.2.1", "Path traversal / denial-of-service risk in older tar releases."),
    "ws": ("<8.17.1", "DoS vulnerability via Sec-Websocket-Extensions header in older ws."),
    "follow-redirects": ("<1.15.4", "Sensitive header leak on cross-origin redirect in follow-redirects."),
    "moment": ("<2.29.4", "Path traversal / ReDoS risk in older moment.js (consider dayjs/date-fns)."),
    # pypi
    "django": ("<4.2.0", "Older Django branch may miss critical security patches."),
    "flask": ("<2.3.0", "Review session cookie and security fixes in older Flask."),
    "requests": ("<2.31.0", "Proxy-Authorization header leak risk in requests <2.31.0."),
    "pyyaml": ("<6.0", "Unsafe YAML loading patterns require yaml.safe_load."),
    "urllib3": ("<2.0.7", "Cookie/header leak on redirect in older urllib3 releases."),
    "cryptography": ("<42.0.0", "Older cryptography builds contain known TLS/cipher CVEs."),
    "pillow": ("<10.2.0", "Buffer overflow / arbitrary code execution risk in older Pillow."),
    "jinja2": ("<3.1.3", "XSS / template injection risk in older Jinja2."),
    "werkzeug": ("<3.0.1", "Denial-of-service risk in older Werkzeug multipart parsing."),
    "paramiko": ("<3.4.0", "Authentication / SSH handling fixes required in older Paramiko."),
    # maven
    "log4j": ("<2.17.1", "Critical Log4Shell vulnerability risk in legacy Log4j."),
    "jackson-databind": ("<2.15.0", "Deserialization vulnerability risk in older jackson-databind."),
    "spring-core": ("<5.3.20", "Spring4Shell / RCE risk in older Spring Core releases."),
}

CODE_EXTENSIONS = (
    ".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs",
    ".java", ".kt", ".go", ".rs", ".cs", ".php", ".rb", ".swift", ".dart", ".sql",
)

MANIFEST_EXTENSIONS = (
    ".json", ".txt", ".xml", ".gradle", ".kts", ".yml", ".yaml",
    ".toml", ".csproj", ".graphql", ".gql", ".proto", ".cfg", ".ini",
)

TARGET_MANIFEST_NAMES = {
    "Dockerfile", "docker-compose.yml", "docker-compose.yaml",
    "package.json", "package-lock.json", "pnpm-lock.yaml", "yarn.lock", "bun.lockb",
    "requirements.txt", "pyproject.toml", "Pipfile", "poetry.lock",
    "pom.xml", "build.gradle", "build.gradle.kts",
    "go.mod", "Cargo.toml", "composer.json", "Gemfile", "pubspec.yaml",
    ".env", ".env.local", ".env.production",
}

# (rule_id, category, severity, compiled_regex, title, hint, ext_filter_tuple_or_None)
STATIC_CODE_RULES: list[tuple[str, str, str, re.Pattern[str], str, str, tuple[str, ...] | None]] = [
    # --- Security Weaknesses ---
    (
        "SEC-SECRET", "Security Weaknesses", "critical",
        re.compile(r"(?i)(api[_-]?key|secret[_-]?key|password|access[_-]?token|auth[_-]?token|jwt[_-]?secret|client[_-]?secret)\s*[:=]\s*['\"][A-Za-z0-9_\-./+=]{12,}['\"]"),
        "Possible hardcoded secret detected in source code.",
        "Move credentials into environment variables or a secret manager and rotate the exposed key.",
        None,
    ),
    (
        "SEC-CLOUD-KEY", "Security Weaknesses", "critical",
        re.compile(r"(AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9\-_]{20,}|-----BEGIN (?:RSA |EC )?PRIVATE KEY-----)"),
        "Recognized cloud/API credential or private key literal found.",
        "Revoke and rotate this credential immediately and store secrets outside source control.",
        None,
    ),
    (
        "SEC-SQLI", "Security Weaknesses", "critical",
        re.compile(r"(?i)(SELECT|INSERT|UPDATE|DELETE)\b[^\n;]{0,120}(\+\s*[a-zA-Z_]|f['\"].*\{|\$\{[^}]+\})"),
        "Potential SQL string concatenation / injection pattern.",
        "Use parameterized queries or ORM bound parameters instead of interpolating user input.",
        None,
    ),
    (
        "SEC-EVAL", "Security Weaknesses", "high",
        re.compile(r"\b(eval\s*\(|new\s+Function\s*\()"),
        "Use of dynamic eval() or new Function() detected.",
        "Replace dynamic code execution with safe parsing or an explicit allow-listed mapping.",
        None,
    ),
    (
        "SEC-EXEC", "Security Weaknesses", "high",
        re.compile(r"\b(child_process\.exec\s*\(|os\.system\s*\(|exec\s*\()"),
        "Dynamic shell/code execution call detected.",
        "Prefer safe argument-list APIs (e.g. execFile / subprocess with shell=False).",
        (".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"),
    ),
    (
        "SEC-SHELL", "Security Weaknesses", "high",
        re.compile(r"subprocess\.(Popen|run|call)\([^)]*shell\s*=\s*True"),
        "Subprocess invoked with shell=True.",
        "Pass command arguments as a list with shell=False to prevent command injection.",
        (".py",),
    ),
    (
        "SEC-XSS", "Security Weaknesses", "high",
        re.compile(r"(dangerouslySetInnerHTML|\.innerHTML\s*=|document\.write\s*\()"),
        "Potential Cross-Site Scripting (XSS) HTML sink detected.",
        "Escape or sanitize untrusted HTML (e.g. DOMPurify) or use safe text rendering.",
        (".js", ".jsx", ".ts", ".tsx", ".php"),
    ),
    (
        "SEC-PICKLE", "Security Weaknesses", "high",
        re.compile(r"(pickle\.loads?\s*\(|yaml\.load\s*\((?![^)]*SafeLoader))"),
        "Unsafe deserialization pattern detected.",
        "Use JSON or yaml.safe_load() instead of pickle/unsafe yaml.load for untrusted data.",
        (".py",),
    ),
    (
        "SEC-WEAK-HASH", "Security Weaknesses", "medium",
        re.compile(r"(hashlib\.(md5|sha1)\s*\(|createHash\s*\(\s*['\"](md5|sha1)['\"])"),
        "Weak cryptographic hash algorithm (MD5/SHA-1) detected.",
        "Upgrade to SHA-256/SHA-512 for integrity checks or bcrypt/argon2 for passwords.",
        None,
    ),
    (
        "SEC-DEBUG-PROD", "Security Weaknesses", "medium",
        re.compile(r"(?i)\b(DEBUG\s*=\s*True|app\.run\([^)]*debug\s*=\s*True)"),
        "Debug mode enabled directly in source code.",
        "Disable debug mode in production and drive it from an environment variable.",
        (".py",),
    ),

    # --- Functional Bugs ---
    (
        "BUG-EMPTY-EXCEPT", "Functional Bugs", "medium",
        re.compile(r"except\s*(?:[A-Za-z0-9_., ()]*)?:\s*\n\s*pass\b"),
        "Empty except block swallows errors silently.",
        "Catch specific exceptions and log diagnostic context rather than ignoring failures.",
        (".py",),
    ),
    (
        "BUG-EMPTY-CATCH", "Functional Bugs", "medium",
        re.compile(r"catch\s*(?:\([^)]*\))?\s*\{\s*\}"),
        "Empty catch block suppresses runtime errors silently.",
        "Handle or log the caught error so failures remain observable.",
        (".js", ".jsx", ".ts", ".tsx", ".java", ".kt", ".cs", ".php"),
    ),
    (
        "BUG-MUTABLE-DEFAULT", "Functional Bugs", "medium",
        re.compile(r"def\s+[A-Za-z_][A-Za-z0-9_]*\([^)]*=\s*(\[\]|\{\})"),
        "Mutable default argument (list/dict) in Python function.",
        "Default to None and initialize a new list/dict inside the function body.",
        (".py",),
    ),
    (
        "BUG-DEBUGGER", "Functional Bugs", "low",
        re.compile(r"(\bdebugger\s*;|pdb\.set_trace\s*\()"),
        "Debugger breakpoint statement left in source code.",
        "Remove interactive breakpoint calls before shipping to staging or production.",
        None,
    ),

    # --- Performance Issues ---
    (
        "PERF-CONSOLE", "Performance Issues", "low",
        re.compile(r"\bconsole\.log\s*\("),
        "Debug console.log left in source file.",
        "Use a structured logger with configurable log levels instead of synchronous console.log.",
        (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"),
    ),
    (
        "PERF-SYNC-FS", "Performance Issues", "medium",
        re.compile(r"\b(readFileSync|writeFileSync|appendFileSync)\s*\("),
        "Synchronous filesystem call may block the Node.js event loop.",
        "Use async fs.promises APIs inside request handlers to keep latency low.",
        (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"),
    ),
    (
        "PERF-SLEEP-ASYNC", "Performance Issues", "high",
        re.compile(r"async\s+def\s+[^\n]+:\s*(?:\n[ \t]+[^\n]+){0,6}\n[ \t]+time\.sleep\s*\("),
        "Blocking time.sleep() inside async Python function.",
        "Replace time.sleep() with await asyncio.sleep() so the event loop stays responsive.",
        (".py",),
    ),

    # --- API Failures ---
    (
        "API-NO-TIMEOUT", "API Failures", "medium",
        re.compile(r"\brequests\.(get|post|put|patch|delete)\s*\((?![^)]*timeout=)[^)\n]+\)"),
        "Outbound HTTP request without an explicit timeout.",
        "Always pass timeout=(connect, read) so hung upstream APIs cannot exhaust workers.",
        (".py",),
    ),
    (
        "API-WILDCARD-CORS", "API Failures", "medium",
        re.compile(r"(allow_origins\s*=\s*\[\s*['\"]\*['\"]\s*\]|Access-Control-Allow-Origin['\"]?\s*[:=,]\s*['\"]\*['\"]|origin\s*:\s*['\"]\*['\"])"),
        "Overly permissive wildcard CORS policy ('*') configured.",
        "Restrict allowed origins to explicit trusted frontend domains in production.",
        None,
    ),

    # --- Database Problems ---
    (
        "DB-HARDCODED-URI", "Database Problems", "critical",
        re.compile(r"(?i)(postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|mssql)://[^:\s'\"]+:[^@\s'\"]+@[^\s'\"]+"),
        "Hardcoded database connection URI with embedded credentials.",
        "Move the database URL to environment variables and rotate the embedded password.",
        None,
    ),
    (
        "DB-SELECT-STAR", "Database Problems", "low",
        re.compile(r"(?i)\bSELECT\s+\*\s+FROM\s+[A-Za-z_][A-Za-z0-9_.]*(?![^\n;]*\bLIMIT\b)"),
        "Unbounded SELECT * query without explicit column list or LIMIT.",
        "Select only needed columns and add pagination/LIMIT to reduce memory and query latency.",
        None,
    ),
    (
        "DB-RAW-CONNECT", "Database Problems", "medium",
        re.compile(r"(?<!with\s)\b(sqlite3|psycopg2)\.connect\s*\("),
        "Direct database connection opened without visible context manager/pool.",
        "Use a managed connection pool or 'with' block to avoid leaked connections.",
        (".py",),
    ),

    # --- Runtime Exceptions ---
    (
        "RT-GENERIC-RAISE", "Runtime Exceptions", "low",
        re.compile(r"\braise\s+Exception\s*\("),
        "Generic bare Exception raised instead of a specific error type.",
        "Raise typed domain exceptions so callers can handle errors accurately.",
        (".py",),
    ),
    (
        "RT-THROW-STRING", "Runtime Exceptions", "low",
        re.compile(r"\bthrow\s+['\"][^'\"]+['\"]"),
        "String literal thrown instead of an Error object.",
        "Throw new Error(...) to preserve stack traces for incident diagnostics.",
        (".js", ".jsx", ".ts", ".tsx"),
    ),
    (
        "RT-UNCHECKED-JSON", "Runtime Exceptions", "medium",
        re.compile(r"JSON\.parse\s*\(\s*req\."),
        "Unvalidated JSON.parse() directly on request payload.",
        "Wrap JSON parsing in try/catch and validate input schema before use.",
        (".js", ".jsx", ".ts", ".tsx"),
    ),
    (
        "RT-PROCESS-EXIT", "Runtime Exceptions", "medium",
        re.compile(r"\bprocess\.exit\s*\("),
        "Hard process.exit() call can terminate the entire service abruptly.",
        "Return an HTTP error or throw a handled exception instead of killing the worker process.",
        (".js", ".jsx", ".ts", ".tsx"),
    ),

    # --- Network Issues ---
    (
        "NET-TLS-DISABLED", "Network Issues", "high",
        re.compile(r"(verify\s*=\s*False|rejectUnauthorized\s*:\s*false|NODE_TLS_REJECT_UNAUTHORIZED\s*=\s*['\"]?0)"),
        "TLS certificate verification disabled for outbound network calls.",
        "Re-enable certificate verification and configure proper CA bundles instead.",
        None,
    ),
    (
        "NET-HTTP-INSECURE", "Network Issues", "medium",
        re.compile(r"['\"]http://(?!localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1\]|example\.com)[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
        "Plaintext external HTTP endpoint hardcoded instead of HTTPS.",
        "Switch external API URLs to HTTPS to protect traffic in transit.",
        None,
    ),
]


def _extract_version_digits(spec: str) -> tuple[int, ...] | None:
    m = re.search(r"(\d+)(?:\.(\d+))?(?:\.(\d+))?", spec or "")
    if not m:
        return None
    return tuple(int(g) for g in m.groups() if g is not None)


def _is_version_below(current: str, target_lt: str) -> bool:
    cur = _extract_version_digits(current)
    tgt = _extract_version_digits(target_lt)
    if not cur or not tgt:
        return False
    cur_p = cur + (0,) * (3 - len(cur))
    tgt_p = tgt + (0,) * (3 - len(tgt))
    return cur_p[:3] < tgt_p[:3]


def _add_unique(items: list[str], value: str) -> None:
    if value and value not in items:
        items.append(value)


def _detect_tech_from_dep(dep_name: str, frontend: list[str], backend: list[str], frameworks: list[str], databases: list[str], monitoring: list[str]) -> None:
    d = dep_name.lower()
    # Frontend
    fe_map = {
        "react": "React", "next": "Next.js", "vue": "Vue.js", "nuxt": "Nuxt.js",
        "angular": "Angular", "@angular/core": "Angular", "svelte": "Svelte",
        "@remix-run/react": "Remix", "tailwindcss": "Tailwind CSS", "vite": "Vite",
        "react-native": "React Native", "electron": "Electron", "flutter": "Flutter",
    }
    if d in fe_map:
        _add_unique(frontend, fe_map[d])
        _add_unique(frameworks, fe_map[d])

    # Backend
    be_map = {
        "express": "Express", "fastify": "Fastify", "nestjs": "NestJS", "@nestjs/core": "NestJS",
        "koa": "Koa", "next": "Next.js", "fastapi": "FastAPI", "flask": "Flask",
        "django": "Django", "starlette": "Starlette", "tornado": "Tornado",
        "spring-boot": "Spring Boot", "quarkus": "Quarkus", "micronaut": "Micronaut",
        "gin-gonic/gin": "Gin", "gofiber/fiber": "Fiber", "labstack/echo": "Echo",
        "actix-web": "Actix Web", "axum": "Axum", "rocket": "Rocket",
        "laravel/framework": "Laravel", "symfony/framework-bundle": "Symfony",
        "rails": "Ruby on Rails", "sinatra": "Sinatra",
    }
    if d in be_map:
        _add_unique(backend, be_map[d])
        _add_unique(frameworks, be_map[d])

    # Databases
    if any(k in d for k in ("pg", "postgres", "psycopg", "asyncpg", "sequelize", "prisma", "typeorm", "drizzle")):
        _add_unique(databases, "PostgreSQL")
    if any(k in d for k in ("mysql", "pymysql", "mariadb")):
        _add_unique(databases, "MySQL")
    if any(k in d for k in ("mongo", "mongoose", "pymongo", "motor")):
        _add_unique(databases, "MongoDB")
    if d in ("redis", "ioredis") or "redis" in d:
        _add_unique(databases, "Redis")
    if any(k in d for k in ("sqlite", "better-sqlite3", "aiosqlite")):
        _add_unique(databases, "SQLite")
    if "elasticsearch" in d or "opensearch" in d:
        _add_unique(databases, "Elasticsearch")
    if "dynamodb" in d or "boto3" in d and "dynamo" in d:
        _add_unique(databases, "DynamoDB")
    if "firebase" in d or "firestore" in d:
        _add_unique(databases, "Firebase")
    if "supabase" in d:
        _add_unique(databases, "Supabase")
    if "neo4j" in d:
        _add_unique(databases, "Neo4j")
    if "cassandra" in d:
        _add_unique(databases, "Cassandra")
    if "clickhouse" in d:
        _add_unique(databases, "ClickHouse")
    if "sqlalchemy" in d:
        _add_unique(databases, "SQL (SQLAlchemy)")

    # Monitoring & observability libraries
    mon_map = {
        "prom-client": "Prometheus", "prometheus-client": "Prometheus", "prometheus_client": "Prometheus",
        "opentelemetry": "OpenTelemetry", "@opentelemetry/api": "OpenTelemetry",
        "sentry": "Sentry", "@sentry/node": "Sentry", "@sentry/react": "Sentry", "sentry-sdk": "Sentry",
        "dd-trace": "Datadog", "ddtrace": "Datadog", "winston": "Winston Logging",
        "pino": "Pino Logging", "loguru": "Loguru Logging", "structlog": "Structlog",
        "elasticsearch": "Elasticsearch", "@elastic/elasticsearch": "Elasticsearch",
    }
    for key, label in mon_map.items():
        if d == key or (key == "opentelemetry" and key in d):
            _add_unique(monitoring, label)


def _is_comment_line(line: str, ext: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return True
    if ext in (".py", ".rb", ".yaml", ".yml", ".toml", ".sh"):
        return stripped.startswith("#")
    return stripped.startswith("//") or stripped.startswith("/*") or stripped.startswith("*")


def _redact_snippet(rule_id: str, snippet: str) -> str:
    if rule_id in ("SEC-SECRET", "SEC-CLOUD-KEY"):
        return re.sub(r"(['\"])([^'\"]{6,})(['\"])", r"\1••••[REDACTED]••••\3", snippet)
    if rule_id == "DB-HARDCODED-URI":
        return re.sub(r"(://[^:\s'\"]+:)([^@\s'\"]+)(@)", r"\1••••[REDACTED]••••\3", snippet)
    return snippet


def profile_from_files(file_paths: list[str], file_contents: dict[str, str], app_name: str = "") -> dict[str, Any]:
    """Builds a verified application profile and detects flaws across all 10 categories."""
    lower_paths = [p.replace("\\", "/") for p in file_paths]
    names = {p.split("/")[-1]: p for p in lower_paths}

    languages: list[str] = []
    frameworks: list[str] = []
    frontend: list[str] = []
    backend: list[str] = []
    package_managers: list[str] = []
    databases: list[str] = []
    monitoring: list[str] = []
    dependencies: list[dict[str, str]] = []
    api_specs: list[str] = []
    components: list[dict[str, str]] = []
    static_findings: list[dict[str, Any]] = []

    ext_lang_map = {
        (".ts", ".tsx"): "TypeScript",
        (".js", ".jsx", ".mjs", ".cjs"): "JavaScript",
        (".py",): "Python",
        (".java",): "Java",
        (".kt",): "Kotlin",
        (".go",): "Go",
        (".rs",): "Rust",
        (".cs",): "C#",
        (".php",): "PHP",
        (".rb",): "Ruby",
        (".swift",): "Swift",
        (".dart",): "Dart",
        (".sql",): "SQL",
    }

    ext_counts: dict[str, int] = {}
    for p in lower_paths:
        pl = p.lower()
        for exts, lang in ext_lang_map.items():
            if pl.endswith(exts):
                ext_counts[lang] = ext_counts.get(lang, 0) + 1
                break
        if any(k in pl for k in ("openapi", "swagger", "postman_collection")) or pl.endswith((".graphql", ".gql", ".proto")):
            _add_unique(api_specs, p)
        if any(k in pl for k in ("/routes/", "/controllers/", "/api/", "/endpoints/")) and pl.endswith(CODE_EXTENSIONS):
            if len(components) < 12 and not any(c["file_path"] == p for c in components):
                components.append({
                    "name": p.split("/")[-1],
                    "component_type": "api_route",
                    "technology": "Detected API Module",
                    "file_path": p,
                })

    for lang, _count in sorted(ext_counts.items(), key=lambda x: x[1], reverse=True):
        _add_unique(languages, lang)

    # Parse manifests & configuration files
    for path, content in file_contents.items():
        norm_path = path.replace("\\", "/")
        fname = norm_path.split("/")[-1]
        flow = fname.lower()

        if fname == "package.json":
            _add_unique(package_managers, "npm")
            has_lock = any(p.endswith(("package-lock.json", "pnpm-lock.yaml", "yarn.lock", "bun.lockb")) for p in lower_paths)
            if any(p.endswith("pnpm-lock.yaml") for p in lower_paths):
                _add_unique(package_managers, "pnpm")
            if any(p.endswith("yarn.lock") for p in lower_paths):
                _add_unique(package_managers, "yarn")
            if any(p.endswith("bun.lockb") for p in lower_paths):
                _add_unique(package_managers, "bun")
            if not has_lock:
                static_findings.append({
                    "rule_id": "DEP-NO-LOCKFILE",
                    "category": "Dependency Vulnerabilities",
                    "severity": "low",
                    "file": norm_path,
                    "line": 1,
                    "title": f"No lockfile found for {fname}",
                    "description": "Missing package-lock.json / yarn.lock / pnpm-lock.yaml can cause inconsistent or unverified transitive dependency versions.",
                    "finding_type": "confirmed_tool_finding",
                    "snippet": "Lockfile not present in archive/repo",
                })
            try:
                pkg = json.loads(content)
                all_deps = {}
                all_deps.update(pkg.get("dependencies") or {})
                all_deps.update(pkg.get("devDependencies") or {})
                for dep, ver in list(all_deps.items())[:100]:
                    ver_s = str(ver)
                    dependencies.append({"name": dep, "version": ver_s, "ecosystem": "npm", "manifest": norm_path})
                    _detect_tech_from_dep(dep, frontend, backend, frameworks, databases, monitoring)
                    dlow = dep.lower()
                    if ver_s.strip() in ("*", "latest"):
                        static_findings.append({
                            "rule_id": "DEP-UNPINNED",
                            "category": "Dependency Vulnerabilities",
                            "severity": "medium",
                            "file": norm_path,
                            "line": 1,
                            "title": f"Unpinned dependency version: {dep}@{ver_s}",
                            "description": "Using '*' or 'latest' risks pulling breaking or compromised releases automatically.",
                            "finding_type": "confirmed_tool_finding",
                            "snippet": f'"{dep}": "{ver_s}"',
                        })
                    elif dlow in KNOWN_RISKY_PACKAGES:
                        lt_ver, desc = KNOWN_RISKY_PACKAGES[dlow]
                        if _is_version_below(ver_s, lt_ver):
                            static_findings.append({
                                "rule_id": f"DEP-{dlow.upper()}",
                                "category": "Dependency Vulnerabilities",
                                "severity": "high",
                                "file": norm_path,
                                "line": 1,
                                "title": f"Potentially outdated dependency: {dep}@{ver_s}",
                                "description": desc,
                                "finding_type": "confirmed_tool_finding",
                                "snippet": f'"{dep}": "{ver_s}"',
                            })
            except Exception:
                pass

        elif fname == "requirements.txt":
            _add_unique(package_managers, "pip")
            _add_unique(languages, "Python")
            for idx, line in enumerate(content.splitlines(), start=1):
                clean = line.strip()
                if not clean or clean.startswith("#"):
                    continue
                m = re.match(r"^([A-Za-z0-9_.-]+)\s*([=<>!~]*\s*[\d.a-zA-Z*-]*)?", clean)
                if m:
                    dep, ver = m.group(1), (m.group(2) or "").strip() or "unpinned"
                    dependencies.append({"name": dep, "version": ver, "ecosystem": "pypi", "manifest": norm_path})
                    _detect_tech_from_dep(dep, frontend, backend, frameworks, databases, monitoring)
                    dlow = dep.lower()
                    if dlow in KNOWN_RISKY_PACKAGES:
                        lt_ver, desc = KNOWN_RISKY_PACKAGES[dlow]
                        if _is_version_below(ver, lt_ver):
                            static_findings.append({
                                "rule_id": f"DEP-{dlow.upper()}",
                                "category": "Dependency Vulnerabilities",
                                "severity": "high",
                                "file": norm_path,
                                "line": idx,
                                "title": f"Potentially outdated Python package: {dep} {ver}",
                                "description": desc,
                                "finding_type": "confirmed_tool_finding",
                                "snippet": clean,
                            })

        elif fname == "pyproject.toml":
            _add_unique(languages, "Python")
            _add_unique(package_managers, "poetry" if "[tool.poetry" in content else ("uv" if "[tool.uv" in content else "pip"))
            for dep in re.findall(r"['\"]([A-Za-z0-9_.-]+)(?:[=<>!~]+[\d.]+)?['\"]", content)[:60]:
                if dep.lower() in ("fastapi", "flask", "django", "sqlalchemy", "psycopg2", "redis", "pymongo", "sentry-sdk", "prometheus-client", "opentelemetry-api", "requests"):
                    _detect_tech_from_dep(dep, frontend, backend, frameworks, databases, monitoring)

        elif fname == "go.mod":
            _add_unique(package_managers, "Go Modules")
            _add_unique(languages, "Go")
            for m in re.finditer(r"^\s*([A-Za-z0-9_./-]+)\s+(v[\d.]+)", content, re.MULTILINE):
                dep, ver = m.group(1), m.group(2)
                dependencies.append({"name": dep, "version": ver, "ecosystem": "go", "manifest": norm_path})
                _detect_tech_from_dep(dep, frontend, backend, frameworks, databases, monitoring)

        elif fname == "Cargo.toml":
            _add_unique(package_managers, "Cargo")
            _add_unique(languages, "Rust")
            for m in re.finditer(r"^([A-Za-z0-9_-]+)\s*=\s*['\"]([\d.]+)['\"]", content, re.MULTILINE):
                dep, ver = m.group(1), m.group(2)
                dependencies.append({"name": dep, "version": ver, "ecosystem": "cargo", "manifest": norm_path})
                _detect_tech_from_dep(dep, frontend, backend, frameworks, databases, monitoring)

        elif fname == "composer.json":
            _add_unique(package_managers, "Composer")
            _add_unique(languages, "PHP")
            try:
                comp = json.loads(content)
                for dep, ver in list((comp.get("require") or {}).items())[:60]:
                    dependencies.append({"name": dep, "version": str(ver), "ecosystem": "composer", "manifest": norm_path})
                    _detect_tech_from_dep(dep, frontend, backend, frameworks, databases, monitoring)
            except Exception:
                pass

        elif fname == "Gemfile":
            _add_unique(package_managers, "Bundler")
            _add_unique(languages, "Ruby")
            for dep in re.findall(r"gem\s+['\"]([^'\"]+)['\"]", content)[:50]:
                dependencies.append({"name": dep, "version": "specified", "ecosystem": "rubygems", "manifest": norm_path})
                _detect_tech_from_dep(dep, frontend, backend, frameworks, databases, monitoring)

        elif fname.endswith(".csproj"):
            _add_unique(package_managers, "NuGet")
            _add_unique(languages, "C#")
            if "Microsoft.AspNetCore" in content or "Sdk.Web" in content:
                _add_unique(backend, "ASP.NET Core")
                _add_unique(frameworks, "ASP.NET Core")
            for dep, ver in re.findall(r'Include="([^"]+)"\s+Version="([^"]+)"', content)[:50]:
                dependencies.append({"name": dep, "version": ver, "ecosystem": "nuget", "manifest": norm_path})

        elif fname == "pom.xml":
            _add_unique(package_managers, "Maven")
            _add_unique(languages, "Java")
            clow = content.lower()
            if "spring-boot" in clow:
                _add_unique(backend, "Spring Boot")
                _add_unique(frameworks, "Spring Boot")
            if "quarkus" in clow:
                _add_unique(backend, "Quarkus")
                _add_unique(frameworks, "Quarkus")
            for pkg_key in ("log4j", "jackson-databind", "spring-core"):
                if pkg_key in clow:
                    _, desc = KNOWN_RISKY_PACKAGES[pkg_key]
                    static_findings.append({
                        "rule_id": f"DEP-{pkg_key.upper().replace('-', '_')}",
                        "category": "Dependency Vulnerabilities",
                        "severity": "high",
                        "file": norm_path,
                        "line": 1,
                        "title": f"{pkg_key} dependency detected in pom.xml",
                        "description": desc,
                        "finding_type": "confirmed_tool_finding",
                        "snippet": f"pom.xml references {pkg_key}",
                    })

        elif fname in ("build.gradle", "build.gradle.kts"):
            _add_unique(package_managers, "Gradle")
            _add_unique(languages, "Java")

        elif fname == "pubspec.yaml":
            _add_unique(package_managers, "Pub")
            _add_unique(languages, "Dart")
            if "flutter:" in content:
                _add_unique(frontend, "Flutter")
                _add_unique(frameworks, "Flutter")

        elif fname == "Dockerfile":
            components.append({
                "name": "Container Runtime",
                "component_type": "infrastructure",
                "technology": "Docker",
                "file_path": norm_path,
            })
            if re.search(r"FROM\s+\S+:latest", content, re.IGNORECASE):
                static_findings.append({
                    "rule_id": "CFG-DOCKER-LATEST",
                    "category": "Configuration Problems",
                    "severity": "medium",
                    "file": norm_path,
                    "line": 1,
                    "title": "Dockerfile uses mutable ':latest' base image tag",
                    "description": "Pinning base images to an explicit version or digest improves reproducibility and security.",
                    "finding_type": "confirmed_tool_finding",
                    "snippet": "FROM ...:latest",
                })
            if not re.search(r"^\s*USER\s+(?!root\b)\S+", content, re.IGNORECASE | re.MULTILINE):
                static_findings.append({
                    "rule_id": "CFG-DOCKER-ROOT",
                    "category": "Configuration Problems",
                    "severity": "medium",
                    "file": norm_path,
                    "line": 1,
                    "title": "Dockerfile does not specify a non-root USER",
                    "description": "Running container processes as root increases blast radius if the service is compromised.",
                    "finding_type": "confirmed_tool_finding",
                    "snippet": "Missing non-root USER directive",
                })
            if not re.search(r"^\s*HEALTHCHECK\s+", content, re.IGNORECASE | re.MULTILINE):
                static_findings.append({
                    "rule_id": "SVC-NO-HEALTHCHECK",
                    "category": "Service Failures",
                    "severity": "low",
                    "file": norm_path,
                    "line": 1,
                    "title": "Dockerfile missing HEALTHCHECK probe",
                    "description": "Without a container HEALTHCHECK, orchestrators may route traffic to a hung or unhealthy service.",
                    "finding_type": "confirmed_tool_finding",
                    "snippet": "No HEALTHCHECK directive found",
                })

        elif flow in ("docker-compose.yml", "docker-compose.yaml"):
            if "prometheus" in content.lower():
                _add_unique(monitoring, "Prometheus")
            if "elasticsearch" in content.lower():
                _add_unique(monitoring, "Elasticsearch")
            if "grafana" in content.lower():
                _add_unique(monitoring, "Grafana")
            if "postgres" in content.lower():
                _add_unique(databases, "PostgreSQL")
            if "redis" in content.lower():
                _add_unique(databases, "Redis")
            if "mongo" in content.lower():
                _add_unique(databases, "MongoDB")
            if "services:" in content and "restart:" not in content:
                static_findings.append({
                    "rule_id": "SVC-NO-RESTART",
                    "category": "Service Failures",
                    "severity": "low",
                    "file": norm_path,
                    "line": 1,
                    "title": "docker-compose service missing restart policy",
                    "description": "Services without restart: unless-stopped/always stay down after unexpected crashes.",
                    "finding_type": "confirmed_tool_finding",
                    "snippet": "No 'restart:' directive in compose file",
                })

        elif fname in (".env", ".env.local", ".env.production"):
            env_keys = re.findall(r"^\s*([A-Z][A-Z0-9_]{2,})\s*=\s*\S+", content, re.MULTILINE)
            if env_keys:
                static_findings.append({
                    "rule_id": "CFG-ENV-COMMITTED",
                    "category": "Configuration Problems",
                    "severity": "critical",
                    "file": norm_path,
                    "line": 1,
                    "title": f"Environment file '{fname}' bundled with {len(env_keys)} configured variable(s)",
                    "description": "Committing or uploading real .env files risks exposing credentials. Use .env.example with placeholder values only.",
                    "finding_type": "confirmed_tool_finding",
                    "snippet": f"Variables: {', '.join(env_keys[:5])} (values redacted)",
                })

    # Static source scan over code files across all 10 categories
    seen_rule_file: set[tuple[str, str]] = set()
    for path, content in file_contents.items():
        norm_path = path.replace("\\", "/")
        ext = "." + norm_path.rsplit(".", 1)[-1].lower() if "." in norm_path else ""
        if ext not in CODE_EXTENSIONS:
            continue
        if len(content) > 200_000:
            continue
        lines = content.splitlines()
        for rule_id, category, severity, pattern, title, hint, ext_filter in STATIC_CODE_RULES:
            if ext_filter and ext not in ext_filter:
                continue
            for match in pattern.finditer(content):
                line_no = content.count("\n", 0, match.start()) + 1
                raw_line = lines[line_no - 1] if 0 <= line_no - 1 < len(lines) else ""
                # Skip single-line comment false positives
                if _is_comment_line(raw_line, ext):
                    continue
                # Avoid spamming identical rule matches dozens of times in the same file
                dedup_key = (rule_id, norm_path)
                if dedup_key in seen_rule_file:
                    continue
                seen_rule_file.add(dedup_key)
                snippet = _redact_snippet(rule_id, raw_line.strip()[:140])
                static_findings.append({
                    "rule_id": rule_id,
                    "category": category,
                    "severity": severity,
                    "file": norm_path,
                    "line": line_no,
                    "title": f"{title} ({norm_path.split('/')[-1]}:{line_no})",
                    "description": f"{title} Suggestion: {hint}",
                    "finding_type": "confirmed_tool_finding",
                    "snippet": snippet,
                })
                if len(static_findings) >= 60:
                    break
            if len(static_findings) >= 60:
                break
        if len(static_findings) >= 60:
            break

    top_structure = sorted({p.split("/")[0] for p in lower_paths if p and not p.startswith("__MACOSX")})[:30]

    # Build verified components list
    if frontend:
        components.append({"name": "Frontend UI", "component_type": "frontend", "technology": ", ".join(sorted(set(frontend))), "file_path": ""})
    if backend:
        components.append({"name": "Backend API Service", "component_type": "backend", "technology": ", ".join(sorted(set(backend))), "file_path": ""})
    for db in sorted(set(databases)):
        components.append({"name": f"{db} Database Integration", "component_type": "database", "technology": db, "file_path": ""})
    if not components and (names or lower_paths):
        components.append({"name": app_name or "Application Core", "component_type": "service", "technology": languages[0] if languages else "Unknown", "file_path": ""})

    detected_categories = sorted({f["category"] for f in static_findings})

    return {
        "primary_language": languages[0] if languages else "Unknown",
        "languages": languages,
        "framework": ", ".join(sorted(set(frameworks))) if frameworks else "Unknown",
        "frontend_tech": ", ".join(sorted(set(frontend))) if frontend else "Not detected",
        "backend_tech": ", ".join(sorted(set(backend))) if backend else "Not detected",
        "package_manager": ", ".join(sorted(set(package_managers))) if package_managers else "Not detected",
        "database_integrations": sorted(set(databases)),
        "monitoring_integrations": sorted(set(monitoring)),
        "dependencies": dependencies[:150],
        "api_specs": api_specs[:30],
        "project_structure": top_structure,
        "components": components,
        "static_findings": static_findings,
        "detected_categories": detected_categories,
        "files_indexed": len(lower_paths),
    }


def profile_uploaded_zip(zip_path: Path, app_name: str = "") -> dict[str, Any]:
    """Reads an uploaded ZIP safely without executing or writing extracted code."""
    file_paths: list[str] = []
    file_contents: dict[str, str] = {}
    all_exts = CODE_EXTENSIONS + MANIFEST_EXTENSIONS

    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist()[:1000]:
            if info.is_dir():
                continue
            name = info.filename.replace("\\", "/")
            if any(skip in name for skip in ("__MACOSX", "node_modules/", "/.git/", "venv/", ".venv/", "__pycache__/", "dist/", "build/")):
                continue
            file_paths.append(name)
            base = name.split("/")[-1]
            should_read = (
                (base in TARGET_MANIFEST_NAMES or base.endswith(".csproj") or name.lower().endswith(all_exts))
                and info.file_size <= 250_000
                and len(file_contents) < 150
            )
            if should_read:
                try:
                    raw = zf.read(info.filename)
                    file_contents[name] = raw.decode("utf-8", errors="ignore")
                except Exception:
                    pass

    return profile_from_files(file_paths, file_contents, app_name=app_name)
