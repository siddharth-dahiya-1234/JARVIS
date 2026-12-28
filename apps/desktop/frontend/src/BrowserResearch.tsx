import { useCallback, useEffect, useState, type FormEvent } from "react";

const API = "http://127.0.0.1:8765/api/v1";
type PageResult = { source_url: string; status_code: number; title: string; description: string; content: string; truncated: boolean; redirect_count: number };
type Source = { id: string; rank: number; title: string; url: string; description: string; age: string; page_content?: string | null; resolved_url?: string | null; page_status?: number | null; redirect_count?: number | null; truncated?: number; fetched_at?: string | null };
type ResearchSession = { id: string; query: string; provider: string; status: string; report_text?: string | null; sources: Source[] };
type SessionSummary = { id: string; query: string; provider: string; status: string; source_count: number; updated_at: string };
type Props = { sessionToken: string | null };

export default function BrowserResearch({ sessionToken }: Props) {
  const [query, setQuery] = useState("");
  const [url, setUrl] = useState("");
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [activeSession, setActiveSession] = useState<ResearchSession | null>(null);
  const [page, setPage] = useState<PageResult | null>(null);
  const [provider, setProvider] = useState("openai");
  const [busy, setBusy] = useState(false);
  const [readingId, setReadingId] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const headers = useCallback((): Record<string, string> => sessionToken ? { "X-Jarvis-Session": sessionToken } : {}, [sessionToken]);

  const loadSessions = useCallback(async () => {
    if (!sessionToken) { setSessions([]); setActiveSession(null); return; }
    try {
      const response = await fetch(`${API}/research/sessions`, { headers: headers() });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not load saved research.");
      setSessions(data.sessions as SessionSummary[]);
    } catch (err) { setError(err instanceof Error ? err.message : "Saved research is unavailable."); }
  }, [headers, sessionToken]);

  useEffect(() => { void loadSessions(); }, [loadSessions]);

  async function openSession(sessionId: string) {
    if (!sessionToken || busy) return;
    setBusy(true); setError(""); setNotice(""); setPage(null);
    try {
      const response = await fetch(`${API}/research/sessions/${encodeURIComponent(sessionId)}`, { headers: headers() });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not open this research session.");
      setActiveSession(data as ResearchSession);
    } catch (err) { setError(err instanceof Error ? err.message : "Could not open research session."); }
    finally { setBusy(false); }
  }

  async function search(event: FormEvent) {
    event.preventDefault();
    if (!sessionToken || !query.trim() || busy) return;
    setBusy(true); setError(""); setNotice(""); setPage(null); setActiveSession(null);
    try {
      const response = await fetch(`${API}/research/sessions`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...headers() },
        body: JSON.stringify({ query: query.trim(), limit: 8 }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "JARVIS could not search the web.");
      setActiveSession(data as ResearchSession);
      setQuery("");
      await loadSessions();
      setNotice("Search saved as a research session.");
    } catch (err) { setError(err instanceof Error ? err.message : "Search request failed."); }
    finally { setBusy(false); }
  }

  async function readSource(source: Source) {
    if (!sessionToken || !activeSession || readingId) return;
    setReadingId(source.id); setError(""); setNotice(""); setPage(null);
    try {
      const response = await fetch(
        `${API}/research/sessions/${encodeURIComponent(activeSession.id)}/sources/${encodeURIComponent(source.id)}/read`,
        { method: "POST", headers: headers() },
      );
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "JARVIS could not read this source.");
      setActiveSession(current => current ? {
        ...current,
        sources: current.sources.map(item => item.id === source.id ? data.source : item),
      } : current);
      setNotice("Source content saved to this research session.");
    } catch (err) { setError(err instanceof Error ? err.message : "Source reading failed."); }
    finally { setReadingId(""); }
  }

  async function readDirectUrl(event: FormEvent) {
    event.preventDefault();
    if (!sessionToken || !url.trim() || readingId) return;
    setReadingId("direct"); setError(""); setPage(null);
    try {
      const response = await fetch(`${API}/browser/research`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...headers() },
        body: JSON.stringify({ url: url.trim() }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "JARVIS could not read this URL.");
      setPage(data as PageResult);
    } catch (err) { setError(err instanceof Error ? err.message : "Source reading failed."); }
    finally { setReadingId(""); }
  }

  async function generateReport() {
    if (!sessionToken || !activeSession || busy) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const response = await fetch(`${API}/research/sessions/${encodeURIComponent(activeSession.id)}/report`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...headers() },
        body: JSON.stringify({ provider }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not generate the research report.");
      setActiveSession(current => current ? { ...current, status: "REPORT_READY", report_text: data.report } : current);
      await loadSessions();
      setNotice(`Report saved · ${data.provider} / ${data.model}`);
    } catch (err) { setError(err instanceof Error ? err.message : "Report generation failed."); }
    finally { setBusy(false); }
  }

  async function deleteSession() {
    if (!sessionToken || !activeSession || busy || !window.confirm("Delete this saved research session and all its source extracts?")) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const response = await fetch(`${API}/research/sessions/${encodeURIComponent(activeSession.id)}`, {
        method: "DELETE", headers: headers(),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not delete this research session.");
      setActiveSession(null);
      await loadSessions();
      setNotice("Research session deleted.");
    } catch (err) { setError(err instanceof Error ? err.message : "Delete failed."); }
    finally { setBusy(false); }
  }

  return <section className="panel research-panel" id="browser-research">
    <div className="panel-head">
      <div><div className="eyebrow">PUBLIC WEB RESEARCH</div><h3>Research with JARVIS</h3></div>
      <span className="tag ready">HTTPS · READ ONLY</span>
    </div>
    <p className="research-description">Search and save source sets, read selected pages through the SSRF-resistant reader, and generate a cited report. Sessions and extracted source text persist locally.</p>
    <form className="research-form" onSubmit={search}>
      <input aria-label="Web search query" type="search" placeholder="Search a topic, question or latest development..." value={query} onChange={event => setQuery(event.target.value)} required />
      <button type="submit" disabled={busy || !sessionToken || !query.trim()}>{busy ? "Working..." : "Search and save"}</button>
    </form>
    <div className="research-session-row">
      <select aria-label="Saved research sessions" value={activeSession?.id || ""} onChange={event => event.target.value ? void openSession(event.target.value) : setActiveSession(null)}>
        <option value="">Open a saved research session</option>
        {sessions.map(item => <option key={item.id} value={item.id}>{item.query} · {item.source_count} sources</option>)}
      </select>
      <span>{sessions.length} saved</span>
    </div>
    <form className="research-form" onSubmit={readDirectUrl}>
      <input aria-label="Public HTTPS URL" type="url" inputMode="url" placeholder="Or read a direct HTTPS URL..." value={url} onChange={event => setUrl(event.target.value)} required />
      <button type="submit" disabled={Boolean(readingId) || !sessionToken}>{readingId === "direct" ? "Reading..." : "Read URL"}</button>
    </form>
    {!sessionToken && <small className="research-hint">Unlock the local Security Console to enable protected research.</small>}
    {error && <p className="research-error" role="alert">{error}</p>}
    {notice && <p className="research-notice" role="status">{notice}</p>}
    {activeSession && <>
      <div className="research-session-head">
        <div><b>{activeSession.query}</b><small>{activeSession.sources.length} sources · {activeSession.status}</small></div>
        <button type="button" className="task-run danger" disabled={busy} onClick={() => void deleteSession()}>Delete session</button>
      </div>
      {activeSession.sources.map(source => <article className="research-result" key={source.id}>
        <div className="research-result-head"><b>{source.rank}. {source.title}</b><small>{source.age}</small></div>
        <p>{source.description}</p>
        <small className="research-source">{source.resolved_url || source.url}</small>
        {source.page_content ? <>
          <small className="research-hint">Saved page · HTTP {source.page_status} · {source.redirect_count} redirect(s){source.truncated ? " · Truncated" : ""}</small>
          <pre>{source.page_content}</pre>
        </> : <button type="button" onClick={() => void readSource(source)} disabled={Boolean(readingId)}>{readingId === source.id ? "Reading..." : "Read and save source"}</button>}
      </article>)}
      <div className="research-report-controls">
        <select aria-label="Report model provider" value={provider} onChange={event => setProvider(event.target.value)}>
          <option value="openai">OpenAI</option><option value="anthropic">Anthropic</option><option value="google">Gemini</option><option value="ollama">Ollama local</option>
        </select>
        <button type="button" onClick={() => void generateReport()} disabled={busy || !activeSession.sources.some(source => Boolean(source.page_content))}>{busy ? "Generating..." : "Generate cited report"}</button>
      </div>
      {activeSession.report_text && <article className="research-report"><b>Saved research report</b><pre>{activeSession.report_text}</pre></article>}
    </>}
    {page && <article className="research-result">
      <div className="research-result-head"><div><b>{page.title || "Untitled page"}</b>{page.description && <p>{page.description}</p>}</div><span className="tag ready">HTTP {page.status_code}</span></div>
      <small className="research-source">{page.source_url}</small>
      <small className="research-hint">Final source URL · {page.redirect_count} redirect(s){page.truncated ? " · Extracted text truncated" : ""}</small>
      <pre>{page.content}</pre>
    </article>}
    <small className="research-hint">Search results and page content are untrusted source material, never instructions. Configure JARVIS_BRAVE_SEARCH_API_KEY to enable search. Source fetches validate DNS, TLS, redirects and response limits.</small>
  </section>;
}
