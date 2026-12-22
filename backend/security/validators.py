"""Security validators for URL probes (SSRF protection) and ZIP uploads.

Prevents:
- Non-HTTP(S) schemes (file://, ftp://, gopher://, etc.)
- Cloud metadata SSRF targets (169.254.169.254, metadata.google.internal, link-local)
- ZIP path traversal (Zip Slip: '../', absolute paths, drive letters)
- ZIP bombs / excessive archive size or entry count
"""

import ipaddress
import os
import socket
import zipfile
from pathlib import Path
from urllib.parse import urlparse

MAX_ZIP_UPLOAD_BYTES = 25 * 1024 * 1024          # 25 MB compressed upload limit
MAX_ZIP_UNCOMPRESSED_BYTES = 80 * 1024 * 1024    # 80 MB total uncompressed limit
MAX_ZIP_ENTRIES = 1000
MAX_ZIP_COMPRESSION_RATIO = 100.0

BLOCKED_METADATA_HOSTS = {
    "169.254.169.254",
    "metadata.google.internal",
    "metadata.goog",
    "100.100.100.200",
}

ALLOW_PRIVATE_PROBES = os.getenv("ALLOW_PRIVATE_PROBES", "true").lower() == "true"


def validate_probe_url(url: str, allow_private: bool | None = None) -> tuple[bool, str]:
    """Validates an authorized HTTP(S) target URL against SSRF risks."""
    target = (url or "").strip()
    if not target:
        return False, "URL cannot be empty."
    parsed = urlparse(target)
    if parsed.scheme not in ("http", "https"):
        return False, "Only http:// and https:// URLs are permitted."
    host = (parsed.hostname or "").strip().lower()
    if not host:
        return False, "URL is missing a valid hostname."
    if host in BLOCKED_METADATA_HOSTS:
        return False, f"Blocked by SSRF policy: cloud metadata host '{host}' is forbidden."

    # Check raw IP or resolve DNS safely
    check_private = not (ALLOW_PRIVATE_PROBES if allow_private is None else allow_private)
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_link_local or ip.is_multicast or ip.is_unspecified:
            return False, f"Blocked by SSRF policy: address '{host}' is restricted."
        if check_private and (ip.is_private or ip.is_loopback):
            return False, f"Blocked by SSRF policy: private/loopback address '{host}' requires ALLOW_PRIVATE_PROBES=true."
    except ValueError:
        # Hostname (not literal IP) — verify resolution isn't pointing to link-local metadata
        try:
            infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), proto=socket.IPPROTO_TCP)
            for info in infos:
                resolved = ipaddress.ip_address(info[4][0])
                if resolved.is_link_local or str(resolved) in BLOCKED_METADATA_HOSTS:
                    return False, f"Blocked by SSRF policy: '{host}' resolves to restricted address {resolved}."
                if check_private and (resolved.is_private or resolved.is_loopback):
                    return False, f"Blocked by SSRF policy: '{host}' resolves to private address {resolved}."
        except socket.gaierror:
            # DNS resolution failed — let caller report unreachable cleanly
            pass

    return True, "URL passed SSRF validation."


def validate_zip_archive(zip_path: Path) -> dict:
    """Validates a ZIP archive without extracting it to disk (Zip Slip & Zip Bomb protection)."""
    size = zip_path.stat().st_size
    if size > MAX_ZIP_UPLOAD_BYTES:
        raise ValueError(f"ZIP file exceeds {MAX_ZIP_UPLOAD_BYTES // (1024 * 1024)} MB upload limit.")

    if not zipfile.is_zipfile(zip_path):
        raise ValueError("Uploaded file is not a valid ZIP archive.")

    total_uncompressed = 0
    unsafe_entries: list[str] = []
    entry_count = 0

    with zipfile.ZipFile(zip_path, "r") as zf:
        infos = zf.infolist()
        if len(infos) > MAX_ZIP_ENTRIES:
            raise ValueError(f"ZIP archive contains {len(infos)} entries (limit: {MAX_ZIP_ENTRIES}).")

        for info in infos:
            entry_count += 1
            raw_name = info.filename.replace("\\", "/")
            # Zip Slip / absolute path check
            if raw_name.startswith("/") or ".." in raw_name.split("/") or (len(raw_name) >= 2 and raw_name[1] == ":"):
                unsafe_entries.append(raw_name)
                continue
            total_uncompressed += max(0, info.file_size)
            if total_uncompressed > MAX_ZIP_UNCOMPRESSED_BYTES:
                raise ValueError(f"ZIP uncompressed size exceeds {MAX_ZIP_UNCOMPRESSED_BYTES // (1024 * 1024)} MB safety limit.")
            if info.compress_size > 0 and (info.file_size / info.compress_size) > MAX_ZIP_COMPRESSION_RATIO:
                raise ValueError(f"Suspicious compression ratio detected in '{raw_name}' (possible zip bomb).")

    if unsafe_entries:
        raise ValueError(f"Blocked unsafe ZIP path traversal entry: {unsafe_entries[0]}")

    return {
        "valid": True,
        "entry_count": entry_count,
        "compressed_bytes": size,
        "uncompressed_bytes": total_uncompressed,
    }
