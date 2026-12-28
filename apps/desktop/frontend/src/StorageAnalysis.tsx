import { useCallback, useEffect, useState } from "react";
import { HardDrive, RefreshCw, Copy } from "lucide-react";

const API = "http://127.0.0.1:8765/api/v1";

type FileInfo = { path: string; size: number; modified_at: number };
type DuplicateGroup = {
  sha256: string;
  size: number;
  copies: number;
  reclaimable_bytes: number;
  files: string[];
};
type StorageReport = {
  scanned_files: number;
  total_bytes: number;
  by_extension: { extension: string; count: number }[];
  largest_files: FileInfo[];
  duplicate_groups: DuplicateGroup[];
  duplicate_file_count: number;
  reclaimable_bytes: number;
  hashed_bytes: number;
  skipped_duplicate_candidates: number;
  read_only: boolean;
};

function formatBytes(value: number): string {
  if (value < 1024) return `${value} B`;
  const units = ["KB", "MB", "GB", "TB"];
  let amount = value / 1024;
  let index = 0;
  while (amount >= 1024 && index < units.length - 1) {
    amount /= 1024;
    index += 1;
  }
  return `${amount.toFixed(1)} ${units[index]}`;
}

export default function StorageAnalysis({ sessionToken }: { sessionToken: string | null }) {
  const [report, setReport] = useState<StorageReport | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    if (!sessionToken) {
      setReport(null);
      setError("Unlock the Security Console to analyze workspace storage.");
      return;
    }
    setLoading(true);
    setError("");
    try {
      const response = await fetch(`${API}/files/analysis`, {
        headers: { "X-Jarvis-Session": sessionToken },
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Storage analysis failed.");
      setReport(data as StorageReport);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Storage analysis failed.");
    } finally {
      setLoading(false);
    }
  }, [sessionToken]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  return (
    <section className="panel" id="storage-analysis">
      <div className="panel-head">
        <div>
          <div className="eyebrow">WORKSPACE INTELLIGENCE</div>
          <h3><HardDrive size={18} style={{ verticalAlign: "middle", marginRight: 8 }} />Storage analysis</h3>
        </div>
        <button className="task-run" type="button" onClick={() => void refresh()} disabled={loading || !sessionToken}>
          <RefreshCw size={14} /> {loading ? "Scanning..." : "Refresh analysis"}
        </button>
      </div>
      {error && <p role="status" className="muted">{error}</p>}
      {report && <>
        <div className="stats-grid">
          <div className="stat"><span>Indexed files</span><strong>{report.scanned_files.toLocaleString()}</strong></div>
          <div className="stat"><span>Workspace size</span><strong>{formatBytes(report.total_bytes)}</strong></div>
          <div className="stat"><span>Exact duplicate groups</span><strong>{report.duplicate_groups.length}</strong></div>
          <div className="stat"><span>Potential duplicate space</span><strong>{formatBytes(report.reclaimable_bytes)}</strong></div>
        </div>
        <div className="storage-columns">
          <div>
            <h4>Largest files</h4>
            {report.largest_files.length ? report.largest_files.map(file => (
              <div className="provider" key={file.path}>
                <span title={file.path}>{file.path}</span><span className="tag">{formatBytes(file.size)}</span>
              </div>
            )) : <p className="muted">No files found in the approved workspace.</p>}
          </div>
          <div>
            <h4>File types</h4>
            {report.by_extension.slice(0, 12).map(item => (
              <div className="provider" key={item.extension}>
                <span>{item.extension}</span><span className="tag">{item.count}</span>
              </div>
            ))}
          </div>
        </div>
        <h4>Exact duplicate candidates</h4>
        {report.duplicate_groups.length ? report.duplicate_groups.map(group => (
          <div className="duplicate-group" key={group.sha256}>
            <div className="provider"><b>{group.copies} identical copies</b><span className="tag">{formatBytes(group.reclaimable_bytes)} reclaimable</span></div>
            {group.files.map(path => <p className="muted duplicate-path" key={path}>{path}</p>)}
          </div>
        )) : <p className="muted">No exact duplicates found within the current scan limits.</p>}
        <p className="muted">Read-only scan · {formatBytes(report.hashed_bytes)} hashed · {report.skipped_duplicate_candidates} candidates skipped by safety limits. No files were changed or deleted.</p>
      </>}
    </section>
  );
}
