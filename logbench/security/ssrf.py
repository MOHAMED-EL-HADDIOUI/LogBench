"""Outbound URL/SSRF validation.

Rejects requests to loopback, link-local, private, and reserved address ranges,
plus DNS resolution attacks (the same host resolving to a blocked IP). Used
before any user-supplied URL is passed to an HTTP client.
"""

from __future__ import annotations

import ipaddress
import socket
from typing import Any
from urllib.parse import urlparse


class SSRFValidationError(ValueError):
    """Raised when a URL is not safe to fetch from the server."""


# Private / internal address ranges never reachable from the internet.
PRIVATE_NETWORKS = [
    "10.0.0.0/8",
    "172.16.0.0/12",
    "192.168.0.0/16",
    "127.0.0.0/8",        # loopback
    "169.254.0.0/16",     # link-local (cloud metadata 169.254.169.254)
    "0.0.0.0/8",
    "100.64.0.0/10",      # CGNAT
    "192.0.0.0/24",       # IETF protocol assignments
    "198.18.0.0/15",      # benchmarking
    "224.0.0.0/4",        # multicast
    "240.0.0.0/4",        # reserved
    "::1/128",            # IPv6 loopback
    "::/128",             # IPv6 unspecified
    "fc00::/7",           # IPv6 unique local
    "fe80::/10",          # IPv6 link-local
    "::ffff:0:0/96",      # IPv4-mapped IPv6
]


def _blocked(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return any(ip in ipaddress.ip_network(net) for net in PRIVATE_NETWORKS)


def validate_url(url: str) -> dict[str, Any]:
    """Validate a URL is safe for the server to fetch.

    Returns the parsed URL parts on success. Raises GuardedValidationError
    (a ValueError subclass) on blocked schemes, hosts, or IPs.
    """
    if not url or not isinstance(url, str):
        raise SSRFValidationError("URL is required")

    from urllib.parse import urlparse

    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise SSRFValidationError(f"Blocked URL scheme: {parsed.scheme!r} (only http/https allowed)")
    if not parsed.hostname:
        raise SSRFValidationError("URL has no hostname")

    hostname = parsed.hostname.lower().rstrip(".")

    # Reject embedded-credential URLs outright (user:pass@host)
    if parsed.username or parsed.password:
        raise SSRFValidationError("URLs containing embedded credentials are not allowed")

    # Reject the cloud-metadata gateway explicitly even though link-local catches it.
    if hostname in ("169.254.169.254", "metadata.google.internal", "metadata"):
        raise SSRFValidationError("Cloud metadata endpoints are not allowed")

    try:
        ip = ipaddress.ip_address(hostname)
    except ValueError:
        # DNS name — resolve and check every resolved address
        try:
            infos = socket.getaddrinfo(hostname, None, proto=socket.IPPROTO_TCP)
        except socket.gaierror:
            raise SSRFValidationError(f"Could not resolve host: {hostname}") from None

        addresses = {info[4][0] for info in infos}
        if not addresses:
            raise SSRFValidationError(f"Could not resolve host: {hostname}")
        for addr in addresses:
            try:
                candidate = ipaddress.ip_address(addr)
            except ValueError:
                continue
            if _blocked(candidate):
                raise SSRFValidationError(f"Blocked internal/private address: {addr}")
    else:
        if _blocked(ip):
            raise SSRFValidationError(f"Blocked internal/private address: {hostname}")

    return {
        "scheme": parsed.scheme,
        "hostname": hostname,
        "port": parsed.port,
        "path": parsed.path or "/",
    }