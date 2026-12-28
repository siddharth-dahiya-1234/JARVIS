import { useEffect, useState, type FormEvent } from "react";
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
type Provider = {
  provider_id: "openai" | "anthropic" | "google" | "ollama";
  display_name: string;
  credential_required: boolean;
  configured: boolean;
  state: string;
};
type WorkspaceFile = { path: string; name: string; suffix?: string; size?: number; line?: number; snippet?: string; modified_at: number };
const credentialProviders = [
  { id: "openai", name: "OpenAI" },
  { id: "anthropic", name: "Anthropic" },
  { id: "google", name: "Google Gemini" },
] as const;

type SecurityConsoleProps = { onSessionToken?: (token: string | null) => void };

export default function SecurityConsole({ onSessionToken }: SecurityConsoleProps) {
  const [token, setToken] = useState("");
  const [connected, setConnected] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [approvals, setApprovals] = useState<Approval[]>([]);
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [rememberToken, setRememberToken] = useState(false);
  const [savedToken, setSavedToken] = useState(false);
  const [providers, setProviders] = useState<Provider[]>([]);
  const [providerKeys, setProviderKeys] = useState<Record<string, string>>({});
  const [providerBusy, setProviderBusy] = useState<string | null>(null);
  const [providerTestBusy, setProviderTestBusy] = useState<string | null>(null);
  const [providerTestResults, setProviderTestResults] = useState<Record<string, { success: boolean; latency_ms?: number; model?: string; error?: string }>>({});
  const [backupBusy, setBackupBusy] = useState(false);
  const [lastBackup, setLastBackup] = useState<{ filename: string; size_bytes: number; integrity: string } | null>(null);
  const [workspaceFiles, setWorkspaceFiles] = useState<WorkspaceFile[]>([]);
  const [workspaceQuery, setWorkspaceQuery] = useState("");
  const [workspaceSearchMode, setWorkspaceSearchMode] = useState<"name" | "content">("name");
  const [workspaceContent, setWorkspaceContent] = useState("");
  const [workspacePath, setWorkspacePath] = useState("");
  const [workspaceBusy, setWorkspaceBusy] = useState(false);

  async function loadSecurityData(sessionToken: string) {
    const headers = { "X-Jarvis-Session": sessionToken };
    const [approvalResponse, auditResponse, providerResponse, fileResponse] = await Promise.all([
      fetch(`${API}/approvals`, { headers }),
      fetch(`${API}/audit?limit=50`, { headers }),
      fetch(`${API}/providers`),
      fetch(`${API}/files`, { headers }),
    ]);
    const approvalData = await approvalResponse.json();
    const auditData = await auditResponse.json();
    const providerData = await providerResponse.json();
    const fileData = await fileResponse.json();
    if (!approvalResponse.ok || !auditResponse.ok || !providerResponse.ok || !fileResponse.ok) {
      const detail = approvalData.detail || auditData.detail || providerData.detail || fileData.detail || "Security access was denied.";
      throw new Error(detail);
    }
    setApprovals(approvalData.approvals);
    setEvents(auditData.events);
    setProviders(providerData.providers);
    setWorkspaceFiles(fileData.files);
  }

  useEffect(() => {
    let cancelled = false;
    void invoke<string | null>("load_local_session_token")
      .then(async storedToken => {
        if (!storedToken || cancelled) return;
        setToken(storedToken);
        onSessionToken?.(storedToken);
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
      onSessionToken?.(sessionToken);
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

  async function searchWorkspace(event: FormEvent) {
    event.preventDefault();
    if (!connected || workspaceBusy || !workspaceQuery.trim()) return;
    setWorkspaceBusy(true);
    setError("");
    try {
      const response = await fetch(`${API}/files/${workspaceSearchMode === "content" ? "search-content" : "search"}`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Jarvis-Session": token },
        body: JSON.stringify({ query: workspaceQuery.trim(), limit: 100 }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Workspace search failed.");
      setWorkspaceFiles(workspaceSearchMode === "content" ? data.matches : data.files);
      setWorkspaceContent("");
      setWorkspacePath("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Workspace search failed.");
    } finally {
      setWorkspaceBusy(false);
    }
  }

  async function readWorkspaceFile(path: string) {
    if (!connected || workspaceBusy) return;
    setWorkspaceBusy(true);
    setError("");
    try {
      const response = await fetch(`${API}/files/content?relative_path=${encodeURIComponent(path)}`, {
        headers: { "X-Jarvis-Session": token },
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not read workspace file.");
      setWorkspacePath(data.path);
      setWorkspaceContent(data.content);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not read workspace file.");
    } finally {
      setWorkspaceBusy(false);
    }
  }

  async function createDatabaseBackup() {
    if (!connected || backupBusy) return;
    setBackupBusy(true);
    setError("");
    try {
      const response = await fetch(`${API}/maintenance/backup`, {
        method: "POST",
        headers: { "X-Jarvis-Session": token },
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Database backup failed.");
      setLastBackup({
        filename: data.filename,
        size_bytes: data.size_bytes,
        integrity: data.integrity,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Database backup failed.");
    } finally {
      setBackupBusy(false);
    }
  }

  async function testProviderConnection(providerId: string) {
    if (!connected || providerTestBusy) return;
    setProviderTestBusy(providerId);
    setError("");
    try {
      const response = await fetch(`${API}/providers/${providerId}/test`, {
        method: "POST",
        headers: { "X-Jarvis-Session": token },
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Provider connection test failed.");
      setProviderTestResults(current => ({
        ...current,
        [providerId]: { success: true, latency_ms: data.latency_ms, model: data.model },
      }));
    } catch (err) {
      setProviderTestResults(current => ({
        ...current,
        [providerId]: { success: false, error: err instanceof Error ? err.message : "Connection test failed." },
      }));
    } finally {
      setProviderTestBusy(null);
    }
  }

  async function updateProviderCredential(providerId: string, action: "save" | "remove") {
    if (!connected || providerBusy) return;
    const secret = (providerKeys[providerId] || "").trim();
    if (action === "save" && secret.length < 8) {
      setError("Enter a valid provider API key before saving.");
      return;
    }
    setProviderBusy(providerId);
    setError("");
    try {
      const response = await fetch(`${API}/providers/${providerId}/credential`, {
        method: action === "save" ? "PUT" : "DELETE",
        headers: {
          "Content-Type": "application/json",
          "X-Jarvis-Session": token,
        },
        ...(action === "save" ? { body: JSON.stringify({ api_key: secret }) } : {}),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Provider credential update failed.");
      if (action === "save") {
        setProviderKeys(current => ({ ...current, [providerId]: "" }));
      }
      await loadSecurityData(token);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Provider credential update failed.");
    } finally {
      setProviderBusy(null);
    }
  }

  function disconnect() {
    setToken("");
    onSessionToken?.(null);
    setConnected(false);
    setApprovals([]);
    setEvents([]);
    setProviders([]);
    setProviderKeys({});
    setWorkspaceFiles([]);
    setWorkspaceContent("");
    setWorkspacePath("");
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
    <section id="security-console" className="panel security-panel">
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
          <div className="security-subhead">Local database backup</div>
          <p className="security-description">Create an atomic SQLite backup and verify its integrity before it is kept. Backups are stored locally under data/Backups.</p>
          <div className="backup-controls">
            <button className="task-run" disabled={backupBusy} onClick={() => void createDatabaseBackup()}>{backupBusy ? "Creating backup..." : "Create verified backup"}</button>
            {lastBackup && <span className="backup-result">{lastBackup.filename} · {(lastBackup.size_bytes / 1024).toFixed(1)} KB · integrity {lastBackup.integrity}</span>}
          </div>
          <div className="security-subhead">Workspace files · read-only</div>
          <p className="security-description">Browse, search and preview text files inside the configured JARVIS workspace. File operations are read-only in this build.</p>
          <form className="workspace-search" onSubmit={searchWorkspace}>
            <select aria-label="Workspace search mode" value={workspaceSearchMode} onChange={event => setWorkspaceSearchMode(event.target.value as "name" | "content")}>
              <option value="name">File names</option>
              <option value="content">File contents</option>
            </select>
            <input aria-label="Search workspace files" value={workspaceQuery} onChange={event => setWorkspaceQuery(event.target.value)} placeholder={workspaceSearchMode === "content" ? "Search inside text files..." : "Search file names and paths..."} />
            <button disabled={workspaceBusy || !workspaceQuery.trim()}>{workspaceBusy ? "Searching..." : "Search"}</button>
            <button type="button" className="secondary" disabled={workspaceBusy} onClick={() => void loadSecurityData(token)}>Show recent files</button>
          </form>
          <div className="workspace-file-list">
            {workspaceFiles.map(file => (
              <div className="workspace-file" key={file.path}>
                <div><b>{file.name}</b><small>{file.path}{file.line ? ` · line ${file.line}` : file.size !== undefined ? ` · ${(file.size / 1024).toFixed(1)} KB` : ""}</small>{file.snippet && <small className="workspace-snippet">{file.snippet}</small>}</div>
                <button className="task-run" disabled={workspaceBusy} onClick={() => void readWorkspaceFile(file.path)}>Preview</button>
              </div>
            ))}
            {!workspaceFiles.length && <p className="security-empty">No workspace files listed. Add files to the configured workspace folder or search by name.</p>}
          </div>
          {workspacePath && <div className="workspace-preview"><div className="workspace-preview-head"><b>{workspacePath}</b><button className="task-run" onClick={() => { setWorkspacePath(""); setWorkspaceContent(""); }}>Close preview</button></div><pre>{workspaceContent}</pre></div>}
          <div className="security-subhead">AI provider credentials</div>
          <p className="security-description">Provider keys are stored by the backend in the operating-system credential vault. Keys are never returned to this screen after saving.</p>
          <div className="provider-credential-list">
            {credentialProviders.map(provider => {
              const status = providers.find(item => item.provider_id === provider.id);
              return (
                <article className="provider-credential" key={provider.id}>
                  <div className="provider-credential-head">
                    <b>{provider.name}</b>
                    <span className={status?.configured ? "tag ready" : "tag"}>{status?.configured ? "CONFIGURED" : "NOT CONFIGURED"}</span>
                  </div>
                  <div className="provider-credential-actions">
                    <input
                      type="password"
                      autoComplete="new-password"
                      value={providerKeys[provider.id] || ""}
                      onChange={event => setProviderKeys(current => ({ ...current, [provider.id]: event.target.value }))}
                      placeholder={`New ${provider.name} API key`}
                      aria-label={`${provider.name} API key`}
                    />
                    <button disabled={providerBusy !== null || !(providerKeys[provider.id] || "").trim()} onClick={() => void updateProviderCredential(provider.id, "save")}>{providerBusy === provider.id ? "Saving..." : "Save key"}</button>
                    {status?.configured && <button className="secondary" disabled={providerBusy !== null} onClick={() => void updateProviderCredential(provider.id, "remove")}>Remove</button>}
                    <button className="secondary" disabled={providerTestBusy !== null} onClick={() => void testProviderConnection(provider.id)}>{providerTestBusy === provider.id ? "Testing..." : "Test connection"}</button>
                  </div>
                  {providerTestResults[provider.id] && <small className={providerTestResults[provider.id].success ? "provider-test-success" : "provider-test-error"}>{providerTestResults[provider.id].success ? `Connected · ${providerTestResults[provider.id].model || "model"} · ${providerTestResults[provider.id].latency_ms} ms` : providerTestResults[provider.id].error}</small>}
                </article>
              );
            })}
            <article className="provider-credential">
              <div className="provider-credential-head"><b>Ollama (local)</b><span className="tag">LOCAL PROVIDER</span></div>
              <p className="security-description">No API key is stored for Ollama. Its availability depends on your local Ollama service and downloaded model.</p>
              <button className="task-run" disabled={providerTestBusy !== null} onClick={() => void testProviderConnection("ollama")}>{providerTestBusy === "ollama" ? "Testing..." : "Test local Ollama"}</button>
              {providerTestResults.ollama && <small className={providerTestResults.ollama.success ? "provider-test-success" : "provider-test-error"}>{providerTestResults.ollama.success ? `Connected · ${providerTestResults.ollama.model || "model"} · ${providerTestResults.ollama.latency_ms} ms` : providerTestResults.ollama.error}</small>}
            </article>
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
