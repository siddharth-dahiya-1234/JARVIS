import socket

import pytest

from jarvis import browser
from jarvis.browser import (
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
