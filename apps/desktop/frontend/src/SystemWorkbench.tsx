import { useCallback, useEffect, useState } from "react";

const API = "http://127.0.0.1:8765/api/v1";
type Overview = {
  platform: string; platform_release: string; architecture: string; logical_cpu_count: number;
  cpu_percent: number;
  memory: { total_bytes: number; used_bytes: number; percent: number };
  disk: { mount: string; total_bytes: number; used_bytes: number; free_bytes: number; percent: number };
  uptime_seconds: number;
  top_processes: { pid: number; name: string; status: string; memory_percent: number }[];
};
function bytes(value: number) {
  const units = ["B", "KB", "MB", "GB", "TB"];
  let size = value, index = 0;
  while (size >= 1024 && index < units.length - 1) { size /= 1024; index += 1; }
  return `${size.toFixed(index === 0 ? 0 : 1)} ${units[index]}`;
}
function uptime(seconds: number) {
  const days = Math.floor(seconds / 86400), hours = Math.floor((seconds % 86400) / 3600), minutes = Math.floor((seconds % 3600) / 60);
  return days ? `${days}d ${hours}h ${minutes}m` : `${hours}h ${minutes}m`;
}

export default function SystemWorkbench({ sessionToken }: { sessionToken: string | null }) {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const refresh = useCallback(async () => {
    if (!sessionToken) { setOverview(null); return; }
    setBusy(true); setError("");
    try {
      const response = await fetch(`${API}/system/overview`, { headers: { "X-Jarvis-Session": sessionToken } });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "System diagnostics are unavailable.");
      setOverview(data as Overview);
    } catch (err) { setError(err instanceof Error ? err.message : "System diagnostics failed."); }
    finally { setBusy(false); }
  }, [sessionToken]);
  useEffect(() => { void refresh(); }, [refresh]);

  return <section className="panel system-workbench" id="system-workbench">
    <div className="panel-head">
      <div><div className="eyebrow">LOCAL SYSTEM DIAGNOSTICS</div><h3>System monitor</h3></div>
      <button type="button" className="task-run" disabled={!sessionToken || busy} onClick={() => void refresh()}>{busy ? "Refreshing…" : "Refresh"}</button>
    </div>
    {!sessionToken ? <div className="empty">Unlock the Security Console to view local system metrics.</div> : <>
      {error && <p className="research-error" role="alert">{error}</p>}
      {overview && <>
        <div className="system-platform">{overview.platform} {overview.platform_release} · {overview.architecture} · {overview.logical_cpu_count} logical CPUs · uptime {uptime(overview.uptime_seconds)}</div>
        <div className="system-metrics">
          <div><b>{overview.cpu_percent}%</b><span>CPU utilization</span></div>
          <div><b>{overview.memory.percent}%</b><span>Memory · {bytes(overview.memory.used_bytes)} / {bytes(overview.memory.total_bytes)}</span></div>
          <div><b>{overview.disk.percent}%</b><span>Disk · {bytes(overview.disk.free_bytes)} free</span></div>
        </div>
        <div className="system-processes">
          <b>Top processes by memory</b>
          <div className="data-table-wrap"><table><thead><tr><th>Process</th><th>PID</th><th>Status</th><th>Memory</th></tr></thead>
            <tbody>{overview.top_processes.map(process => <tr key={process.pid}><td>{process.name}</td><td>{process.pid}</td><td>{process.status}</td><td>{process.memory_percent.toFixed(1)}%</td></tr>)}</tbody>
          </table></div>
        </div>
        <small className="research-hint">Read-only snapshot. JARVIS does not expose command lines, environment variables, or process termination controls here.</small>
      </>}
    </>}
  </section>;
}
