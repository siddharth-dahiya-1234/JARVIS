import { useEffect, useState } from "react";

const API = "http://127.0.0.1:8765/api/v1";
type WorkspaceFile = { path: string; name: string; suffix: string; size: number };
type NumericColumn = { name: string; kind: "numeric"; non_empty: number; missing: number; numeric_count: number; min: number; max: number; mean: number };
type CategoricalColumn = { name: string; kind: "categorical"; non_empty: number; missing: number; unique: number; top_values: { value: string; count: number }[] };
type Analysis = { path: string; row_count: number; column_count: number; truncated: boolean; columns: (NumericColumn | CategoricalColumn)[]; preview: Record<string, string>[]; read_only: boolean };
type Props = { sessionToken: string | null };

function formatBytes(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export default function DataWorkbench({ sessionToken }: Props) {
  const [files, setFiles] = useState<WorkspaceFile[]>([]);
  const [selected, setSelected] = useState("");
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    async function load() {
      if (!sessionToken) { setFiles([]); setSelected(""); setAnalysis(null); return; }
      try {
        const response = await fetch(`${API}/files`, { headers: { "X-Jarvis-Session": sessionToken } });
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail || "Could not list workspace files.");
        const csvFiles = (data.files as WorkspaceFile[]).filter(file => file.suffix.toLowerCase() === ".csv");
        if (active) {
          setFiles(csvFiles);
          setSelected(current => current && csvFiles.some(file => file.path === current) ? current : csvFiles[0]?.path || "");
          setError("");
        }
      } catch (err) {
        if (active) setError(err instanceof Error ? err.message : "Workspace is unavailable.");
      }
    }
    void load();
    return () => { active = false; };
  }, [sessionToken]);

  async function analyze() {
    if (!sessionToken || !selected || busy) return;
    setBusy(true); setError(""); setAnalysis(null);
    try {
      const response = await fetch(`${API}/files/analyze-csv`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Jarvis-Session": sessionToken },
        body: JSON.stringify({ path: selected, max_rows: 5000 }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "CSV analysis failed.");
      setAnalysis(data as Analysis);
    } catch (err) {
      setError(err instanceof Error ? err.message : "CSV analysis failed.");
    } finally { setBusy(false); }
  }

  return <section className="panel data-workbench" id="data-workbench">
    <div className="panel-head">
      <div><div className="eyebrow">LOCAL DATA ANALYSIS</div><h3>Data workbench</h3></div>
      <span className="tag ready">READ ONLY</span>
    </div>
    <p className="data-description">Analyze CSV files inside the configured JARVIS workspace. JARVIS infers column types, missing values, numeric ranges and frequent categories without executing spreadsheet formulas or changing your source file.</p>
    {!sessionToken ? <div className="empty">Unlock the Security Console to access workspace data.</div> : <>
      <div className="data-controls">
        <select aria-label="Select workspace CSV" value={selected} onChange={event => { setSelected(event.target.value); setAnalysis(null); }}>
          <option value="">Select a CSV file</option>
          {files.map(file => <option key={file.path} value={file.path}>{file.path} · {formatBytes(file.size)}</option>)}
        </select>
        <button type="button" disabled={!selected || busy} onClick={() => void analyze()}>{busy ? "Analyzing…" : "Analyze CSV"}</button>
      </div>
      {files.length === 0 && <small className="research-hint">No CSV files found in the workspace. Add a CSV to the configured workspace folder and refresh the panel.</small>}
      {error && <p className="research-error" role="alert">{error}</p>}
      {analysis && <>
        <div className="data-summary">
          <div><b>{analysis.row_count.toLocaleString()}</b><span>Rows scanned</span></div>
          <div><b>{analysis.column_count}</b><span>Columns</span></div>
          <div><b>{analysis.columns.filter(column => column.kind === "numeric").length}</b><span>Numeric fields</span></div>
          <div><b>{analysis.columns.reduce((total, column) => total + column.missing, 0).toLocaleString()}</b><span>Missing cells</span></div>
        </div>
        {analysis.truncated && <p className="data-warning">The file exceeds the 5,000-row analysis cap. Results summarize the first 5,000 data rows.</p>}
        <div className="data-columns">
          {analysis.columns.map(column => <article className="data-column" key={column.name}>
            <div className="data-column-head"><b>{column.name}</b><span>{column.kind}</span></div>
            <small>{column.non_empty.toLocaleString()} populated · {column.missing.toLocaleString()} missing</small>
            {column.kind === "numeric" ? <div className="data-stats">
              <span>Min <b>{column.min.toLocaleString(undefined, { maximumFractionDigits: 3 })}</b></span>
              <span>Mean <b>{column.mean.toLocaleString(undefined, { maximumFractionDigits: 3 })}</b></span>
              <span>Max <b>{column.max.toLocaleString(undefined, { maximumFractionDigits: 3 })}</b></span>
            </div> : <div className="data-categories">
              <span>{column.unique} unique values</span>
              {column.top_values.slice(0, 5).map(item => <span key={item.value}>{item.value || "(blank)"} <b>{item.count}</b></span>)}
            </div>}
          </article>)}
        </div>
        {analysis.preview.length > 0 && <div className="data-preview">
          <b>Sample rows</b>
          <div className="data-table-wrap"><table><thead><tr>{analysis.columns.map(column => <th key={column.name}>{column.name}</th>)}</tr></thead>
            <tbody>{analysis.preview.map((row, index) => <tr key={index}>{analysis.columns.map(column => <td key={column.name}>{row[column.name] || "—"}</td>)}</tr>)}</tbody>
          </table></div>
        </div>}
      </>}
    </>}
  </section>;
}
