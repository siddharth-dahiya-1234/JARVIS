import { useState } from "react";

const API = "http://127.0.0.1:8765/api/v1";

export default function CodeWorkbench({ sessionToken }: { sessionToken: string | null }) {
  const [path, setPath] = useState("new_file.py");
  const [content, setContent] = useState("");
  const [approvalId, setApprovalId] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function requestApproval() {
    if (!sessionToken || !path.trim() || !content || busy) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const response = await fetch(`${API}/approvals`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Jarvis-Session": sessionToken },
        body: JSON.stringify({ tool_id: "workspace.create_text", arguments: { path: path.trim(), content } }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not request file creation approval.");
      setApprovalId(data.id);
      setNotice("Approval request created. Review the exact path and content before approving.");
    } catch (err) { setError(err instanceof Error ? err.message : "Approval request failed."); }
    finally { setBusy(false); }
  }

  async function approveAndCreate() {
    if (!sessionToken || !approvalId || busy) return;
    setBusy(true); setError(""); setNotice("");
    const headers = { "Content-Type": "application/json", "X-Jarvis-Session": sessionToken };
    try {
      const approved = await fetch(`${API}/approvals/${encodeURIComponent(approvalId)}/approve`, { method: "POST", headers });
      if (!approved.ok && approved.status !== 409) {
        const data = await approved.json();
        throw new Error(data.detail || "Approval failed.");
      }
      const executed = await fetch(`${API}/agents/coding/tools/workspace.create_text/execute`, {
        method: "POST", headers,
        body: JSON.stringify({ arguments: { path: path.trim(), content }, approval_id: approvalId }),
      });
      const data = await executed.json();
      if (!executed.ok) throw new Error(data.detail || "Approved file creation failed.");
      setNotice(`Created and verified ${data.result.path} · SHA-256 ${data.result.sha256}`);
      setApprovalId("");
    } catch (err) { setError(err instanceof Error ? err.message : "File creation failed."); }
    finally { setBusy(false); }
  }

  return <section className="panel code-workbench" id="code-workbench">
    <div className="panel-head"><div><div className="eyebrow">APPROVAL-GATED WORKSPACE WRITES</div><h3>Code workbench</h3></div><span className="tag ready">CREATE ONLY</span></div>
    <p className="data-description">Create a new source or text file inside the JARVIS workspace. Existing files cannot be overwritten. JARVIS requests a single-use approval bound to the exact path and content before writing.</p>
    {!sessionToken ? <div className="empty">Unlock the Security Console to create workspace files.</div> : <>
      <label className="code-label">Relative workspace path</label>
      <input value={path} onChange={event => { setPath(event.target.value); setApprovalId(""); }} placeholder="generated/new_file.py" />
      <label className="code-label">File content</label>
      <textarea value={content} onChange={event => { setContent(event.target.value); setApprovalId(""); }} rows={7} placeholder="Write the new file content here..." />
      {!approvalId ? <button type="button" disabled={busy || !path.trim() || !content} onClick={() => void requestApproval()}>{busy ? "Requesting…" : "Request file creation approval"}</button> : <div className="code-approval">
        <span>Pending approval ID: {approvalId}</span>
        <button type="button" disabled={busy} onClick={() => void approveAndCreate()}>{busy ? "Creating…" : "Approve and create file"}</button>
        <button type="button" className="task-run danger" disabled={busy} onClick={() => setApprovalId("")}>Cancel request</button>
      </div>}
      {error && <p className="research-error" role="alert">{error}</p>}
      {notice && <p className="research-notice" role="status">{notice}</p>}
    </>}
  </section>;
}
