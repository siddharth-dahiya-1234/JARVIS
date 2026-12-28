from bs4 import BeautifulSoup

from .browser import BrowserFetchError, BrowserURLPolicyError, fetch_public_page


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
    extracted = extract_readable_content(page["html"])
    return {
        "source_url": page["source_url"],
        "status_code": page["status_code"],
        "title": extracted["title"],
        "description": extracted["description"],
        "content": extracted["text"],
        "truncated": extracted["truncated"],
        "redirect_count": page["redirect_count"],
    }
