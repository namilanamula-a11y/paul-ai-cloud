"""Safety checks: only public http(s) pages, robots.txt respected by default."""
from __future__ import annotations

import ipaddress
import socket
import urllib.robotparser
from urllib.parse import urlparse

USER_AGENT = "PAUL-AI-Cloud/0.1 (+https://github.com/)"


class UnsafeURLError(ValueError):
    pass


def validate_url(url: str, allow_private: bool = False) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise UnsafeURLError(f"URL tidak diizinkan (harus http/https publik): {url!r}")
    host = parsed.hostname.lower()
    if host in {"localhost"} or host.endswith(".local"):
        if not allow_private:
            raise UnsafeURLError(f"URL lokal/private diblokir: {url!r}")
        return url
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror:
        return url  # let the browser surface DNS errors
    # Explicit internal ranges. (ip.is_private also flags harmless special
    # ranges such as 198.18.0.0/15 benchmarking, which some resolvers use.)
    internal = [ipaddress.ip_network(cidr) for cidr in (
        "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8",
        "169.254.0.0/16", "0.0.0.0/8", "::1/128", "fc00::/7", "fe80::/10")]
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if any(ip in net for net in internal) and not allow_private:
            raise UnsafeURLError(f"URL mengarah ke alamat jaringan internal: {url!r}")
    return url


def robots_allows(url: str) -> bool:
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    parser = urllib.robotparser.RobotFileParser(robots_url)
    try:
        parser.read()
    except Exception:
        return True  # no readable robots.txt -> no stated restriction
    return parser.can_fetch(USER_AGENT, url)
