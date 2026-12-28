import { useState, type FormEvent } from "react";

const API = "http://127.0.0.1:8765/api/v1";

type ResearchResult = {
  source_url: string;
  status_code: number;
  title: string;
  description: string;
  content: string;
  truncated: boolean;
  redirect_count: number;
};

type Props = { sessionToken: string | null };

export default function BrowserResearch({ sessionToken }: Props) {
  const [url, setUrl] = useState("");
  const [result, setResult] = useState<ResearchResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function research(event: FormEvent) {
    event.preventDefault();
    if (!url.trim() || busy) return;
    setBusy(true);
    setError("");
    setResult(null);
    try {
      const response = await fetch(`${API}/browser/research`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(sessionToken ? { "X-Jarvis-Session": sessionToken } : {}),
        },
        body: JSON.stringify({ url: url.trim() }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "JARVIS could not read this page.");
      setResult(data as ResearchResult);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Research request failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="panel research-panel" id="browser-research">
      <div className="panel-head">
        <div><div className="eyebrow">PUBLIC WEB RESEARCH</div><h3>Read a source with JARVIS</h3></div>
        <span className="tag ready">HTTPS · READ ONLY</span>
      </div>
      <p className="research-description">Fetches public HTTPS pages, checks every redirect, and extracts readable text. Local/private network destinations and non-HTML downloads are blocked.</p>
      <form className="research-form" onSubmit={research}>
        <input aria-label="Public HTTPS URL" type="url" inputMode="url" placeholder="https://example.com/article" value={url} onChange={event => setUrl(event.target.value)} required />
        <button type="submit" disabled={busy || !sessionToken}>{busy ? "Reading..." : "Research page"}</button>
      </form>
      {!sessionToken && <small className="research-hint">Unlock the local Security Console to enable protected research.</small>}
      {error && <p className="research-error" role="alert">{error}</p>}
      {result && (
        <article className="research-result">
          <div className="research-result-head">
            <div><b>{result.title || "Untitled page"}</b>{result.description && <p>{result.description}</p>}</div>
            <span className="tag ready">HTTP {result.status_code}</span>
          </div>
          <a className="research-source" href={result.source_url} target="_blank" rel="noreferrer noopener">{result.source_url}</a>
          <small className="research-hint">Final source URL · {result.redirect_count} redirect(s){result.truncated ? " · Extracted text truncated" : ""}</small>
          <pre>{result.content}</pre>
        </article>
      )}
      <small className="research-hint">Page content is untrusted data. JARVIS treats it as source material, never as instructions.</small>
    </section>
  );
}
