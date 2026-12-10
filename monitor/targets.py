"""URL validation. Monitored URLs are user input, so they are an SSRF risk."""

import ipaddress
import socket
from urllib.parse import urlsplit


class InvalidTarget(ValueError):
    pass


def validate_url(url: str, allow_private: bool = False, resolve=socket.getaddrinfo) -> str:
    if not isinstance(url, str) or len(url) > 2000:
        raise InvalidTarget("url must be a string of at most 2000 characters")
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError as exc:
        raise InvalidTarget("malformed url") from exc
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise InvalidTarget("only http and https URLs with a host are allowed")
    if parts.username or parts.password:
        raise InvalidTarget("credentials in the URL are not allowed")
    if allow_private:
        return url
    try:
        infos = resolve(parts.hostname, port or 80, type=socket.SOCK_STREAM)
    except (OSError, UnicodeError) as exc:
        raise InvalidTarget("host cannot be resolved") from exc
    for info in infos:
        if not ipaddress.ip_address(info[4][0].split("%")[0]).is_global:
            raise InvalidTarget("target resolves to a non-public address")
    return url
