import { useEffect, useRef, useState, type FormEvent } from "react";
import { invoke } from "@tauri-apps/api/core";
import SecurityConsole from "./SecurityConsole";
import MemoryManager from "./MemoryManager";
import VoiceControls, { speakWithSystemVoice } from "./VoiceControls";
import BrowserResearch from "./BrowserResearch";
import StorageAnalysis from "./StorageAnalysis";
import AgentManager from "./AgentManager";
import DataWorkbench from "./DataWorkbench";
import DocumentsWorkbench from "./DocumentsWorkbench";
import SystemWorkbench from "./SystemWorkbench";
import CodeWorkbench from "./CodeWorkbench";
import RemindersWorkbench from "./RemindersWorkbench";
import WeatherWorkbench from "./WeatherWorkbench";
import { API_CONTRACT_VERSION, type EventEnvelope, type HealthResponse } from "./api-contracts";
import {
  Activity, Bot, BrainCircuit, Cpu, Database, FolderSearch, Gauge, Volume2,
  Headphones, Layers3, Monitor, Network, Radio, ShieldCheck,
  Sparkles, Workflow, Zap
} from "lucide-react";

const API = "http://127.0.0.1:8765/api/v1";

type Health = HealthResponse;
type Provider = { provider_id: string; display_name: string; configured: boolean; state: string };
type TaskStep = { id: string; sequence: number; agent_id: string; instruction: string; status: string; result_text?: string | null };
type Conversation = { id: string; title: string; created_at: string; updated_at: string };
type ChatHistoryMessage = { role: string; content: string; created_at?: string };

const systems = [
  ["AI Brain", BrainCircuit, "central_ai_brain"], ["Memory", Database, "memory"], ["Agents", Bot, "multi_agent"],
  ["Voice", Headphones, "voice"], ["Vision", Sparkles, "vision"], ["Windows Control", Monitor, "desktop_automation"],
  ["Browser", Network, "browser"], ["Files", FolderSearch, "files_storage"], ["Coding", Layers3, "coding_intelligence"],
  ["Productivity", Workflow, "productivity"], ["Communication", Radio, "communication"], ["Media", Headphones, "entertainment"],
  ["Live Information", Activity, "live_information"], ["Smart Home", Zap, "smart_home"], ["Proactive AI", Gauge, "proactive_intelligence"],
  ["System Admin", Cpu, "system_administration"], ["Security", ShieldCheck, "security_permissions"], ["Automation", Workflow, "workflow_automation"],
  ["Research", FolderSearch, "browser_research"], ["Documents", Database, "documents"], ["JARVIS Core", Bot, "desktop_interface"],
] as const;

function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [providers, setProviders] = useState<Provider[]>([]);
  const [tasks, setTasks] = useState<{ id: string; goal: string; status: string; result?: { text?: string; error?: string; agent_steps?: { agent_id: string; result: string }[] } | null }[]>([]);
  const [taskSteps, setTaskSteps] = useState<Record<string, TaskStep[]>>({});
  const [expandedTaskId, setExpandedTaskId] = useState<string | null>(null);
  const [loadingSteps, setLoadingSteps] = useState<string | null>(null);
  const [goal, setGoal] = useState("");
  const [error, setError] = useState("");
  const [chatText, setChatText] = useState("");
  const [chatReply, setChatReply] = useState("");
  const [chatProvider, setChatProvider] = useState("openai");
  const [chatBusy, setChatBusy] = useState(false);
  const [chatMetrics, setChatMetrics] = useState<{ provider: string; model: string; latency_ms: number; input_tokens?: number | null; output_tokens?: number | null; estimated_cost_usd?: number | null; cost_estimate_status?: string; intent?: { intent?: string; route?: string } } | null>(null);
  const chatAbortRef = useRef<AbortController | null>(null);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [chatHistory, setChatHistory] = useState<ChatHistoryMessage[]>([]);
  const [conversationBusy, setConversationBusy] = useState(false);
  const [sessionToken, setSessionToken] = useState<string | null>(null);
  const sessionTokenRef = useRef<string | null>(null);
  const [includeMemories, setIncludeMemories] = useState(false);

  useEffect(() => {
    sessionTokenRef.current = sessionToken;
  }, [sessionToken]);

  useEffect(() => {
    if (!tasks.some(task => task.status === "RUNNING")) return;
    const interval = window.setInterval(() => {
      void refresh();
    }, 2000);
    return () => window.clearInterval(interval);
  }, [tasks]);

  async function refresh(tokenOverride?: string | null) {
    const activeToken = tokenOverride === undefined ? sessionTokenRef.current : tokenOverride;
    try {
      const [healthResponse, providerResponse] = await Promise.all([
        fetch(`${API}/health`),
        fetch(`${API}/providers`),
      ]);
      if (!healthResponse.ok || !providerResponse.ok) throw new Error("Backend returned an error");
      setHealth(await healthResponse.json());
      setProviders((await providerResponse.json()).providers);
      if (!activeToken) {
        setTasks([]);
        setConversations([]);
        setError("Unlock the Security Console to access private JARVIS data.");
        return;
      }
      const headers = { "X-Jarvis-Session": activeToken };
      const [taskResponse, conversationResponse] = await Promise.all([
        fetch(`${API}/tasks`, { headers }),
        fetch(`${API}/conversations`, { headers }),
      ]);
      if (!taskResponse.ok || !conversationResponse.ok) {
        if (taskResponse.status === 401 || conversationResponse.status === 401) {
          setSessionToken(null);
          throw new Error("Local session expired. Unlock the Security Console again.");
        }
        throw new Error("Could not load private JARVIS data.");
      }
      setTasks((await taskResponse.json()).tasks);
      setConversations((await conversationResponse.json()).conversations);
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Backend unavailable. Check the JARVIS service.");
    }
  }

  useEffect(() => {
    let active = true;
    async function initialize() {
      let token: string | null = null;
      try {
        token = await invoke<string | null>("load_local_session_token");
        if (active && token) setSessionToken(token);
      } catch {
        // A first-run session can be entered manually in the Security Console.
      }
      try {
        await invoke<string>("start_backend");
      } catch {
        // Health polling below presents the actual backend state.
      }
      if (active) await refresh(token);
    }
    void initialize();
    const timer = window.setInterval(() => void refresh(), 5000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, []);

  useEffect(() => {
    if (!sessionToken) return;
    let stopped = false;
    let socket: WebSocket | null = null;
    let retryTimer: number | undefined;
    let pingTimer: number | undefined;

    const connect = () => {
      if (stopped) return;
      socket = new WebSocket("ws://127.0.0.1:8765/api/v1/events");
      socket.onopen = () => {
        socket?.send(JSON.stringify({ type: "auth", token: sessionToken }));
      };
      socket.onmessage = message => {
        try {
          const event = JSON.parse(String(message.data)) as EventEnvelope | { type: string };
          if (event.type === "connection.ready" && pingTimer === undefined) {
            pingTimer = window.setInterval(() => socket?.send("ping"), 15000);
          }
          if (event.type.startsWith("task.") || event.type === "connection.ready") {
            void refresh(sessionToken);
          }
        } catch {
          // Ignore malformed event frames; the durable HTTP refresh remains available.
        }
      };
      socket.onclose = () => {
        if (pingTimer !== undefined) {
          window.clearInterval(pingTimer);
          pingTimer = undefined;
        }
        if (!stopped) retryTimer = window.setTimeout(connect, 2000);
      };
      socket.onerror = () => socket?.close();
    };

    connect();
    return () => {
      stopped = true;
      if (retryTimer !== undefined) window.clearTimeout(retryTimer);
      if (pingTimer !== undefined) window.clearInterval(pingTimer);
      socket?.close();
    };
  }, [sessionToken]);

  useEffect(() => {
    if (sessionToken) {
      if (health) void refresh(sessionToken);
    } else {
      chatAbortRef.current?.abort();
      setTasks([]);
      setConversations([]);
      setChatHistory([]);
      setConversationId(null);
      setChatReply("");
      setChatMetrics(null);
      setTaskSteps({});
      setExpandedTaskId(null);
      setChatText("");
    }
  }, [sessionToken]);

  function navigateTo(sectionId: string) {
    document.getElementById(sectionId)?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  async function restartBackend() {
    setError("");
    try {
      await invoke("stop_backend");
      await invoke("start_backend");
      await new Promise(resolve => window.setTimeout(resolve, 900));
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not restart the backend.");
    }
  }

  async function sendChat(event: FormEvent) {
    event.preventDefault();
    if (!chatText.trim() || chatBusy) return;
    const userText = chatText.trim();
    const controller = new AbortController();
    chatAbortRef.current = controller;
    setChatBusy(true);
    setChatReply("");
    setChatMetrics(null);
    try {
      const response = await fetch(`${API}/chat/stream`, {
        method: "POST",
        signal: controller.signal,
        headers: { "Content-Type": "application/json", ...(sessionToken ? { "X-Jarvis-Session": sessionToken } : {}) },
        body: JSON.stringify({
          conversation_id: conversationId,
          provider: chatProvider,
          messages: [{ role: "user", content: userText }],
          include_memories: includeMemories,
          idempotency_key: crypto.randomUUID(),
        }),
      });
      if (!response.ok) {
        const data = await response.json().catch(() => ({}));
        throw new Error(data.detail || "Streaming model request failed.");
      }
      if (!response.body) throw new Error("The backend did not provide a response stream.");
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let completed = false;
      let completedConversationId = conversationId;
      let activeIntent: { intent?: string; route?: string } | undefined;

      const handleFrame = (frame: string) => {
        const lines = frame.split(/\r?\n/);
        const eventName = lines.find(line => line.startsWith("event:"))?.slice(6).trim() || "message";
        const dataLine = lines.filter(line => line.startsWith("data:")).map(line => line.slice(5).trim()).join("\n");
        if (!dataLine) return;
        const data = JSON.parse(dataLine);
        if (eventName === "meta") {
          activeIntent = data.intent;
          return;
        }
        if (eventName === "delta") {
          setChatReply(current => current + String(data.text || ""));
          return;
        }
        if (eventName === "done") {
          completed = true;
          completedConversationId = data.conversation_id;
          setConversationId(data.conversation_id);
          setChatMetrics({
            provider: data.provider,
            model: data.model,
            latency_ms: data.latency_ms,
            input_tokens: data.input_tokens,
            output_tokens: data.output_tokens,
            estimated_cost_usd: data.estimated_cost_usd,
            cost_estimate_status: data.cost_estimate_status,
            intent: activeIntent || data.intent,
          });
          return;
        }
        if (eventName === "error") {
          throw new Error(data.message || "The response stream failed.");
        }
      };

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const frames = buffer.split(/\r?\n\r?\n/);
        buffer = frames.pop() || "";
        for (const frame of frames) handleFrame(frame);
      }
      buffer += decoder.decode();
      if (buffer.trim()) handleFrame(buffer);
      if (!completed) throw new Error("The response stream ended before JARVIS confirmed completion.");
      setChatReply("");
      setChatText("");
      const privateHeaders: Record<string, string> = sessionToken ? { "X-Jarvis-Session": sessionToken } : {};
      const historyResponse = await fetch(`${API}/conversations/${completedConversationId || ""}/messages`, { headers: privateHeaders });
      if (historyResponse.ok) setChatHistory((await historyResponse.json()).messages);
      const conversationResponse = await fetch(`${API}/conversations`, { headers: privateHeaders });
      if (conversationResponse.ok) setConversations((await conversationResponse.json()).conversations);
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        setChatReply(current => current ? current + "\n\n[Generation stopped. Partial response was not saved.]" : "Generation stopped.");
      } else {
        const message = err instanceof Error ? err.message : "Chat request failed.";
        setChatReply(current => current ? current + "\\n\\n[" + message + "]" : message);
      }
    } finally {
      if (chatAbortRef.current === controller) chatAbortRef.current = null;
      setChatBusy(false);
    }
  }

  function stopChat() {
    chatAbortRef.current?.abort();
  }

  async function openConversation(id: string) {
    stopChat();
    setConversationBusy(true);
    setError("");
    try {
      const response = await fetch(`${API}/conversations/${id}/messages`, { headers: sessionToken ? { "X-Jarvis-Session": sessionToken } : {} });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not load conversation.");
      setConversationId(id);
      setChatHistory(data.messages);
      setChatReply("");
      setChatMetrics(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load conversation.");
    } finally {
      setConversationBusy(false);
    }
  }

  function startNewConversation() {
    stopChat();
    setConversationId(null);
    setChatHistory([]);
    setChatReply("");
    setChatText("");
    setChatMetrics(null);
  }

  async function deleteConversation() {
    if (!conversationId || !window.confirm("Permanently delete this conversation and its messages?")) return;
    try {
      const response = await fetch(`${API}/conversations/${conversationId}`, { method: "DELETE", headers: sessionToken ? { "X-Jarvis-Session": sessionToken } : {} });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not delete conversation.");
      startNewConversation();
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete conversation.");
    }
  }

  async function executeTask(taskId: string) {
    try {
      const response = await fetch(`${API}/tasks/${taskId}/execute`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...(sessionToken ? { "X-Jarvis-Session": sessionToken } : {}) },
        body: JSON.stringify({ provider: chatProvider }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not start task.");
      await refresh();
      window.setTimeout(() => void refresh(), 1500);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Task execution failed.");
    }
  }

  async function cancelTask(taskId: string) {
    try {
      const response = await fetch(`${API}/tasks/${taskId}/cancel`, {
        method: "POST",
        headers: sessionToken ? { "X-Jarvis-Session": sessionToken } : {},
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not cancel task.");
      await refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Task cancellation failed.");
    }
  }

  async function orchestrateTask(taskId: string) {
    try {
      const response = await fetch(`${API}/tasks/${taskId}/orchestrate`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...(sessionToken ? { "X-Jarvis-Session": sessionToken } : {}) },
        body: JSON.stringify({ provider: chatProvider }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not start agent orchestration.");
      await refresh();
      window.setTimeout(() => void refresh(), 1500);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Agent orchestration failed.");
    }
  }
  async function toggleTaskSteps(taskId: string) {
    if (expandedTaskId === taskId) {
      setExpandedTaskId(null);
      return;
    }
    setExpandedTaskId(taskId);
    if (taskSteps[taskId]) return;
    setLoadingSteps(taskId);
    try {
      const response = await fetch(`${API}/tasks/${taskId}/steps`, { headers: sessionToken ? { "X-Jarvis-Session": sessionToken } : {} });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not load specialist steps.");
      setTaskSteps(current => ({ ...current, [taskId]: data.steps }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load specialist steps.");
    } finally {
      setLoadingSteps(null);
    }
  }

  async function createTask(event: FormEvent) {
    event.preventDefault();
    if (!goal.trim()) return;
    const response = await fetch(`${API}/tasks`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...(sessionToken ? { "X-Jarvis-Session": sessionToken } : {}) },
      body: JSON.stringify({ goal: goal.trim() }),
    });
    if (!response.ok) {
      setError("Could not create task.");
      return;
    }
    setGoal("");
    await refresh();
  }

  return (
    <main className="shell">
      <a className="skip-link" href="#overview">Skip to main content</a>
      <aside className="sidebar">
        <div className="brand"><div className="brand-orb"><BrainCircuit size={24}/></div><div><b>J.A.R.V.I.S.</b><small>PERSONAL AI SYSTEM</small></div></div>
        <nav aria-label="Primary navigation">
        <div className="nav-label">COMMAND</div>
        <button className="nav active" onClick={() => navigateTo("overview")}><Activity size={17}/> Overview</button>
        <button className="nav" onClick={() => navigateTo("agent-manager")}><Bot size={17}/> Agents <span>15</span></button>
        <button className="nav" onClick={() => navigateTo("tasks")}><Workflow size={17}/> Workflows</button>
        <button className="nav" onClick={() => navigateTo("memory-manager")}><Database size={17}/> Memory</button>
        <button className="nav" onClick={() => navigateTo("security-console")}><FolderSearch size={17}/> Research & Files</button>
        <div className="nav-label">SYSTEM</div>
        <button className="nav" onClick={() => navigateTo("security-console")}><ShieldCheck size={17}/> Security</button>
        <button className="nav" onClick={() => navigateTo("providers")}><Network size={17}/> Integrations</button>
        <button className="nav" onClick={() => navigateTo("diagnostics")}><Gauge size={17}/> Diagnostics</button>
        </nav>
        <div className="sidebar-bottom"><span className={health ? "pulse" : "pulse off"}/><div><b>{health ? "CORE ONLINE" : "CORE OFFLINE"}</b><small>LOCAL INSTANCE</small></div></div>
      </aside>

      <section className="main" id="overview">
        <header className="topbar">
          <div><div className="eyebrow">PERSONAL INTELLIGENCE SYSTEM</div><h1>Command overview</h1></div>
          <div className="top-status"><span className={health ? "pulse" : "pulse off"}/>{health ? "SYSTEM CONNECTED" : "CONNECTING"}<button className="task-run" onClick={() => void restartBackend()}>Restart backend</button><span className="version">API {API_CONTRACT_VERSION}</span></div>
        </header>

        {error && <div className="alert" role="alert" aria-live="assertive">{error}</div>}

        <section className="hero">
          <div className="hero-copy"><div className="eyebrow cyan">JARVIS INTELLIGENCE</div><h2>At your command.</h2><p>Your desktop intelligence system is initializing. Core services and connected providers will appear here as they come online.</p><form className="command" onSubmit={createTask}><Sparkles size={18}/><input aria-label="Task description" value={goal} onChange={e => setGoal(e.target.value)} placeholder="Create a task or describe what you need..." /><button type="submit">Save task</button></form></div>
          <div className="core-visual"><div className="ring ring-a"/><div className="ring ring-b"/><div className="core"><BrainCircuit size={48}/></div><div className="orbit-dot"/></div>
        </section>

        <div className="section-head"><div><div className="eyebrow">CAPABILITY MATRIX</div><h3>21 intelligence systems</h3></div><span className="muted">Full product scope</span></div>
        <section className="systems" id="capabilities">{systems.map(([name, Icon, serviceId]) => {
          const service = health?.services.find(item => item.service_id === serviceId);
          const state = service?.state || "UNKNOWN";
          return <div className="system" key={name} title={service?.message || "Waiting for service health report."}>
            <div className="system-icon"><Icon size={18}/></div>
            <div><b>{name}</b><small>{state.replaceAll("_", " ")}</small></div>
            <span className={`state-dot ${state.toLowerCase()}`} aria-label={`${name}: ${state}`}/>
          </div>;
        })}</section>

        <div className="columns" id="diagnostics">
          <section className="panel" id="tasks"><div className="panel-head"><div><div className="eyebrow">TASK INBOX</div><h3>Saved tasks</h3></div><span className="muted">{tasks.length} stored</span></div>{tasks.length ? tasks.slice(0, 6).map(task => (
            <div className="task-wrap" key={task.id}>
              <div className="task">
                <span className="task-icon"><Workflow size={16}/></span>
                <div className="task-copy">
                  <b>{task.goal}</b>
                  <small>{task.status}</small>
                  {task.result?.text && <p>{task.result.text}</p>}
                  {task.result?.agent_steps?.length ? <small>{task.result.agent_steps.length} specialist agents completed</small> : null}
                  {task.result?.error && <p className="task-error">{task.result.error}</p>}
                </div>
                {task.result?.agent_steps?.length ? <button className="task-run" onClick={() => void toggleTaskSteps(task.id)}>{expandedTaskId === task.id ? "Hide steps" : "View steps"}</button> : null}
                {(task.status === "RUNNING" || task.status === "QUEUED") && <button className="task-run danger" onClick={() => void cancelTask(task.id)}>Cancel</button>}
                {task.status !== "RUNNING" && task.status !== "COMPLETED" && task.status !== "CANCELLED" && <>
                  <button className="task-run" onClick={() => void executeTask(task.id)}>Run</button>
                  <button className="task-run" onClick={() => void orchestrateTask(task.id)}>Use agents</button>
                </>}
              </div>
              {expandedTaskId === task.id && (
                <div className="task-steps">
                  {loadingSteps === task.id ? <small>Loading specialist steps...</small> : (taskSteps[task.id] || []).map(step => (
                    <div className="task-step" key={step.id}>
                      <div className="task-step-head"><b>{step.sequence}. {step.agent_id}</b><span>{step.status}</span></div>
                      <p>{step.instruction}</p>
                      {step.result_text && <pre>{step.result_text}</pre>}
                    </div>
                  ))}
                  {taskSteps[task.id]?.length === 0 && <small>No specialist steps were recorded for this task.</small>}
                </div>
              )}
            </div>
          )) : <div className="empty">No tasks queued yet.</div>}</section>
          <section className="panel" id="providers"><div className="panel-head"><div><div className="eyebrow">PROVIDER LAYER</div><h3>AI connections</h3></div></div>{providers.map(provider => <div className="provider" key={provider.provider_id}><span>{provider.display_name}</span><span className={provider.configured ? "tag ready" : "tag"}>{provider.state}</span></div>)}</section>
        </div>

        <AgentManager sessionToken={sessionToken} />
        <BrowserResearch sessionToken={sessionToken} />
        <StorageAnalysis sessionToken={sessionToken} />
        <DataWorkbench sessionToken={sessionToken} />
        <DocumentsWorkbench sessionToken={sessionToken} />
        <SystemWorkbench sessionToken={sessionToken} />
        <CodeWorkbench sessionToken={sessionToken} />
        <RemindersWorkbench sessionToken={sessionToken} />
        <WeatherWorkbench sessionToken={sessionToken} />
        <SecurityConsole onSessionToken={setSessionToken} />
        <MemoryManager sessionToken={sessionToken} />

        <section className="panel chat-panel">
          <div className="panel-head">
            <div><div className="eyebrow">CONVERSATIONAL INTELLIGENCE</div><h3>Talk to JARVIS</h3></div>
            <div className="chat-controls">
              <select aria-label="Saved conversation" value={conversationId || ""} disabled={conversationBusy} onChange={event => event.target.value ? void openConversation(event.target.value) : startNewConversation()}>
                <option value="">New conversation</option>
                {conversations.map(item => <option key={item.id} value={item.id}>{item.title || "New conversation"}</option>)}
              </select>
              <select aria-label="AI provider" value={chatProvider} onChange={e => setChatProvider(e.target.value)}>
                <option value="openai">OpenAI</option><option value="anthropic">Anthropic</option><option value="google">Gemini</option><option value="ollama">Ollama local</option>
              </select>
              <button className="task-run" type="button" onClick={startNewConversation}>New chat</button>
              <button className="task-run danger" type="button" disabled={!conversationId} onClick={() => void deleteConversation()}>Delete chat</button>
            </div>
          </div>
          {chatHistory.length > 0 && <div className="chat-history" aria-live="polite">
            {chatHistory.map((message, index) => <article className={`chat-message ${message.role}`} key={`${message.created_at || "message"}-${index}`}>
              <div className="chat-message-head"><b>{message.role === "assistant" ? "JARVIS" : message.role.toUpperCase()}</b>{message.role === "assistant" && <button type="button" className="speak-button" aria-label="Read response aloud" title="Read response aloud" onClick={() => speakWithSystemVoice(message.content)}><Volume2 size={13}/></button>}</div>
              <p>{message.content}</p>
            </article>)}
          </div>}
          <VoiceControls sessionToken={sessionToken} disabled={chatBusy} onTranscript={text => setChatText(current => current ? `${current} ${text}` : text)} />
          <label className="memory-context-toggle">
            <input type="checkbox" checked={includeMemories} onChange={event => setIncludeMemories(event.target.checked)} />
            Include relevant saved memories in this reply
            <span>When enabled, matching saved facts are sent to the selected model provider.</span>
          </label>
          <form className="chat-form" onSubmit={sendChat}>
            <input aria-label="Message JARVIS" value={chatText} onChange={e => setChatText(e.target.value)} placeholder="Ask JARVIS something..." />
            <button disabled={chatBusy}>{chatBusy ? "Streaming..." : "Send"}</button>
            {chatBusy && <button type="button" className="task-run danger" onClick={stopChat}>Stop</button>}
          </form>
          {chatReply && <div className="chat-reply" aria-live="polite">{chatReply}</div>}
          {chatMetrics && <small className="chat-note">
            {chatMetrics.provider} · {chatMetrics.model} · {chatMetrics.latency_ms} ms ·
            ~{chatMetrics.input_tokens ?? "—"} input tokens · ~{chatMetrics.output_tokens ?? "—"} output tokens ·
            Cost: {chatMetrics.estimated_cost_usd == null ? "not configured" : `${chatMetrics.estimated_cost_usd.toFixed(4)}`} ·
            Route: {chatMetrics.intent?.intent || "chat"}
          </small>}
          <small className="chat-note">Native provider streaming · Stop cancels generation · Conversation context is compacted locally.</small>
        </section>

        <footer><span>J.A.R.V.I.S. · WINDOWS DESKTOP</span><span>{health?.services.length ?? 0} services reporting · Local-first</span></footer>
      </section>
    </main>
  );
}

export default App;
