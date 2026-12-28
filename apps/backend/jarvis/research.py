import asyncio

from bs4 import BeautifulSoup

from .browser import fetch_public_page


def extract_readable_content(html: str, *, max_characters: int = 30000) -> dict:
    """Extract readable text and a small metadata set from untrusted HTML."""
    if not 1000 <= max_characters <= 100000:
        raise ValueError("max_characters must be between 1000 and 100000.")
    soup = BeautifulSoup(html, "html.parser")
    for element in soup(["script", "style", "noscript", "svg", "canvas", "iframe", "form"]):
        element.decompose()
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    description = ""
    meta = soup.find("meta", attrs={"name": "description"})
    if meta and meta.get("content"):
        description = str(meta["content"]).strip()[:1000]
    root = soup.find("main") or soup.find("article") or soup.body or soup
    text = "\n".join(
        line.strip() for line in root.get_text("\n", strip=True).splitlines() if line.strip()
    )
    return {
        "title": title[:500],
        "description": description,
        "text": text[:max_characters],
        "truncated": len(text) > max_characters,
    }


async def research_page(url: str) -> dict:
    """Fetch one safe page and expose readable text with its canonical source URL."""
    page = await fetch_public_page(url)
    extracted = await asyncio.to_thread(extract_readable_content, page["html"])
    return {
        "source_url": page["source_url"],
        "status_code": page["status_code"],
        "title": extracted["title"],
        "description": extracted["description"],
        "content": extracted["text"],
        "truncated": extracted["truncated"],
        "redirect_count": page["redirect_count"],
    }


class ResearchProviderUnavailable(RuntimeError):
    """Raised when a configured web-search provider cannot serve a query."""


async def search_web(query: str, limit: int = 8, api_key: str | None = None) -> dict:
    """Search the public web through Brave Search; credentials are never persisted here."""
    cleaned = " ".join(query.split())
    if not cleaned or len(cleaned) > 500:
        raise ValueError("Search query must contain between 1 and 500 characters.")
    if not 1 <= limit <= 10:
        raise ValueError("Search result limit must be between 1 and 10.")
    if not api_key:
        raise ResearchProviderUnavailable(
            "Web search is not configured. Add JARVIS_BRAVE_SEARCH_API_KEY to the backend environment."
        )
    import httpx

    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(12.0),
            follow_redirects=False,
            trust_env=False,
            headers={
                "Accept": "application/json",
                "X-Subscription-Token": api_key,
                "User-Agent": "JARVISResearch/1.0",
            },
        ) as client:
            response = await client.get(
                "https://api.search.brave.com/res/v1/web/search",
                params={
                    "q": cleaned,
                    "count": limit,
                    "safesearch": "moderate",
                    "text_decorations": "false",
                },
            )
    except httpx.TimeoutException as exc:
        raise ResearchProviderUnavailable("The web-search provider timed out.") from exc
    except httpx.HTTPError as exc:
        raise ResearchProviderUnavailable("The web-search provider could not be reached.") from exc

    if response.status_code in {401, 403}:
        raise ResearchProviderUnavailable("The web-search provider rejected its configured API key.")
    if response.status_code == 429:
        raise ResearchProviderUnavailable("The web-search provider rate limit was reached.")
    if response.status_code >= 500:
        raise ResearchProviderUnavailable("The web-search provider is temporarily unavailable.")
    if response.status_code != 200:
        raise ResearchProviderUnavailable("The web-search provider returned an unexpected response.")

    try:
        payload = response.json()
        raw_results = payload.get("web", {}).get("results", [])
        results = []
        seen = set()
        for item in raw_results:
            url = item.get("url")
            title = item.get("title")
            if not isinstance(url, str) or not isinstance(title, str):
                continue
            if not url.startswith("https://") or url in seen:
                continue
            seen.add(url)
            results.append({
                "rank": len(results) + 1,
                "title": title[:500],
                "url": url[:2048],
                "description": str(item.get("description") or "")[:2000],
                "age": str(item.get("age") or "")[:80],
            })
            if len(results) >= limit:
                break
    except (AttributeError, TypeError, ValueError) as exc:
        raise ResearchProviderUnavailable("The web-search provider returned invalid result data.") from exc
    return {"query": cleaned, "provider": "brave", "results": results}
