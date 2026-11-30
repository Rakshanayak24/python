import asyncio
import ipaddress
import socket
from urllib.parse import urljoin, urlsplit

from fastapi import HTTPException


def _is_public_ip(value: str) -> bool:
    address = ipaddress.ip_address(value)
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        address = address.ipv4_mapped
    return address.is_global


async def validate_public_url(url: str) -> str:
    """Reject non-HTTP URLs and names resolving to private, local, or reserved IPs."""
    try:
        parts = urlsplit(url)
        if parts.scheme not in {"http", "https"} or not parts.hostname:
            raise ValueError("Only absolute HTTP and HTTPS URLs are supported.")
        if parts.username or parts.password:
            raise ValueError("URLs containing credentials are not allowed.")
        if parts.port is not None and parts.port not in {80, 443}:
            raise ValueError("Only standard HTTP and HTTPS ports are allowed.")
        hostname = parts.hostname.rstrip(".").encode("idna").decode("ascii")
        if hostname.lower() == "localhost" or hostname.lower().endswith(".localhost"):
            raise ValueError("Local hostnames are not allowed.")
        port = parts.port or (443 if parts.scheme == "https" else 80)
        records = await asyncio.get_running_loop().getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
        addresses = {record[4][0] for record in records}
        if not addresses or any(not _is_public_ip(address) for address in addresses):
            raise ValueError("The URL must resolve exclusively to public IP addresses.")
        return url
    except (ValueError, UnicodeError, socket.gaierror, OSError):
        raise HTTPException(status_code=400, detail="Invalid URL or destination is not publicly reachable.")


def redirect_target(current_url: str, location: str) -> str:
    return urljoin(current_url, location)
