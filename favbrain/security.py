"""SSRF-safe URL validation, safe redirect-checked HTTP fetcher, and HTML/URL hygiene.

Domain: Network & Input Security
IO: Performs DNS resolution and outbound public HTTP(S) requests with strict IP filtering.
"""

from __future__ import annotations

import ipaddress
import socket
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Callable

USER_AGENT = "favbrain/0.1 (+https://github.com/woshiniudunisaac/FavBrain)"
MAX_HTML_BYTES = 5 * 1024 * 1024  # 5 MiB cap for web/feed fetches
MAX_REDIRECTS = 5

ResolverFn = Callable[[str, int], list[str]]


class SSRFError(ValueError):
    """Raised when a URL or its resolved IP violates SSRF safety rules."""


def _is_forbidden_ip(ip_str: str) -> bool:
    """Return True if the IP is non-global (loopback, private, link-local, multicast, reserved)."""
    try:
        ip = ipaddress.ip_address(ip_str)
    except ValueError:
        return True
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
        or not ip.is_global
    )


def default_dns_resolver(hostname: str, port: int) -> list[str]:
    infos = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    ips: list[str] = []
    for info in infos:
        sockaddr = info[4]
        if sockaddr and sockaddr[0] not in ips:
            ips.append(sockaddr[0])
    return ips


def validate_public_url(
    url: str,
    *,
    resolver: ResolverFn | None = None,
) -> urllib.parse.ParseResult:
    """Validate that a URL uses http(s) and resolves exclusively to public routable IPs."""
    raw = (url or "").strip()
    if not raw:
        raise SSRFError("URL cannot be empty")
    parsed = urllib.parse.urlparse(raw)
    if parsed.scheme.lower() not in ("http", "https"):
        raise SSRFError(f"Unsupported URL scheme: {parsed.scheme!r} (only http/https allowed)")
    if not parsed.hostname:
        raise SSRFError("URL is missing a hostname")
    if parsed.username or parsed.password:
        raise SSRFError("Embedded credentials in URL are not allowed")

    host = parsed.hostname.strip().lower()
    if host in ("localhost", "localhost.localdomain") or host.endswith(".local") or host.endswith(".internal"):
        raise SSRFError(f"Blocked local/internal hostname: {host}")

    port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)

    # Direct IP literal check
    try:
        ipaddress.ip_address(host)
        if _is_forbidden_ip(host):
            raise SSRFError(f"Blocked non-public IP literal: {host}")
        return parsed
    except ValueError:
        pass

    resolve_fn = resolver or default_dns_resolver
    try:
        resolved_ips = resolve_fn(host, port)
    except OSError as exc:
        raise SSRFError(f"DNS resolution failed for {host}: {exc}") from exc

    if not resolved_ips:
        raise SSRFError(f"DNS resolution returned no addresses for {host}")

    for ip_str in resolved_ips:
        if _is_forbidden_ip(ip_str):
            raise SSRFError(f"Blocked non-public resolved IP {ip_str} for host {host}")

    return parsed


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Re-validates every HTTP redirect target against SSRF rules before connecting."""

    def __init__(self, resolver: ResolverFn | None = None, max_redirects: int = MAX_REDIRECTS) -> None:
        super().__init__()
        self._resolver = resolver
        self._max_redirects = max_redirects
        self._count = 0

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self._count += 1
        if self._count > self._max_redirects:
            raise SSRFError(f"Too many redirects (>{self._max_redirects})")
        resolved_url = urllib.parse.urljoin(req.full_url, newurl)
        validate_public_url(resolved_url, resolver=self._resolver)
        return super().redirect_request(req, fp, code, msg, headers, resolved_url)


@dataclass
class FetchResult:
    url: str
    final_url: str
    status: int
    content_type: str
    body: bytes


def safe_fetch_bytes(
    url: str,
    *,
    timeout: float = 15.0,
    max_bytes: int = MAX_HTML_BYTES,
    headers: dict[str, str] | None = None,
    resolver: ResolverFn | None = None,
) -> FetchResult:
    """Fetch a public URL safely with SSRF checks on the initial URL and all redirect hops."""
    validate_public_url(url, resolver=resolver)
    req_headers = {"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"}
    if headers:
        req_headers.update(headers)

    req = urllib.request.Request(url, headers=req_headers, method="GET")
    opener = urllib.request.build_opener(_SafeRedirectHandler(resolver=resolver))
    with opener.open(req, timeout=timeout) as resp:
        final_url = resp.geturl()
        validate_public_url(final_url, resolver=resolver)
        content_type = resp.headers.get("Content-Type", "")
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise ValueError(f"Response exceeded {max_bytes} byte limit")
            chunks.append(chunk)
        return FetchResult(
            url=url,
            final_url=final_url,
            status=getattr(resp, "status", 200),
            content_type=content_type,
            body=b"".join(chunks),
        )


def is_safe_http_url(url: str) -> bool:
    """Lightweight syntactic check for rendering clickable links in UI (blocks javascript:/data:)."""
    parsed = urllib.parse.urlparse((url or "").strip())
    return parsed.scheme.lower() in ("http", "https") and bool(parsed.netloc)
