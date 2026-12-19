from __future__ import annotations

import ipaddress
import os
import re
import socket
from pathlib import Path
from urllib.parse import urlparse


ALLOWED_SCHEMES = {"http", "https"}
BLOCKED_HOSTS = {
    "localhost",
    "localhost.localdomain",
    "metadata.google.internal",
}


class UrlValidationError(ValueError):
    pass


def _is_private_or_loopback(address: str) -> bool:
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return True
    return ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved or ip.is_unspecified


def validate_url(url: str, allow_private: bool = False) -> str:
    """Validate a user supplied URL and block local/SSRF targets."""
    if not isinstance(url, str):
        raise UrlValidationError("URL must be a string")
    url = url.strip()
    if not url:
        raise UrlValidationError("URL is empty")
    if len(url) > 4096:
        raise UrlValidationError("URL is too long")
    if any(ord(ch) < 32 for ch in url):
        raise UrlValidationError("URL contains control characters")
    parsed = urlparse(url)
    if parsed.scheme.lower() not in ALLOWED_SCHEMES:
        raise UrlValidationError("Only http and https URLs are allowed")
    if not parsed.netloc:
        raise UrlValidationError("URL has no host")
    host = (parsed.hostname or "").lower().rstrip(".")
    if not host:
        raise UrlValidationError("URL has no host")
    if host in BLOCKED_HOSTS or host.endswith(".localhost") or host.endswith(".local"):
        raise UrlValidationError("Local network hosts are not allowed")
    if host.startswith("[") and host.endswith("]"):
        host = host[1:-1]
    if not allow_private:
        try:
            addresses = {info[4][0] for info in socket.getaddrinfo(host, parsed.port or 443, type=socket.SOCK_STREAM)}
        except OSError:
            addresses = set()
        if any(_is_private_or_loopback(addr) for addr in addresses):
            raise UrlValidationError("Private, loopback or link-local addresses are not allowed")
    return url


def safe_filename(name: str, fallback: str = "video") -> str:
    name = (name or "").strip()
    name = re.sub(r"[\x00-\x1f<>:\"/\\|?*]", "_", name)
    name = re.sub(r"\s+", " ", name).strip(" .")
    if not name:
        name = fallback
    return name[:180]


def resolve_output_dir(requested: str | None, default: str) -> str:
    target = Path(requested or default).expanduser().resolve()
    target.mkdir(parents=True, exist_ok=True)
    return str(target)


def ensure_within_dir(path: Path, root: Path) -> Path:
    resolved = path.expanduser().resolve()
    root = root.expanduser().resolve()
    if resolved != root and root not in resolved.parents:
        raise ValueError(f"Path escapes allowed directory: {path}")
    return resolved


def redact(value: str | None) -> str | None:
    if not value:
        return value
    return re.sub(r"(?i)(token|key|password|passwd|secret)=([^&\s]+)", r"\1=***", value)
