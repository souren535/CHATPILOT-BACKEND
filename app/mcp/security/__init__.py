import ipaddress
import socket
from urllib.parse import urlsplit

from fastapi import HTTPException, status

from app.core.config import settings


def validate_mcp_url(url: str) -> str:
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.fragment
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid MCP server URL. HTTPS is required.",
        )

    allowed_hosts = {
        host.strip().rstrip(".").lower()
        for host in settings.MCP_ALLOWED_HOSTS.split(",")
        if host.strip()
    }
    hostname = parsed.hostname.rstrip(".").lower()
    if not allowed_hosts or hostname not in allowed_hosts:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This MCP server host is not approved.",
        )

    try:
        port = parsed.port or 443
        addresses = {
            ipaddress.ip_address(record[4][0])
            for record in socket.getaddrinfo(
                hostname,
                port,
                type=socket.SOCK_STREAM,
            )
        }
    except (OSError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="MCP server host could not be resolved safely.",
        ) from exc

    if not addresses or any(not address.is_global for address in addresses):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="MCP server host resolves to a non-public address.",
        )

    return url
