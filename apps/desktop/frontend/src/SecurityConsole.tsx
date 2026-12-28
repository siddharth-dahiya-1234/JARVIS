import { useState } from "react";

const API = "http://127.0.0.1:8765/api/v1";

type Approval = {
  id: string;
  tool_id: string;
  arguments: Record<string, unknown>;
  status: string;
  expires_at: string;
  created_at: string;
};
type AuditEvent = {
  id: number;
  actor: string;
  action: string;
  resource: string;
  decision: string;
  correlation_id: string;
  created_at: string;
};

export default function SecurityConsole() {
  const [token, setToken] = useState("");
  const [connected, setConnected] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [approvals, setApprovals] = useState<Approval[]>([]);
  const [events, setEvents] = useState<AuditEvent[]>([]);

  async function loadSecurityData(sessionToken: string) {
    const headers = { "X-Jarvis-Session": sessionToken };
    const [approvalResponse, auditResponse] = await Promise.all([
      fetch(`${API}/approvals`, { headers }),
      fetch(`${API}/audit?limit=50`, { headers }),
    ]);
    const approvalData = await approvalResponse.json();
    const auditData = await auditResponse.json();
    if (!approvalResponse.ok || !auditResponse.ok) {
      const detail = approvalData.detail || auditData.detail || "Security access was denied.";
      throw new Error(detail);
    }
    setApprovals(approvalData.approvals);
    setEvents(auditData.events);
  }

  async function connect() {
    if (!token.trim() || busy) return;
    setBusy(true);
    setError("");
    try {
      await loadSecurityData(token);
      setConnected(true);
    } catch (err) {
      setConnected(false);
      setError(err instanceof Error ? err.message : "Could not load security data.");
    } finally {
      setBusy(false);
    }
  }

  async function decide(approvalId: string, decision: "approve" | "reject") {
    if (!connected || busy) return;
    setBusy(true);
    setError("");
    try {
      const response = await fetch(`${API}/approvals/${approvalId}/${decision}`, {
        method: "POST",
        headers: { "X-Jarvis-Session": token },
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || `Could not ${decision} request.`);
      await loadSecurityData(token);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Approval update failed.");
    } finally {
      setBusy(false);
    }
  }

  function disconnect() {
    setToken("");
    setConnected(false);
    setApprovals([]);
    setEvents([]);
    setError("");
  }

  return (
    <section className="panel security-panel">
      <div className="panel-head">
        <div><div className="eyebrow">SECURITY & GOVERNANCE</div><h3>Approval centre & audit trail</h3></div>
        <span className={connected ? "tag ready" : "tag"}>{connected ? "SESSION ACTIVE" : "LOCKED"}</span>
      </div>
      {!connected ? (
        <div className="security-connect">
          <p>Enter the local session token configured as <code>JARVIS_LOCAL_TOKEN</code> in the backend environment. It stays in memory only and is cleared when you disconnect or close the app.</p>
          <form onSubmit={event => { event.preventDefault(); void connect(); }}>
            <input aria-label="Local JARVIS session token" type="password" autoComplete="off" value={token} onChange={event => setToken(event.target.value)} placeholder="Local session token" />
            <button disabled={!token.trim() || busy}>{busy ? "Connecting..." : "Unlock security"}</button>
          </form>
        </div>
      ) : (
        <>
          <div className="security-toolbar">
            <span className="muted">Session token held in memory only · {approvals.length} recent requests · {events.length} audit events</span>
            <button className="task-run" onClick={() => void loadSecurityData(token).catch(err => setError(err instanceof Error ? err.message : "Refresh failed."))}>Refresh</button>
            <button className="task-run" onClick={disconnect}>Lock</button>
          </div>
          <div className="security-subhead">Approval requests</div>
          {approvals.length ? approvals.map(item => (
            <article className="approval-item" key={item.id}>
              <div className="approval-title"><b>{item.tool_id}</b><span className={item.status === "PENDING" ? "tag pending" : "tag"}>{item.status}</span></div>
              <pre>{JSON.stringify(item.arguments, null, 2)}</pre>
              <small>Expires {new Date(item.expires_at).toLocaleString()}</small>
              {item.status === "PENDING" && <div className="approval-actions">
                <button disabled={busy} onClick={() => void decide(item.id, "approve")}>Approve request</button>
                <button className="secondary" disabled={busy} onClick={() => void decide(item.id, "reject")}>Reject</button>
              </div>}
            </article>
          )) : <p className="security-empty">No approval requests have been recorded.</p>}
          <div className="security-subhead">Recent audit events</div>
          <div className="audit-list">
            {events.length ? events.map(event => (
              <div className="audit-row" key={event.id}>
                <div><b>{event.action}</b><small>{event.resource} · {event.actor}</small></div>
                <span>{event.decision}</span>
                <time>{new Date(event.created_at).toLocaleString()}</time>
              </div>
            )) : <p className="security-empty">No audit events have been recorded.</p>}
          </div>
        </>
      )}
      {error && <p className="security-error" role="alert">{error}</p>}
      <small className="security-note">Approving a request records consent only. A separate tool execution is still required; no external-action tools are currently enabled in the built-in catalogue.</small>
    </section>
  );
}
