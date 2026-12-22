"""Application Profiler & Read-Only Static Code Flaw Scanner.

Detects real languages, frameworks, dependencies, API specs, database integrations,
and static security/quality findings strictly from verified repository files or uploaded ZIPs.
Never assumes a technology exists unless verified in manifests or source files.
"""

from pathlib import Path
import json
import re
import zipfile
from typing import Any


KNOWN_RISKY_PACKAGES = {
    "lodash": ("<4.17.21", "Prototype Pollution risk in older lodash versions (CVE-2021-23337)."),
    "axios": ("<1.6.0", "Potential SSRF / CSRF header exposure in older axios releases."),
    "express": ("<4.18.2", "Check for open redirect / qs parsing issues in older express versions."),
    "jsonwebtoken": ("<9.0.0", "Algorithm confusion & insecure defaults in jsonwebtoken <9.0."),
    "django": ("<4.2.0", "Older Django branch may miss security patches."),
    "flask": ("<2.3.0", "Review session cookie and security fixes in older Flask."),
    "requests": ("<2.31.0", "Proxy-Authorization header leak risk in requests <2.31.0."),
    "pyyaml": ("<6.0", "Unsafe YAML loading patterns require yaml.safe_load."),
    "log4j": ("<2.17.1", "Critical Log4Shell vulnerability risk in legacy Log4j."),
}

STATIC_CODE_RULES = [
    ("SEC-SECRET", "Security Weaknesses", "critical", re.compile(r"(?i)(api[_-]?key|secret[_-]?key|password|access[_-]?token)\s*[:=]\s*['\"][A-Za-z0-9_\-]{12,}['\"]"), "Possible hardcoded secret detected in source code.", "Move credentials into environment variables or a secret manager and rotate the key."),
    ("SEC-EVAL", "Security Weaknesses", "high", re.compile(r"\beval\s*\("), "Use of dynamic eval() detected.", "Replace eval() with safe parsing or explicit command mapping."),
    ("SEC-SQLI", "Security Weaknesses", "critical", re.compile(r"(?i)(SELECT|INSERT|UPDATE|DELETE).*(\+\s*[a-zA-Z_]|f['\"].*\{)"), "Potential SQL string concatenation / injection pattern.", "Use parameterized queries or ORM bound parameters."),
    ("BUG-EMPTY-EXCEPT", "Functional Bugs", "medium", re.compile(r"except\s*:\s*\n\s*pass"), "Broad empty except block swallows errors silently.", "Catch specific exceptions and log context."),
    ("SEC-SHELL", "Security Weaknesses", "high", re.compile(r"subprocess\.(Popen|run|call)\([^)]*shell\s*=\s*True"), "Subprocess invoked with shell=True.", "Pass command arguments as a list with shell=False."),
    ("PERF-CONSOLE", "Performance Issues", "low", re.compile(r"console\.log\("), "Debug console.log left in source file.", "Use structured logging with configurable log levels."),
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


def profile_from_files(file_paths: list[str], file_contents: dict[str, str], app_name: str = "") -> dict[str, Any]:
    """Builds a verified application profile from discovered paths and manifest texts."""
    names = {p.replace("\\", "/").split("/")[-1]: p for p in file_paths}
    lower_paths = [p.replace("\\", "/") for p in file_paths]

    languages: list[str] = []
    frameworks: list[str] = []
    frontend: list[str] = []
    backend: list[str] = []
    package_managers: list[str] = []
    databases: list[str] = []
    dependencies: list[dict[str, str]] = []
    api_specs: list[str] = []
    components: list[dict[str, str]] = []
    static_findings: list[dict[str, Any]] = []

    ext_counts: dict[str, int] = {}
    for p in lower_paths:
        if p.endswith((".ts", ".tsx")):
            ext_counts["TypeScript"] = ext_counts.get("TypeScript", 0) + 1
        elif p.endswith((".js", ".jsx")):
            ext_counts["JavaScript"] = ext_counts.get("JavaScript", 0) + 1
        elif p.endswith(".py"):
            ext_counts["Python"] = ext_counts.get("Python", 0) + 1
        elif p.endswith(".java"):
            ext_counts["Java"] = ext_counts.get("Java", 0) + 1
        elif p.endswith(".go"):
            ext_counts["Go"] = ext_counts.get("Go", 0) + 1
        elif p.endswith(".rs"):
            ext_counts["Rust"] = ext_counts.get("Rust", 0) + 1
        if "openapi" in p.lower() or "swagger" in p.lower():
            api_specs.append(p)

    for lang, _count in sorted(ext_counts.items(), key=lambda x: x[1], reverse=True):
        languages.append(lang)

    # Parse package.json
    for path, content in file_contents.items():
        fname = path.replace("\\", "/").split("/")[-1]
        if fname == "package.json":
            package_managers.append("npm")
            if any(p.endswith("pnpm-lock.yaml") for p in lower_paths):
                package_managers.append("pnpm")
            if any(p.endswith("yarn.lock") for p in lower_paths):
                package_managers.append("yarn")
            try:
                pkg = json.loads(content)
                all_deps = {}
                all_deps.update(pkg.get("dependencies") or {})
                all_deps.update(pkg.get("devDependencies") or {})
                for dep, ver in list(all_deps.items())[:80]:
                    dependencies.append({"name": dep, "version": str(ver), "ecosystem": "npm", "manifest": path})
                    dlow = dep.lower()
                    if dlow in ("react", "vue", "angular", "@angular/core", "svelte", "next"):
                        label = {"react": "React", "vue": "Vue.js", "next": "Next.js", "svelte": "Svelte"}.get(dlow, "Angular")
                        if label not in frontend:
                            frontend.append(label)
                        if label not in frameworks:
                            frameworks.append(label)
                    if dlow in ("express", "fastify", "nestjs", "@nestjs/core", "koa", "next"):
                        label = dlow.replace("@nestjs/core", "NestJS").title()
                        if label not in backend:
                            backend.append(label)
                        if label not in frameworks:
                            frameworks.append(label)
                    if dlow in ("pg", "postgres", "sequelize", "prisma", "@prisma/client", "typeorm"):
                        if "PostgreSQL" not in databases:
                            databases.append("PostgreSQL")
                    if dlow in ("mongoose", "mongodb"):
                        if "MongoDB" not in databases:
                            databases.append("MongoDB")
                    if dlow in ("mysql", "mysql2"):
                        if "MySQL" not in databases:
                            databases.append("MySQL")
                    if dlow in ("redis", "ioredis"):
                        if "Redis" not in databases:
                            databases.append("Redis")
                    if dlow in KNOWN_RISKY_PACKAGES:
                        lt_ver, desc = KNOWN_RISKY_PACKAGES[dlow]
                        if _is_version_below(str(ver), lt_ver):
                            static_findings.append({
                                "rule_id": f"DEP-{dlow.upper()}",
                                "category": "Dependency Vulnerabilities",
                                "severity": "high",
                                "file": path,
                                "line": 1,
                                "title": f"Potentially outdated dependency: {dep}@{ver}",
                                "description": desc,
                                "finding_type": "confirmed_tool_finding",
                                "snippet": f'"{dep}": "{ver}"',
                            })
            except Exception:
                pass

        elif fname == "requirements.txt":
            package_managers.append("pip")
            if "Python" not in languages:
                languages.append("Python")
            for idx, line in enumerate(content.splitlines(), start=1):
                clean = line.strip()
                if not clean or clean.startswith("#"):
                    continue
                m = re.match(r"^([A-Za-z0-9_.-]+)\s*([=<>!~]*\s*[\d.a-zA-Z*-]*)?", clean)
                if m:
                    dep, ver = m.group(1), (m.group(2) or "").strip() or "unpinned"
                    dependencies.append({"name": dep, "version": ver, "ecosystem": "pypi", "manifest": path})
                    dlow = dep.lower()
                    if dlow in ("fastapi", "flask", "django", "tornado"):
                        label = {"fastapi": "FastAPI", "flask": "Flask", "django": "Django", "tornado": "Tornado"}[dlow]
                        if label not in backend:
                            backend.append(label)
                        if label not in frameworks:
                            frameworks.append(label)
                    if dlow in ("psycopg", "psycopg2", "psycopg2-binary", "asyncpg"):
                        if "PostgreSQL" not in databases:
                            databases.append("PostgreSQL")
                    if dlow in ("pymongo", "motor"):
                        if "MongoDB" not in databases:
                            databases.append("MongoDB")
                    if dlow in ("redis",):
                        if "Redis" not in databases:
                            databases.append("Redis")
                    if dlow in KNOWN_RISKY_PACKAGES:
                        lt_ver, desc = KNOWN_RISKY_PACKAGES[dlow]
                        if _is_version_below(ver, lt_ver):
                            static_findings.append({
                                "rule_id": f"DEP-{dlow.upper()}",
                                "category": "Dependency Vulnerabilities",
                                "severity": "high",
                                "file": path,
                                "line": idx,
                                "title": f"Potentially outdated Python package: {dep} {ver}",
                                "description": desc,
                                "finding_type": "confirmed_tool_finding",
                                "snippet": clean,
                            })

        elif fname == "pom.xml":
            package_managers.append("Maven")
            if "Java" not in languages:
                languages.append("Java")
            if "spring-boot" in content.lower():
                backend.append("Spring Boot")
                frameworks.append("Spring Boot")
            if "log4j" in content.lower():
                static_findings.append({
                    "rule_id": "DEP-LOG4J",
                    "category": "Dependency Vulnerabilities",
                    "severity": "high",
                    "file": path,
                    "line": 1,
                    "title": "Log4j dependency detected in pom.xml",
                    "description": "Verify Log4j version is >= 2.17.1 to mitigate Log4Shell.",
                    "finding_type": "confirmed_tool_finding",
                    "snippet": "pom.xml references log4j",
                })

        elif fname == "build.gradle":
            package_managers.append("Gradle")
            if "Java" not in languages:
                languages.append("Java")

        elif fname == "Dockerfile":
            components.append({
                "name": "Container Runtime",
                "component_type": "infrastructure",
                "technology": "Docker",
                "file_path": path,
            })
            if re.search(r"FROM\s+\S+:latest", content, re.IGNORECASE):
                static_findings.append({
                    "rule_id": "CFG-DOCKER-LATEST",
                    "category": "Configuration Problems",
                    "severity": "medium",
                    "file": path,
                    "line": 1,
                    "title": "Dockerfile uses mutable ':latest' base image tag",
                    "description": "Pinning base images to an explicit version or digest improves reproducibility and security.",
                    "finding_type": "confirmed_tool_finding",
                    "snippet": "FROM ...:latest",
                })

    # Static source scan over provided text files (excluding lockfiles/huge files)
    for path, content in file_contents.items():
        if not path.endswith((".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".go")):
            continue
        if len(content) > 150_000:
            continue
        for rule_id, category, severity, pattern, title, hint in STATIC_CODE_RULES:
            for match in pattern.finditer(content):
                line_no = content.count("\n", 0, match.start()) + 1
                snippet = content.splitlines()[line_no - 1].strip()[:140] if line_no - 1 < len(content.splitlines()) else ""
                # Mask suspected secret literal inside evidence snippet
                if rule_id == "SEC-SECRET":
                    snippet = re.sub(r"(['\"])([^'\"]{6,})(['\"])", r"\1••••[REDACTED]••••\3", snippet)
                static_findings.append({
                    "rule_id": rule_id,
                    "category": category,
                    "severity": severity,
                    "file": path,
                    "line": line_no,
                    "title": f"{title} ({path.split('/')[-1]}:{line_no})",
                    "description": f"{title} Suggestion: {hint}",
                    "finding_type": "confirmed_tool_finding",
                    "snippet": snippet,
                })
                if len(static_findings) >= 25:
                    break
            if len(static_findings) >= 25:
                break

    # Build top-level structure preview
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

    return {
        "primary_language": languages[0] if languages else "Unknown",
        "languages": languages,
        "framework": ", ".join(sorted(set(frameworks))) if frameworks else "Unknown",
        "frontend_tech": ", ".join(sorted(set(frontend))) if frontend else "Not detected",
        "backend_tech": ", ".join(sorted(set(backend))) if backend else "Not detected",
        "package_manager": ", ".join(sorted(set(package_managers))) if package_managers else "Not detected",
        "database_integrations": sorted(set(databases)),
        "dependencies": dependencies[:120],
        "api_specs": api_specs[:20],
        "project_structure": top_structure,
        "components": components,
        "static_findings": static_findings,
        "files_indexed": len(lower_paths),
    }


def profile_uploaded_zip(zip_path: Path, app_name: str = "") -> dict[str, Any]:
    """Reads an uploaded ZIP safely without executing or writing extracted code."""
    file_paths: list[str] = []
    file_contents: dict[str, str] = {}
    code_and_manifest_exts = (".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".go", ".json", ".txt", ".xml", ".gradle", ".yml", ".yaml", ".toml")
    target_names = {"Dockerfile", "package.json", "requirements.txt", "pom.xml", "build.gradle", "pyproject.toml", "docker-compose.yml", "go.mod"}

    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist()[:500]:
            if info.is_dir():
                continue
            name = info.filename.replace("\\", "/")
            if "__MACOSX" in name or "node_modules/" in name or "/.git/" in name or "venv/" in name or "__pycache__/" in name:
                continue
            file_paths.append(name)
            base = name.split("/")[-1]
            should_read = (base in target_names or name.endswith(code_and_manifest_exts)) and info.file_size <= 200_000 and len(file_contents) < 60
            if should_read:
                try:
                    raw = zf.read(info.filename)
                    file_contents[name] = raw.decode("utf-8", errors="ignore")
                except Exception:
                    pass

    return profile_from_files(file_paths, file_contents, app_name=app_name)
