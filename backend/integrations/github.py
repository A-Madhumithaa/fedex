"""Read-only GitHub API adapter."""

import re
import httpx
from config import settings


def parse_github_repo(ref: str) -> tuple[str, str] | None:
    ref = (ref or "").strip().rstrip("/")
    if ref.endswith(".git"):
        ref = ref[:-4]
    m = re.search(r"github\.com[:/](?P<owner>[^/]+)/(?P<repo>[^/]+)", ref)
    if m:
        return m.group("owner"), m.group("repo")
    if re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", ref):
        owner, repo = ref.split("/", 1)
        return owner, repo
    return None


async def verify_github_repository(repo_ref: str, branch: str = "main", token: str | None = None) -> dict:
    parsed = parse_github_repo(repo_ref)
    if not parsed:
        return {
            "verified": False,
            "status": "invalid_input",
            "message": "Enter a valid GitHub URL (https://github.com/owner/repo) or owner/repo format.",
            "read_only": True,
        }
    owner, repo = parsed
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "NEXORA-AI-ReadOnly"}
    auth_token = token or settings.GITHUB_TOKEN
    if auth_token:
        headers["Authorization"] = f"Bearer {auth_token}"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(f"https://api.github.com/repos/{owner}/{repo}", headers=headers)
            if resp.status_code == 200:
                data = resp.json()
                perms = data.get("permissions") or {}
                return {
                    "verified": True,
                    "status": "connected",
                    "message": f"Read-only access verified for {owner}/{repo}.",
                    "owner": owner,
                    "repo": repo,
                    "default_branch": data.get("default_branch", branch),
                    "private": bool(data.get("private")),
                    "language": data.get("language") or "Unknown",
                    "description": data.get("description") or "",
                    "read_only": True,
                    "token_has_push": bool(perms.get("push")),
                    "warning": "Token has write permission; consider using a read-only token." if perms.get("push") else None,
                }
            if resp.status_code == 404:
                return {
                    "verified": False,
                    "status": "not_found",
                    "message": f"Repository {owner}/{repo} was not found or requires a read-only GitHub token.",
                    "read_only": True,
                }
            if resp.status_code in (401, 403):
                return {
                    "verified": False,
                    "status": "auth_failed",
                    "message": f"GitHub returned HTTP {resp.status_code}. Check token validity or API rate limit.",
                    "read_only": True,
                }
            return {
                "verified": False,
                "status": "error",
                "message": f"GitHub API returned unexpected HTTP {resp.status_code}.",
                "read_only": True,
            }
    except Exception as exc:
        return {
            "verified": False,
            "status": "unreachable",
            "message": f"Could not reach GitHub API from this environment ({exc.__class__.__name__}). You can upload a project ZIP instead.",
            "read_only": True,
        }


async def fetch_repo_manifest_tree(owner: str, repo: str, branch: str = "main", token: str | None = None) -> dict:
    """Fetches top-level tree and key manifest files (READ-ONLY GET)."""
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "NEXORA-AI-ReadOnly"}
    auth_token = token or settings.GITHUB_TOKEN
    if auth_token:
        headers["Authorization"] = f"Bearer {auth_token}"
    files: dict[str, str] = {}
    paths: list[str] = []
    manifest_names = {
        "package.json",
        "package-lock.json",
        "pnpm-lock.yaml",
        "yarn.lock",
        "requirements.txt",
        "pyproject.toml",
        "Pipfile",
        "pom.xml",
        "build.gradle",
        "build.gradle.kts",
        "Dockerfile",
        "docker-compose.yml",
        "docker-compose.yaml",
        "go.mod",
        "Cargo.toml",
        "composer.json",
        "Gemfile",
        "pubspec.yaml",
        "openapi.json",
        "openapi.yaml",
        "swagger.json",
        "swagger.yaml",
        ".env",
    }
    code_exts = (".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".kt", ".go", ".rs", ".php", ".rb", ".cs")
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            r = await client.get(f"https://api.github.com/repos/{owner}/{repo}/git/trees/{branch}?recursive=1", headers=headers)
            if r.status_code != 200:
                return {"paths": [], "files": {}, "error": f"GitHub tree HTTP {r.status_code}"}
            tree = r.json().get("tree", [])[:500]
            paths = [item["path"] for item in tree if item.get("path")]
            # First fetch manifests/configs, then up to 25 source files for read-only static flaw scanning
            manifest_items = []
            code_items = []
            for item in tree:
                p = item.get("path", "")
                if item.get("type") != "blob":
                    continue
                if any(skip in p for skip in ("node_modules/", "dist/", "build/", "__pycache__/", ".min.")):
                    continue
                name = p.split("/")[-1]
                if name in manifest_names or name.endswith(".csproj"):
                    manifest_items.append(p)
                elif p.lower().endswith(code_exts):
                    code_items.append(p)
            for p in manifest_items[:20] + code_items[:25]:
                raw = await client.get(f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{p}", headers=headers)
                if raw.status_code == 200 and len(raw.text) < 200_000:
                    files[p] = raw.text
    except Exception as exc:
        return {"paths": paths, "files": files, "error": str(exc)}
    return {"paths": paths, "files": files, "error": None}
