# ADR 0011: DNS-Pinned Public Web Research

- Status: Proposed
- Date: 2026-12-28
- Decision owners: Project maintainers

## Context

JARVIS needs read-only public-web retrieval before it can safely support interactive browser automation. A validate-then-fetch design is vulnerable to DNS rebinding because the HTTP client may resolve the hostname again after validation. Browser content is also untrusted input and can contain prompt-injection attempts or oversized responses.

## Decision

Build the first research transport on HTTPX with a per-request transport that replaces the connection target with a previously validated public IP address. Preserve the original hostname in the HTTP Host header and TLS SNI so certificate hostname verification remains enabled. Disable environment proxies, avoid cookies and browser profiles, and do not execute JavaScript.

Every redirect must be normalized, resolved and checked again. Bound DNS lookup, request time, redirect count, response bytes and extracted text. Request identity transfer encoding, reject any compressed HTTP response, and stream raw bytes under the response-size cap so a small compressed payload cannot expand into an unbounded allocation. Accept HTML/XHTML only. Return the final source URL, title, description and readable text. Treat page text as untrusted data at every model boundary.

The research tool is read-only and classified as PUBLIC_READ. Interactive browser automation, authenticated sessions, downloads and browser-profile access are explicitly out of scope for this transport.

## Alternatives considered

- Validate with DNS, then use a normal HTTP client: rejected because the client can perform a second DNS lookup and connect to a different address.
- Rewrite the URL to an IP without preserving TLS identity: rejected because it breaks hostname-based certificate verification and virtual hosting.
- Use Playwright immediately: deferred because a full browser introduces JavaScript, downloads, persistent state and a larger attack surface before the read-only boundary is proven.
- Use a third-party proxy service: deferred to avoid introducing a new network trust boundary and external dependency.

## Consequences

- Public web pages can be fetched without granting access to private/local address space.
- The initial feature is limited to static HTML/XHTML and does not render JavaScript applications.
- Some legitimate sites may fail because they require JavaScript, cookies, unusual ports or unsupported content types.
- TLS identity must remain tied to the original hostname while the TCP destination is pinned.
- Extracted content must remain clearly separated from system/developer instructions.
- DNS and response limits may reject slow or unusually large sites by design.

## Validation

- Verify the pinned TCP target and original SNI/Host values.
- Verify certificate hostname mismatch is rejected and valid hostname certificates are accepted.
- Verify mixed public/private DNS answers are rejected.
- Verify every redirect is revalidated, including HTTPS-to-HTTP and public-to-private redirects.
- Verify redirect loops, compressed responses, oversized raw bodies, invalid content lengths and timeouts are rejected before content parsing.
- Verify HTML extraction removes active/non-content elements and preserves source URLs.
- Verify task orchestration returns citations and treats page text as untrusted.
- Require Backend CI and review before accepting this ADR or merging the implementation.

## References

- HTTPX transport documentation: https://www.python-httpx.org/advanced/transports/
- Python SSL documentation: https://docs.python.org/3/library/ssl.html
- HTTPcore connection implementation: https://github.com/encode/httpcore
