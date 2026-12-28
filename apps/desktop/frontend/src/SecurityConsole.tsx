import { useEffect, useState } from "react";
import { invoke } from "@tauri-apps/api/core";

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
  id: string;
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
  const [rememberToken, setRememberToken] = useState(false);
  const [savedToken, setSavedToken] = useState(false);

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

  useEffect(() => {
    let cancelled = false;
    void invoke<string | null>("load_local_session_token")
      .then(async storedToken => {
        if (!storedToken || cancelled) return;
        setToken(storedToken);
        setSavedToken(true);
        try {
          await loadSecurityData(storedToken);
          if (!cancelled) setConnected(true);
        } catch (err) {
          if (!cancelled) {
            setConnected(false);
            setError(err instanceof Error ? err.message : "The saved session could not be unlocked.");
          }
        }
      })
      .catch(() => {
        // The web preview has no native credential vault; manual session entry remains available.
      });
    return () => {
      cancelled = true;
    };
  }, []);

  async function connect() {
    const sessionToken = token.trim();
    if (!sessionToken || busy) return;
    setBusy(true);
    setError("");
    try {
      await loadSecurityData(sessionToken);
      setConnected(true);
      if (rememberToken) {
        try {
          await invoke("store_local_session_token", { token: sessionToken });
          setSavedToken(true);
        } catch {
          setError("Connected successfully, but Windows Credential Manager could not save this token.");
        }
      }
    } catch (err) {
      setConnected(false);
      setError(err instanceof Error ? err.message : "Could not unlock the security console.");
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

  async function forgetSavedToken() {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      await invoke("forget_local_session_token");
      setSavedToken(false);
      setRememberToken(false);
      disconnect();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not remove the saved session.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="panel security-panel">
      <div className="panel-head">
        <div><div className="eyebrow">SECURITY & GOVERNANCE</div><h3>Approval centre & audit trail</h3></div>
        <span className={connected ? "tag ready" : "tag"}>{connected ? "SESSION ACTIVE" : "LOCKED"}</span>
      </div>
      {!connected ? (
        <div className="security-connect">
          <p>Enter the local session token configured as <code>JARVIS_LOCAL_TOKEN</code> in the backend environment. You can optionally remember it in Windows Credential Manager.</p>
          <form onSubmit={event => { event.preventDefault(); void connect(); }}>
            <input aria-label="Local JARVIS session token" type="password" autoComplete="off" value={token} onChange={event => setToken(event.target.value)} placeholder="Local session token" />
            <button disabled={!token.trim() || busy}>{busy ? "Connecting..." : "Unlock security"}</button>
          </form>
          <label className="security-remember">
            <input type="checkbox" checked={rememberToken} onChange={event => setRememberToken(event.target.checked)} />
            Remember securely on this Windows device
          </label>
          {savedToken && <button className="task-run" disabled={busy} onClick={() => void forgetSavedToken()}>Forget saved token</button>}
        </div>
      ) : (
        <>
          <div className="security-toolbar">
            <span className="muted">Session token held in memory · {approvals.length} recent requests · {events.length} audit events</span>
            <button className="task-run" disabled={busy} onClick={() => void loadSecurityData(token).catch(err => setError(err instanceof Error ? err.message : "Refresh failed."))}>Refresh</button>
            <button className="task-run" disabled={busy} onClick={disconnect}>Lock</button>
            {savedToken && <button className="task-run" disabled={busy} onClick={() => void forgetSavedToken()}>Forget device</button>}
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
      <small className="security-note">The saved token is stored by Windows Credential Manager, not browser storage or SQLite. Lock clears the current UI session; Forget removes the saved credential. Approving a request records consent only; no external-action tools are currently enabled.</small>
    </section>
  );
}
