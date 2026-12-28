import { useEffect, useState } from "react";

const API = "http://127.0.0.1:8765/api/v1";
type WorkspaceFile = { path: string; name: string; suffix: string; size: number };
type DocumentResult = { path: string; format: string; page_count?: number | null; text: string; character_count: number; truncated: boolean; read_only: boolean };

export default function DocumentsWorkbench({ sessionToken }: { sessionToken: string | null }) {
  const [files, setFiles] = useState<WorkspaceFile[]>([]);
  const [selected, setSelected] = useState("");
  const [document, setDocument] = useState<DocumentResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      if (!sessionToken) { setFiles([]); setSelected(""); setDocument(null); return; }
      try {
        const response = await fetch(`${API}/files`, { headers: { "X-Jarvis-Session": sessionToken } });
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || "Could not list workspace files.");
        const supported = (data.files as WorkspaceFile[]).filter(file =>
          [".txt", ".md", ".rst", ".csv", ".json", ".yaml", ".yml", ".xml", ".docx", ".pdf"].includes(file.suffix.toLowerCase())
        );
        if (active) {
          setFiles(supported);
          setSelected(current => current && supported.some(file => file.path === current) ? current : supported[0]?.path || "");
        }
      } catch (err) { if (active) setError(err instanceof Error ? err.message : "Workspace is unavailable."); }
    }
    void load();
    return () => { active = false; };
  }, [sessionToken]);

  async function readDocument() {
    if (!sessionToken || !selected || busy) return;
    setBusy(true); setError(""); setDocument(null);
    try {
      const response = await fetch(`${API}/files/read-document`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Jarvis-Session": sessionToken },
        body: JSON.stringify({ path: selected, max_characters: 50000 }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Document extraction failed.");
      setDocument(data as DocumentResult);
    } catch (err) { setError(err instanceof Error ? err.message : "Document extraction failed."); }
    finally { setBusy(false); }
  }

  return <section className="panel documents-workbench" id="documents-workbench">
    <div className="panel-head">
      <div><div className="eyebrow">LOCAL DOCUMENTS</div><h3>Documents workbench</h3></div>
      <span className="tag ready">READ ONLY</span>
    </div>
    <p className="data-description">Extract bounded text from workspace documents. DOCX and PDF extraction is read-only. PDFs are limited to 250 pages; encrypted and malformed PDFs are rejected.</p>
    {!sessionToken ? <div className="empty">Unlock the Security Console to access workspace documents.</div> : <>
      <div className="data-controls">
        <select aria-label="Select workspace document" value={selected} onChange={event => { setSelected(event.target.value); setDocument(null); }}>
          <option value="">Select a document</option>
          {files.map(file => <option key={file.path} value={file.path}>{file.path}</option>)}
        </select>
        <button type="button" disabled={!selected || busy} onClick={() => void readDocument()}>{busy ? "Extracting…" : "Read document"}</button>
      </div>
      {files.length === 0 && <small className="research-hint">No supported text, DOCX or PDF documents were found in the workspace.</small>}
      {error && <p className="research-error" role="alert">{error}</p>}
      {document && <article className="research-result">
        <div className="research-result-head"><b>{document.path}</b><span>{document.format.toUpperCase()}{document.page_count ? ` · ${document.page_count} pages` : ""} · {document.character_count.toLocaleString()} chars</span></div>
        {document.truncated && <small className="data-warning">Text preview truncated at the configured limit.</small>}
        <pre>{document.text}</pre>
      </article>}
    </>}
  </section>;
}
