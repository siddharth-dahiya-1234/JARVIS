import { useEffect, useState, type FormEvent } from "react";

const API = "http://127.0.0.1:8765/api/v1";

type Memory = {
  id: string;
  category: string;
  content: string;
  source: string;
  confidence: number;
  created_at: string;
};

type MemoryManagerProps = { sessionToken: string | null };

export default function MemoryManager({ sessionToken }: MemoryManagerProps) {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("general");
  const [content, setContent] = useState("");
  const [memories, setMemories] = useState<Memory[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editCategory, setEditCategory] = useState("general");
  const [editContent, setEditContent] = useState("");

  useEffect(() => {
    if (!sessionToken) {
      setMemories([]);
      setEditingId(null);
    }
  }, [sessionToken]);

  async function search(event?: FormEvent) {
    event?.preventDefault();
    if (!query.trim() || busy) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await fetch(`${API}/memory/search`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...(sessionToken ? { "X-Jarvis-Session": sessionToken } : {}) },
        body: JSON.stringify({ query: query.trim(), limit: 50 }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Memory search failed.");
      setMemories(data.memories);
      if (!data.memories.length) setNotice("No matching memories were found.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Memory search failed.");
    } finally {
      setBusy(false);
    }
  }

  async function save(event: FormEvent) {
    event.preventDefault();
    if (!content.trim() || busy) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await fetch(`${API}/memory`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...(sessionToken ? { "X-Jarvis-Session": sessionToken } : {}) },
        body: JSON.stringify({ category: category.trim() || "general", content: content.trim(), source: "desktop_user" }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not save memory.");
      setMemories(current => [data, ...current.filter(item => item.id !== data.id)]);
      setQuery(content.trim().split(/\s+/).slice(0, 5).join(" "));
      setContent("");
      setNotice("Memory saved to the local database.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save memory.");
    } finally {
      setBusy(false);
    }
  }

  function beginEdit(memory: Memory) {
    setEditingId(memory.id);
    setEditCategory(memory.category);
    setEditContent(memory.content);
    setError("");
    setNotice("");
  }

  async function saveEdit(memoryId: string) {
    if (busy || !editCategory.trim() || !editContent.trim()) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await fetch(`${API}/memory/${memoryId}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json", ...(sessionToken ? { "X-Jarvis-Session": sessionToken } : {}) },
        body: JSON.stringify({ category: editCategory.trim(), content: editContent.trim() }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not update memory.");
      setMemories(current => current.map(item => item.id === memoryId ? data : item));
      setEditingId(null);
      setNotice("Memory updated.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update memory.");
    } finally {
      setBusy(false);
    }
  }

  async function remove(memoryId: string) {
    if (busy || !window.confirm("Permanently delete this memory?")) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const response = await fetch(`${API}/memory/${memoryId}`, { method: "DELETE", headers: sessionToken ? { "X-Jarvis-Session": sessionToken } : {} });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not delete memory.");
      setMemories(current => current.filter(item => item.id !== memoryId));
      setNotice("Memory deleted.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete memory.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section id="memory-manager" className="panel memory-panel">
      <div className="panel-head">
        <div><div className="eyebrow">LONG-TERM MEMORY</div><h3>Inspect and manage memories</h3></div>
        <span className="muted">Local SQLite + full-text search</span>
      </div>
      {!sessionToken && <p className="memory-notice">Unlock the Security Console to manage private memories.</p>}
      <form className="memory-create" onSubmit={save}>
        <input aria-label="Memory category" value={category} onChange={event => setCategory(event.target.value)} placeholder="Category (e.g. preference)" maxLength={80} />
        <textarea aria-label="Memory content" value={content} onChange={event => setContent(event.target.value)} placeholder="Add a fact or preference JARVIS should retain..." rows={2} maxLength={10000} />
        <button disabled={!sessionToken || busy || !content.trim()}>{busy ? "Working..." : "Save memory"}</button>
      </form>
      <form className="memory-search" onSubmit={search}>
        <input aria-label="Search memories" value={query} onChange={event => setQuery(event.target.value)} placeholder="Search saved memories..." maxLength={500} />
        <button disabled={!sessionToken || busy || !query.trim()}>{busy ? "Searching..." : "Search"}</button>
      </form>
      {error && <p className="security-error" role="alert">{error}</p>}
      {notice && <p className="memory-notice" role="status">{notice}</p>}
      <div className="memory-results">
        {memories.map(memory => (
          <article className="memory-item" key={memory.id}>
            <div className="memory-item-head"><span className="tag">{memory.category}</span><small>{new Date(memory.created_at).toLocaleString()}</small></div>
            {editingId === memory.id ? (
              <div className="memory-edit">
                <input aria-label="Edit memory category" value={editCategory} onChange={event => setEditCategory(event.target.value)} maxLength={80} />
                <textarea aria-label="Edit memory content" value={editContent} onChange={event => setEditContent(event.target.value)} rows={3} maxLength={10000} />
                <div className="memory-edit-actions">
                  <button disabled={!sessionToken || busy || !editCategory.trim() || !editContent.trim()} onClick={() => void saveEdit(memory.id)}>Save changes</button>
                  <button className="secondary" disabled={busy} onClick={() => setEditingId(null)}>Cancel</button>
                </div>
              </div>
            ) : <p>{memory.content}</p>}
            <div className="memory-item-foot">
              <small>Source: {memory.source} · Confidence: {Math.round(memory.confidence * 100)}%</small>
              <div className="memory-item-actions">
                {editingId !== memory.id && <button className="task-run" disabled={!sessionToken || busy} onClick={() => beginEdit(memory)}>Edit</button>}
                <button className="task-run danger" disabled={!sessionToken || busy} onClick={() => void remove(memory.id)}>Delete</button>
              </div>
            </div>
          </article>
        ))}
        {!memories.length && <p className="security-empty">Search for a phrase or add a new memory. Saved memories can be permanently deleted here.</p>}
      </div>
      <small className="security-note">Memory is user-managed. JARVIS does not automatically infer or silently save new personal facts from this screen.</small>
    </section>
  );
}
