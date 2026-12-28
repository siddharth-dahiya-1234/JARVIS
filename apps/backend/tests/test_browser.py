import socket

import pytest

from jarvis import browser
from jarvis.browser import (
    BrowserFetchError,
    BrowserURLPolicyError,
    normalize_https_url,
    validate_public_https_url,
)


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com",
        "https://localhost/",
        "https://printer.local/",
        "https://service.internal/",
        "https://127.0.0.1/",
        "https://10.0.0.8/",
        "https://169.254.169.254/latest/meta-data/",
        "https://[::1]/",
        "https://user:password@example.com/",
        "https://example.com:8443/",
        "https://example.com:444/",
        "https://example.com:0/",
        "https://example.com/\nHost: localhost",
    ],
)
def test_browser_url_policy_rejects_unsafe_destinations(url):
    with pytest.raises(BrowserURLPolicyError):
        normalize_https_url(url)


def test_browser_url_policy_normalizes_public_https_url():
    normalized, host, port = normalize_https_url("HTTPS://ExAmPlE.com/path?q=1#fragment")
    assert normalized == "https://example.com/path?q=1"
    assert host == "example.com"
    assert port == 443


def test_browser_url_policy_accepts_public_ip_literal():
    normalized, host, _ = normalize_https_url("https://8.8.8.8/dns")
    assert normalized == "https://8.8.8.8/dns"
    assert host == "8.8.8.8"


@pytest.mark.asyncio
async def test_browser_validation_requires_all_dns_answers_to_be_public(monkeypatch):
    def public_answers(host, port, type):
        return [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port)),
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.4", port)),
        ]

    monkeypatch.setattr(browser.socket, "getaddrinfo", public_answers)
    with pytest.raises(BrowserURLPolicyError, match="non-public|Private"):
        await validate_public_https_url("https://example.com")


@pytest.mark.asyncio
async def test_browser_validation_returns_public_dns_answers(monkeypatch):
    def public_answers(host, port, type):
        return [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port)),
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port)),
        ]

    monkeypatch.setattr(browser.socket, "getaddrinfo", public_answers)
    result = await validate_public_https_url("https://example.com/research")
    assert result["url"] == "https://example.com/research"
    assert result["resolved_addresses"] == ["93.184.216.34"]
    assert result["fetch_enabled"] is False


@pytest.mark.asyncio
async def test_browser_validation_blocks_dns_rebinding_style_private_resolution(monkeypatch):
    def private_answer(host, port, type):
        return [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("192.168.1.20", port)),
        ]

    monkeypatch.setattr(browser.socket, "getaddrinfo", private_answer)
    with pytest.raises(BrowserURLPolicyError, match="Private"):
        await validate_public_https_url("https://192.168.1.20.nip.io/")


@pytest.mark.asyncio
async def test_fetch_validates_every_redirect_target(monkeypatch):
    calls = []

    async def validation(url):
        calls.append(url)
        if url.endswith("redirect"):
            return {
                "url": url,
                "hostname": "example.com",
                "resolved_addresses": ["93.184.216.34"],
            }
        raise BrowserURLPolicyError("blocked redirect")

    async def request(url, host, address, timeout, max_response_bytes):
        return 302, {"location": "https://127.0.0.1/admin"}, b""

    monkeypatch.setattr(browser, "validate_public_https_url", validation)
    monkeypatch.setattr(browser, "_request_pinned", request)
    with pytest.raises(BrowserURLPolicyError):
        await browser.fetch_public_page("https://example.com/redirect")
    assert calls == ["https://example.com/redirect", "https://127.0.0.1/admin"]


@pytest.mark.asyncio
async def test_fetch_enforces_redirect_limit(monkeypatch):
    async def validation(url):
        return {
            "url": url,
            "hostname": "example.com",
            "resolved_addresses": ["93.184.216.34"],
        }

    async def request(url, host, address, timeout, max_response_bytes):
        return 302, {"location": "/next"}, b""

    monkeypatch.setattr(browser, "validate_public_https_url", validation)
    monkeypatch.setattr(browser, "_request_pinned", request)
    with pytest.raises(BrowserFetchError, match="redirect limit"):
        await browser.fetch_public_page("https://example.com/start", max_redirects=1)


@pytest.mark.asyncio
async def test_fetch_enforces_response_size_and_content_type(monkeypatch):
    async def validation(url):
        return {
            "url": url,
            "hostname": "example.com",
            "resolved_addresses": ["93.184.216.34"],
        }

    async def oversized(url, host, address, timeout, max_response_bytes):
        return 200, {"content-type": "text/html"}, b"x" * 2048

    monkeypatch.setattr(browser, "validate_public_https_url", validation)
    monkeypatch.setattr(browser, "_request_pinned", oversized)
    with pytest.raises(BrowserFetchError, match="response size"):
        await browser.fetch_public_page(
            "https://example.com", max_response_bytes=1024
        )

    async def unsupported(url, host, address, timeout, max_response_bytes):
        return 200, {"content-type": "application/pdf"}, b"%PDF"

    monkeypatch.setattr(browser, "_request_pinned", unsupported)
    with pytest.raises(BrowserFetchError, match="HTML"):
        await browser.fetch_public_page("https://example.com")



def test_html_extraction_removes_active_content_and_limits_text():
    from jarvis.research import extract_readable_content

    html = '''<html><head><title>Research title</title><meta name="description" content="A useful summary"></head><body><nav>Navigation noise</nav><main><h1>Key finding</h1><p>Readable paragraph.</p><script>stealCookies()</script><style>.hidden { display:none }</style></main></body></html>'''
    result = extract_readable_content(html)
    assert result["title"] == "Research title"
    assert result["description"] == "A useful summary"
    assert "Key finding" in result["text"]
    assert "Readable paragraph." in result["text"]
    assert "stealCookies" not in result["text"]
    assert "Navigation noise" not in result["text"]


def test_html_extraction_marks_truncated_content():
    from jarvis.research import extract_readable_content

    result = extract_readable_content("<main>" + ("word " * 500) + "</main>", max_characters=1000)
    assert len(result["text"]) == 1000
    assert result["truncated"] is True


@pytest.mark.asyncio
async def test_pinned_transport_dials_validated_ip_and_preserves_tls_hostname(monkeypatch):
    import httpx

    observed = {}

    async def fake_handle(self, request):
        observed["host"] = request.url.host
        observed["header"] = request.headers["host"]
        observed["sni"] = request.extensions["sni_hostname"]
        return httpx.Response(200)

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", fake_handle)
    request = httpx.Request("GET", "https://research.example/path")
    transport = browser._PinnedBackend(
        "research.example",
        "93.184.216.34",
        browser.ssl.create_default_context(),
    )
    await transport.handle_async_request(request)

    assert observed == {
        "host": "93.184.216.34",
        "header": "research.example",
        "sni": "research.example",
    }
    assert request.url.host == "research.example"
    assert request.headers["host"] == "research.example"



@pytest.mark.asyncio
async def test_pinned_request_performs_real_tls_hostname_verification(monkeypatch):
    import asyncio
    import ssl

    import httpx
    import trustme

    ca = trustme.CA()
    certificate = ca.issue_cert("research.example")
    server_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    certificate.configure_cert(server_context)
    client_context = ssl.create_default_context()
    ca.configure_trust(client_context)
    observed = {}

    def capture_sni(ssl_socket, server_name, initial_context):
        observed["sni"] = server_name

    server_context.set_servername_callback(capture_sni)

    async def handle(reader, writer):
        request = await reader.readuntil(b"\r\n\r\n")
        observed["request"] = request
        writer.write(
            b"HTTP/1.1 200 OK\r\nContent-Type: text/html\r\n"
            b"Content-Length: 2\r\nConnection: close\r\n\r\nok"
        )
        await writer.drain()
        writer.close()
        await writer.wait_closed()

    monkeypatch.setattr(browser.ssl, "create_default_context", lambda: client_context)
    server = await asyncio.start_server(handle, "127.0.0.1", 0, ssl=server_context)
    port = server.sockets[0].getsockname()[1]
    try:
        status, headers, body = await browser._request_pinned(
            f"https://research.example:{port}/",
            "research.example",
            "127.0.0.1",
            5,
            1024,
        )
        assert status == 200
        assert body == b"ok"
        assert observed["sni"] == "research.example"
        assert b"host: research.example:" in observed["request"].lower()

        with pytest.raises(httpx.HTTPError):
            await browser._request_pinned(
                f"https://wrong.example:{port}/",
                "wrong.example",
                "127.0.0.1",
                5,
                1024,
            )
    finally:
        server.close()
        await server.wait_closed()


@pytest.mark.asyncio
async def test_fetch_rejects_html_like_but_invalid_media_type(monkeypatch):
    async def validation(url):
        return {
            "url": url,
            "hostname": "example.com",
            "resolved_addresses": ["93.184.216.34"],
        }

    async def invalid_type(url, host, address, timeout, max_response_bytes):
        return 200, {"content-type": "text/html-not-html; charset=utf-8"}, b"<html>not actually HTML</html>"

    monkeypatch.setattr(browser, "validate_public_https_url", validation)
    monkeypatch.setattr(browser, "_request_pinned", invalid_type)
    with pytest.raises(BrowserFetchError, match="Only HTML"):
        await browser.fetch_public_page("https://example.com")


def test_browser_url_policy_accepts_explicit_standard_https_port():
    normalized, host, port = normalize_https_url("https://example.com:443/article")
    assert normalized == "https://example.com/article"
    assert host == "example.com"
    assert port == 443


@pytest.mark.asyncio
async def test_pinned_request_rejects_compressed_response_before_reading(monkeypatch):
    observed = {}
    response = type("FakeResponse", (), {})()
    response.status_code = 200
    response.headers = {"content-encoding": "gzip"}
    response.closed = False

    async def aclose():
        response.closed = True

    async def aiter_raw():
        if False:
            yield b""
        raise AssertionError("compressed response body must not be read")

    response.aclose = aclose
    response.aiter_raw = aiter_raw

    class FakeClient:
        def __init__(self, **kwargs):
            observed["headers"] = kwargs["headers"]

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            return None

        def build_request(self, *_args, **_kwargs):
            return object()

        async def send(self, _request, stream=False):
            assert stream is True
            return response

    monkeypatch.setattr(browser.httpx, "AsyncClient", FakeClient)
    with pytest.raises(BrowserFetchError, match="Compressed HTTP responses"):
        await browser._request_pinned(
            "https://example.com/",
            "example.com",
            "93.184.216.34",
            5,
            1024,
        )

    assert observed["headers"]["Accept-Encoding"] == "identity"
    assert response.closed is True


@pytest.mark.asyncio
async def test_web_search_normalizes_and_deduplicates_provider_results(monkeypatch):
    from jarvis import research

    observed = {}

    class FakeResponse:
        status_code = 200

        def json(self):
            return {
                "web": {
                    "results": [
                        {"title": "First", "url": "https://example.com/one", "description": "Summary", "age": "1 day ago"},
                        {"title": "Duplicate", "url": "https://example.com/one", "description": "Duplicate"},
                        {"title": "Unsafe scheme", "url": "http://example.com/two"},
                        {"title": "Second", "url": "https://example.com/two", "description": "Another"},
                    ]
                }
            }

    class FakeClient:
        def __init__(self, **kwargs):
            observed["headers"] = kwargs["headers"]

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_):
            return None

        async def get(self, url, params):
            observed["url"] = url
            observed["params"] = params
            return FakeResponse()

    monkeypatch.setattr(research.httpx, "AsyncClient", FakeClient)
    result = await research.search_web("  latest   AI research ", 2, "test-key")

    assert result["query"] == "latest AI research"
    assert result["provider"] == "brave"
    assert [item["title"] for item in result["results"]] == ["First", "Second"]
    assert result["results"][0]["rank"] == 1
    assert observed["headers"]["X-Subscription-Token"] == "test-key"
    assert observed["params"]["safesearch"] == "moderate"


@pytest.mark.asyncio
async def test_web_search_requires_a_configured_provider_key():
    from jarvis.research import ResearchProviderUnavailable, search_web

    with pytest.raises(ResearchProviderUnavailable, match="not configured"):
        await search_web("a valid query", api_key=None)
