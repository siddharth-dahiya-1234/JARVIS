"""Strict URL and DNS policy primitives for the JARVIS browser subsystem.

This module deliberately validates destinations only. Network fetching is not enabled
until a transport can pin the validated DNS answers through connection establishment.
"""
import asyncio
import ipaddress
import socket
from urllib.parse import urlsplit, urlunsplit


class BrowserURLPolicyError(ValueError):
    """Raised when a browser destination violates the public-web policy."""


_BLOCKED_SUFFIXES = (
    ".localhost",
    ".local",
    ".internal",
    ".test",
    ".invalid",
    ".example",
)


def _validate_public_ip(value: str) -> str:
    try:
        address = ipaddress.ip_address(value)
    except ValueError as exc:
        raise BrowserURLPolicyError("The destination resolved to an invalid IP address.") from exc
    if not address.is_global:
        raise BrowserURLPolicyError("Private, local, reserved, and non-public IP addresses are blocked.")
    return str(address)


def normalize_https_url(raw_url: str) -> tuple[str, str, int]:
    """Normalize an HTTPS URL and reject credentials, local hosts, and unusual ports."""
    if not raw_url or len(raw_url) > 2048:
        raise BrowserURLPolicyError("URL must contain between 1 and 2048 characters.")
    if any(ord(char) < 32 or ord(char) == 127 for char in raw_url):
        raise BrowserURLPolicyError("Control characters are not allowed in URLs.")

    try:
        parsed = urlsplit(raw_url.strip())
        port = parsed.port or 443
    except ValueError as exc:
        raise BrowserURLPolicyError("The URL is malformed.") from exc

    if parsed.scheme.lower() != "https":
        raise BrowserURLPolicyError("Only HTTPS destinations are permitted.")
    if parsed.username is not None or parsed.password is not None:
        raise BrowserURLPolicyError("URLs containing embedded credentials are blocked.")
    if not parsed.hostname:
        raise BrowserURLPolicyError("The URL must include a hostname.")
    if port != 443:
        raise BrowserURLPolicyError("Only the standard HTTPS port 443 is permitted.")

    try:
        host = parsed.hostname.rstrip(".").encode("idna").decode("ascii").lower()
    except UnicodeError as exc:
        raise BrowserURLPolicyError("The hostname contains invalid international characters.") from exc
    if not host or host == "localhost" or host.endswith(_BLOCKED_SUFFIXES):
        raise BrowserURLPolicyError("Local and reserved hostnames are blocked.")

    try:
        literal = ipaddress.ip_address(host)
    except ValueError as exc:
        labels = host.split(".")
        if len(labels) < 2 or any(
            not label or len(label) > 63 or label.startswith("-") or label.endswith("-")
            or not all(char.isalnum() or char == "-" for char in label)
            for label in labels
        ):
            raise BrowserURLPolicyError("The hostname is not a valid public DNS name.") from exc
        if all(char.isdigit() or char == "." for char in host):
            raise BrowserURLPolicyError("Ambiguous numeric hostnames are blocked.") from exc
    else:
        _validate_public_ip(str(literal))

    netloc = f"[{host}]" if ":" in host else host
    normalized = urlunsplit(("https", netloc, parsed.path or "/", parsed.query, ""))
    return normalized, host, 443


def _resolve_host(host: str) -> list[str]:
    try:
        records = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise BrowserURLPolicyError("The public hostname could not be resolved.") from exc

    addresses = list(dict.fromkeys(record[4][0] for record in records))
    if not addresses:
        raise BrowserURLPolicyError("The hostname did not resolve to an address.")
    # Reject the whole hostname if even one answer is non-public. This avoids
    # selecting a public answer while a private answer is also present.
    return sorted({_validate_public_ip(address) for address in addresses})


async def validate_public_https_url(raw_url: str) -> dict:
    """Validate a public HTTPS URL and return its current public DNS answers."""
    normalized, host, _ = normalize_https_url(raw_url)
    try:
        ipaddress.ip_address(host)
    except ValueError:
        addresses = await asyncio.to_thread(_resolve_host, host)
    else:
        addresses = [_validate_public_ip(host)]
    return {
        "url": normalized,
        "hostname": host,
        "resolved_addresses": addresses,
        "policy": "public_https_destination_only",
        "fetch_enabled": False,
    }
