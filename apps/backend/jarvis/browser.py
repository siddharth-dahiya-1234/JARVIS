"""SSRF-resistant HTTPS fetching primitives for public-web research."""
import asyncio
import ipaddress
import socket
import ssl
from urllib.parse import urljoin, urlsplit, urlunsplit

import httpx


class BrowserURLPolicyError(ValueError):
    """Raised when a browser destination violates the public-web policy."""


class BrowserFetchError(RuntimeError):
    """Raised when a bounded browser request cannot be completed safely."""


_BLOCKED_SUFFIXES = (".localhost", ".local", ".internal", ".test", ".invalid", ".example")
_REDIRECT_STATUSES = {301, 302, 303, 307, 308}
DEFAULT_MAX_REDIRECTS = 5
DEFAULT_MAX_RESPONSE_BYTES = 2 * 1024 * 1024
DEFAULT_TIMEOUT_SECONDS = 12.0


def _validate_public_ip(value: str) -> str:
    try:
        address = ipaddress.ip_address(value)
    except ValueError as exc:
        raise BrowserURLPolicyError("The destination resolved to an invalid IP address.") from exc
    if not address.is_global:
        raise BrowserURLPolicyError(
            "Private, local, reserved, and non-public IP addresses are blocked."
        )
    return str(address)


def normalize_https_url(raw_url: str) -> tuple[str, str, int]:
    """Normalize an HTTPS URL and reject credentials, local hosts, and unusual ports."""
    if not raw_url or len(raw_url) > 2048:
        raise BrowserURLPolicyError("URL must contain between 1 and 2048 characters.")
    if any(ord(char) < 32 or ord(char) == 127 for char in raw_url):
        raise BrowserURLPolicyError("Control characters are not allowed in URLs.")
    try:
        parsed = urlsplit(raw_url.strip())
        port = parsed.port
        if port is None:
            port = 443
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
        raise BrowserURLPolicyError(
            "The hostname contains invalid international characters."
        ) from exc
    if not host or host == "localhost" or host.endswith(_BLOCKED_SUFFIXES):
        raise BrowserURLPolicyError("Local and reserved hostnames are blocked.")
    try:
        literal = ipaddress.ip_address(host)
    except ValueError as exc:
        labels = host.split(".")
        if len(labels) < 2 or any(
            not label
            or len(label) > 63
            or label.startswith("-")
            or label.endswith("-")
            or not all(char.isalnum() or char == "-" for char in label)
            for label in labels
        ):
            raise BrowserURLPolicyError(
                "The hostname is not a valid public DNS name."
            ) from exc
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
    return sorted({_validate_public_ip(address) for address in addresses})


async def validate_public_https_url(raw_url: str) -> dict:
    """Validate a public HTTPS URL and return its current public DNS answers."""
    normalized, host, _ = normalize_https_url(raw_url)
    try:
        ipaddress.ip_address(host)
    except ValueError:
        try:
            addresses = await asyncio.wait_for(
                asyncio.to_thread(_resolve_host, host),
                timeout=3.0,
            )
        except TimeoutError as exc:
            raise BrowserFetchError("The public hostname lookup timed out.") from exc
    else:
        addresses = [_validate_public_ip(host)]
    return {
        "url": normalized,
        "hostname": host,
        "resolved_addresses": addresses,
        "policy": "public_https_destination_only",
        "fetch_enabled": False,
    }


class _PinnedBackend(httpx.AsyncHTTPTransport):
    """One-request transport pinning the TCP address while retaining origin TLS identity."""

    def __init__(self, hostname: str, address: str, ssl_context: ssl.SSLContext):
        super().__init__(verify=ssl_context, trust_env=False, retries=0)
        self._hostname = hostname
        self._address = address

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        original_url = request.url
        original_host = request.headers.get("host")
        original_extensions = dict(request.extensions)
        pinned_host = f"[{self._address}]" if ":" in self._address else self._address
        request.url = original_url.copy_with(host=pinned_host)
        request.headers["host"] = original_host or self._hostname
        request.extensions["sni_hostname"] = self._hostname
        try:
            return await super().handle_async_request(request)
        finally:
            request.url = original_url
            request.extensions.clear()
            request.extensions.update(original_extensions)
            if original_host is None:
                request.headers.pop("host", None)
            else:
                request.headers["host"] = original_host


async def _request_pinned(
    url: str,
    host: str,
    address: str,
    timeout: float,
    max_response_bytes: int,
) -> tuple[int, dict, bytes]:
    context = ssl.create_default_context()
    context.check_hostname = True
    context.verify_mode = ssl.CERT_REQUIRED
    transport = _PinnedBackend(host, address, context)
    async with httpx.AsyncClient(
        transport=transport,
        follow_redirects=False,
        trust_env=False,
        timeout=httpx.Timeout(timeout),
        headers={
            "User-Agent": "JARVISResearch/1.0",
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Encoding": "identity",
        },
    ) as client:
        response = await client.send(client.build_request("GET", url), stream=True)
        headers = dict(response.headers)
        body = bytearray()
        try:
            content_encoding = headers.get("content-encoding", "identity").strip().lower()
            if content_encoding not in {"", "identity"}:
                raise BrowserFetchError("Compressed HTTP responses are not accepted.")
            declared_length = headers.get("content-length")
            if declared_length:
                try:
                    if int(declared_length) > max_response_bytes:
                        raise BrowserFetchError("The page exceeds the maximum response size.")
                except ValueError:
                    raise BrowserFetchError("The server returned an invalid content length.") from None
            async for chunk in response.aiter_raw():
                body.extend(chunk)
                if len(body) > max_response_bytes:
                    raise BrowserFetchError("The page exceeds the maximum response size.")
            return response.status_code, headers, bytes(body)
        finally:
            await response.aclose()


async def fetch_public_page(
    raw_url: str,
    *,
    max_redirects: int = DEFAULT_MAX_REDIRECTS,
    max_response_bytes: int = DEFAULT_MAX_RESPONSE_BYTES,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
) -> dict:
    """Fetch a bounded HTTPS page, validating and pinning every redirect target."""
    if not 0 <= max_redirects <= 10:
        raise ValueError("max_redirects must be between 0 and 10.")
    if not 1024 <= max_response_bytes <= 10 * 1024 * 1024:
        raise ValueError("max_response_bytes must be between 1024 and 10485760.")
    if not 1 <= timeout_seconds <= 30:
        raise ValueError("timeout_seconds must be between 1 and 30.")
    current = raw_url
    visited: set[str] = set()
    for hop in range(max_redirects + 1):
        validated = await validate_public_https_url(current)
        current = validated["url"]
        if current in visited:
            raise BrowserFetchError("The page returned a redirect loop.")
        visited.add(current)
        try:
            status, headers, body = await asyncio.wait_for(
                _request_pinned(
                    current,
                    validated["hostname"],
                    validated["resolved_addresses"][0],
                    timeout_seconds,
                    max_response_bytes,
                ),
                timeout=timeout_seconds + 1,
            )
        except TimeoutError as exc:
            raise BrowserFetchError("The page request timed out.") from exc
        except httpx.HTTPError as exc:
            raise BrowserFetchError("The public page could not be retrieved safely.") from exc
        if status in _REDIRECT_STATUSES:
            location = headers.get("location")
            if not location:
                raise BrowserFetchError("The redirect response did not include a location.")
            if hop >= max_redirects:
                raise BrowserFetchError("The page exceeded the redirect limit.")
            current = urljoin(current, location)
            continue
        if status < 200 or status >= 300:
            raise BrowserFetchError(f"The page returned HTTP status {status}.")
        if len(body) > max_response_bytes:
            raise BrowserFetchError("The page exceeds the maximum response size.")
        content_type = headers.get("content-type", "").lower()
        media_type = content_type.split(";", 1)[0].strip()
        if media_type not in {"text/html", "application/xhtml+xml"}:
            raise BrowserFetchError("Only HTML pages can be read by the research browser.")
        return {
            "source_url": current,
            "status_code": status,
            "content_type": content_type,
            "content_length": len(body),
            "html": body.decode("utf-8", errors="replace"),
            "redirect_count": hop,
        }
    raise BrowserFetchError("The page could not be fetched within the redirect limit.")
