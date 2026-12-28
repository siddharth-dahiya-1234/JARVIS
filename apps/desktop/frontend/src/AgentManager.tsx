import { useCallback, useEffect, useState } from "react";

const API = "http://127.0.0.1:8765/api/v1";
type Agent = { agent_id: string; display_name: string; purpose: string; allowed_tools: string[]; enabled: boolean; implementation_state: string };

export default function AgentManager({ sessionToken }: { sessionToken: string | null }) {
  const [agents, setAgents] = useState<Agent[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState("");
  const load = useCallback(async () => {
    if (!sessionToken) { setAgents([]); return; }
    try {
      const response = await fetch(`${API}/agents`, { headers: { "X-Jarvis-Session": sessionToken } });
      if (!response.ok) throw new Error("Could not load agent configuration.");
      setAgents((await response.json()).agents);
      setError("");
    } catch (err) { setError(err instanceof Error ? err.message : "Agent service unavailable."); }
  }, [sessionToken]);
  useEffect(() => { void load(); }, [load]);

  async function setEnabled(agentId: string, enabled: boolean) {
    if (!sessionToken || busy) return;
    setBusy(agentId); setError("");
    try {
      const response = await fetch(`${API}/agents/${encodeURIComponent(agentId)}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json", "X-Jarvis-Session": sessionToken },
        body: JSON.stringify({ enabled }),
      });
      if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        throw new Error(body.detail || "Could not update this agent.");
      }
      setAgents(current => current.map(agent => agent.agent_id === agentId ? { ...agent, enabled } : agent));
    } catch (err) { setError(err instanceof Error ? err.message : "Agent update failed."); }
    finally { setBusy(null); }
  }

  return <section className="panel" id="agent-manager">
    <div className="panel-head">
      <div><div className="eyebrow">MULTI-AGENT CONTROL</div><h3>Agent manager</h3></div>
      <span className="muted">{agents.filter(agent => agent.enabled).length} / {agents.length} enabled</span>
    </div>
    {!sessionToken ? <div className="empty">Unlock the Security Console to manage agents.</div> : <>
      <div className="agent-grid">
        {agents.map(agent => <article className="agent-card" key={agent.agent_id}>
          <div><b>{agent.display_name}</b><p>{agent.purpose}</p>
            <div className="agent-meta"><span>{agent.agent_id}</span>
              <span>{agent.allowed_tools.length ? agent.allowed_tools.join(", ") : "No executable tools assigned"}</span>
              <span>{agent.implementation_state === "MODEL_REASONING_ONLY" ? "Reasoning-only" : agent.implementation_state}</span>
            </div>
          </div>
          <label className="agent-toggle"><input type="checkbox" checked={agent.enabled}
            disabled={busy !== null || agent.agent_id === "main" || agent.agent_id === "security"}
            onChange={event => void setEnabled(agent.agent_id, event.target.checked)}
            aria-label={`Enable ${agent.display_name}`} />
            {busy === agent.agent_id ? "Saving…" : agent.enabled ? "On" : "Off"}
          </label>
        </article>)}
      </div>
      <p className="agent-warning">Main Assistant and Security are protected. Some specialists are reasoning-only or have no executable tools; enabling an agent does not grant new permissions.</p>
    </>}
    {error && <p className="agent-error" role="alert">{error}</p>}
  </section>;
}
