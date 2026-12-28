import { useEffect, useState, type FormEvent } from "react";
import type { Reminder } from "./api-contracts";

const API = "http://127.0.0.1:8765/api/v1";

export default function RemindersWorkbench({ sessionToken }: { sessionToken: string | null }) {
  const [items, setItems] = useState<Reminder[]>([]);
  const [title, setTitle] = useState("");
  const [dueAt, setDueAt] = useState("");
  const [notes, setNotes] = useState("");
  const [recurrence, setRecurrence] = useState<Reminder["recurrence"]>("none");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notificationsEnabled, setNotificationsEnabled] = useState(typeof Notification !== "undefined" && Notification.permission === "granted");
  const headers: Record<string, string> = sessionToken ? { "X-Jarvis-Session": sessionToken } : {};

  async function refresh() {
    if (!sessionToken) { setItems([]); return; }
    const response = await fetch(`${API}/reminders`, { headers });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Could not load reminders.");
    setItems(data.reminders as Reminder[]);
  }

  useEffect(() => {
    let active = true;
    if (sessionToken) {
      fetch(`${API}/reminders`, { headers })
        .then(async response => {
          const data = await response.json();
          if (!response.ok) throw new Error(data.detail || "Could not load reminders.");
          if (active) setItems(data.reminders as Reminder[]);
        })
        .catch(err => { if (active) setError(err instanceof Error ? err.message : "Could not load reminders."); });
    } else setItems([]);
    return () => { active = false; };
  }, [sessionToken]);

  async function enableNotifications() {
    if (typeof Notification === "undefined") { setError("Desktop notifications are not supported by this WebView."); return; }
    const permission = await Notification.requestPermission();
    setNotificationsEnabled(permission === "granted");
    if (permission !== "granted") setError("Allow notifications in Windows app settings to receive reminder alerts.");
    else setError("");
  }

  useEffect(() => {
    if (!sessionToken || !notificationsEnabled) return;
    let active = true;
    const poll = async () => {
      try {
        const response = await fetch(`${API}/reminders/due/claim`, { method: "POST", headers });
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || "Could not check due reminders.");
        if (!active) return;
        for (const reminder of data.reminders as Reminder[]) {
          new Notification("J.A.R.V.I.S. reminder", {
            body: reminder.notes ? `${reminder.title}\\n${reminder.notes}` : reminder.title,
            tag: `jarvis-reminder-${reminder.id}`,
          });
        }
        if ((data.reminders as Reminder[]).length) await refresh();
      } catch (err) { if (active) setError(err instanceof Error ? err.message : "Reminder notifications failed."); }
    };
    void poll();
    const timer = window.setInterval(() => void poll(), 15000);
    return () => { active = false; window.clearInterval(timer); };
  }, [sessionToken, notificationsEnabled]);

  async function create(event: FormEvent) {
    event.preventDefault();
    if (!sessionToken || !title.trim() || !dueAt || busy) return;
    setBusy(true); setError("");
    try {
      const localDate = new Date(dueAt);
      if (Number.isNaN(localDate.getTime())) throw new Error("Choose a valid reminder date and time.");
      const response = await fetch(`${API}/reminders`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...headers },
        body: JSON.stringify({
          title: title.trim(),
          due_at: localDate.toISOString(),
          timezone: Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC",
          notes: notes.trim(),
          recurrence,
        }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not create reminder.");
      setTitle(""); setDueAt(""); setNotes(""); setRecurrence("none");
      await refresh();
    } catch (err) { setError(err instanceof Error ? err.message : "Reminder creation failed."); }
    finally { setBusy(false); }
  }

  async function setCompleted(id: string, completed: boolean) {
    if (!sessionToken) return;
    setError("");
    try {
      const response = await fetch(`${API}/reminders/${id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json", ...headers },
        body: JSON.stringify({ completed }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not update reminder.");
      await refresh();
    } catch (err) { setError(err instanceof Error ? err.message : "Reminder update failed."); }
  }

  async function snooze(id: string, minutes: number) {
    if (!sessionToken) return;
    setError("");
    try {
      const response = await fetch(`${API}/reminders/${id}/snooze`, {
        method: "POST",
        headers: { "Content-Type": "application/json", ...headers },
        body: JSON.stringify({ minutes }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not snooze reminder.");
      await refresh();
    } catch (err) { setError(err instanceof Error ? err.message : "Reminder snooze failed."); }
  }

  async function remove(id: string) {
    if (!sessionToken || !window.confirm("Delete this reminder permanently?")) return;
    setError("");
    try {
      const response = await fetch(`${API}/reminders/${id}`, { method: "DELETE", headers });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Could not delete reminder.");
      await refresh();
    } catch (err) { setError(err instanceof Error ? err.message : "Reminder deletion failed."); }
  }

  return <section className="panel reminders-workbench" id="reminders-workbench">
    <div className="panel-head"><div><div className="eyebrow">PERSONAL PRODUCTIVITY</div><h3>Reminders</h3></div><span className="tag ready">{items.length} upcoming</span></div>
    {!sessionToken ? <div className="empty">Unlock the Security Console to manage local reminders.</div> : <>
      <div className="reminder-notifications"><span>{notificationsEnabled ? "Desktop notifications enabled" : "Notifications are off"}</span><button type="button" onClick={() => void enableNotifications()}>{notificationsEnabled ? "Notifications enabled" : "Enable notifications"}</button></div>
      <form className="reminder-form" onSubmit={create}>
        <input aria-label="Reminder title" value={title} onChange={event => setTitle(event.target.value)} placeholder="What should JARVIS remind you about?" maxLength={160} required />
        <input aria-label="Reminder date and time" type="datetime-local" value={dueAt} onChange={event => setDueAt(event.target.value)} required />
        <textarea aria-label="Reminder notes" value={notes} onChange={event => setNotes(event.target.value)} placeholder="Optional notes" rows={2} maxLength={2000} />
        <select aria-label="Reminder recurrence" value={recurrence} onChange={event => setRecurrence(event.target.value as Reminder["recurrence"])}>
          <option value="none">Does not repeat</option><option value="daily">Daily</option><option value="weekdays">Weekdays</option><option value="weekly">Weekly</option><option value="monthly">Monthly</option>
        </select>
        <button type="submit" disabled={busy || !title.trim() || !dueAt}>{busy ? "Saving…" : "Add reminder"}</button>
      </form>
      {error && <p className="reminder-error" role="alert">{error}</p>}
      <div className="reminder-list">
        {items.map(item => <article className="reminder-row" key={item.id}>
          <div><b>{item.title}</b><small>{new Date(item.due_at).toLocaleString()} · {item.timezone}</small>{item.notes && <small>{item.notes}</small>}{item.recurrence !== "none" && <small>Repeats: {item.recurrence}</small>}</div>
          <div className="reminder-actions">
            <button type="button" onClick={() => void snooze(item.id, 15)}>Snooze 15m</button>
            <button type="button" onClick={() => void setCompleted(item.id, true)}>Complete</button>
            <button type="button" onClick={() => void remove(item.id)}>Delete</button>
          </div>
        </article>)}
        {!items.length && <div className="empty">No reminders yet.</div>}
      </div>
    </>}
  </section>;
}
