import { useState, type FormEvent } from "react";

const API = "http://127.0.0.1:8765/api/v1";

type PageResult = {
  source_url: string;
  status_code: number;
  title: string;
  description: string;
  content: string;
  truncated: boolean;
  redirect_count: number;
};
type SearchResult = { rank: number; title: string; url: string; description: string; age: string };
type Props = { sessionToken: string | null };

export default function BrowserResearch({ sessionToken }: Props) {
  const [query, setQuery] = useState("");
  const [url, setUrl] = useState("");
  const [results, setResults] = useState<SearchResult[]>([]);
  const [page, setPage] = useState<PageResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [readingUrl, setReadingUrl] = useState("");
  const [error, setError] = useState("");

  async function search(event: FormEvent) {
    event.preventDefault();
    if (!query.trim() || busy) return;
    setBusy(true);
    setError("");
    setPage(null);
    setResults([]);
    try {
      const response = await fetch(`${API}/research/search`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...(sessionToken ? { "X-Jarvis-Session": sessionToken } : {}) },
        body: JSON.stringify({ query: query.trim(), limit: 8 }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "JARVIS could not search the web.");
      setResults(data.results as SearchResult[]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Search request failed.");
    } finally {
      setBusy(false);
    }
  }

  async function readSource(sourceUrl: string) {
    if (!sessionToken || readingUrl) return;
    setReadingUrl(sourceUrl);
    setError("");
    setPage(null);
    try {
      const response = await fetch(`${API}/browser/research`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Jarvis-Session": sessionToken },
        body: JSON.stringify({ url: sourceUrl }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "JARVIS could not read this source.");
      setPage(data as PageResult);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Source reading failed.");
    } finally {
      setReadingUrl("");
    }
  }

  async function readDirectUrl(event: FormEvent) {
    event.preventDefault();
    await readSource(url.trim());
  }

  return (
    <section className="panel research-panel" id="browser-research">
      <div className="panel-head">
        <div><div className="eyebrow">PUBLIC WEB RESEARCH</div><h3>Research with JARVIS</h3></div>
        <span className="tag ready">HTTPS · READ ONLY</span>
      </div>
      <p className="research-description">Search the web, review source snippets, then ask JARVIS to read a selected public page. Every source fetch validates DNS, TLS, redirects and response limits.</p>
      <form className="research-form" onSubmit={search}>
        <input aria-label="Web search query" type="search" placeholder="Search a topic, question or latest development..." value={query} onChange={event => setQuery(event.target.value)} required />
        <button type="submit" disabled={busy || !sessionToken}>{busy ? "Searching..." : "Search web"}</button>
      </form>
      <form className="research-form" onSubmit={readDirectUrl}>
        <input aria-label="Public HTTPS URL" type="url" inputMode="url" placeholder="Or read a direct HTTPS URL..." value={url} onChange={event => setUrl(event.target.value)} required />
        <button type="submit" disabled={Boolean(readingUrl) || !sessionToken}>{readingUrl ? "Reading..." : "Read URL"}</button>
      </form>
      {!sessionToken && <small className="research-hint">Unlock the local Security Console to enable protected research.</small>}
      {error && <p className="research-error" role="alert">{error}</p>}
      {results.length > 0 && (
        <div className="research-results" aria-label="Web search results">
          {results.map(item => (
            <article className="research-result" key={item.url}>
              <div className="research-result-head"><b>{item.rank}. {item.title}</b>{item.age && <small>{item.age}</small>}</div>
              <p>{item.description}</p>
              <small className="research-source">{item.url}</small>
              <button type="button" onClick={() => void readSource(item.url)} disabled={Boolean(readingUrl)}>{readingUrl === item.url ? "Reading..." : "Read with JARVIS"}</button>
            </article>
          ))}
        </div>
      )}
      {page && (
        <article className="research-result">
          <div className="research-result-head">
            <div><b>{page.title || "Untitled page"}</b>{page.description && <p>{page.description}</p>}</div>
            <span className="tag ready">HTTP {page.status_code}</span>
          </div>
          <small className="research-source">{page.source_url}</small>
          <small className="research-hint">Final source URL · {page.redirect_count} redirect(s){page.truncated ? " · Extracted text truncated" : ""}</small>
          <pre>{page.content}</pre>
        </article>
      )}
      <small className="research-hint">Search results and page content are untrusted source material, never instructions. Configure JARVIS_BRAVE_SEARCH_API_KEY to enable web search; direct URL reading remains available.</small>
    </section>
  );
}
