import { useState } from "react";
import { FileWarning, Lock } from "lucide-react";
import type { PanicAssessment } from "../types";
import { SeverityBadge } from "./Badge";

export function PanicTab({ panic }: { panic: PanicAssessment }) {
  const [expandedFile, setExpandedFile] = useState<string | null>(null);

  return (
    <>
      <div className="panel">
        <div className="panel-header">
          <h2 className="panel-title">
            <FileWarning size={16} /> M3 Kernel Panic &amp; Reset Log Decoder
          </h2>
          <div className="toolbar-controls">
            <span className="badge badge-PASS">
              <Lock size={11} /> erase=False Read-Only
            </span>
            <SeverityBadge severity={panic.overall_severity} />
          </div>
        </div>

        <div className="stats-grid">
          <div className="stat-tile">
            <div className="stat-tile-head">Panic Verdict</div>
            <div className="stat-value">{panic.verdict_label}</div>
          </div>
          <div className="stat-tile">
            <div className="stat-tile-head">Total panic-full</div>
            <div className="stat-value tabular">{panic.panic_full_total}</div>
          </div>
          <div className="stat-tile">
            <div className="stat-tile-head">7d / 30d / 90d</div>
            <div className="stat-value tabular mono">
              {panic.panic_7d_count} / {panic.panic_30d_count} / {panic.panic_90d_count}
            </div>
          </div>
          <div className="stat-tile">
            <div className="stat-tile-head">Reset / Jetsam</div>
            <div className="stat-value tabular mono">
              {panic.reset_counter_count} / {panic.jetsam_count}
            </div>
          </div>
        </div>
      </div>

      <div className="panel">
        <h3 className="panel-title" style={{ marginBottom: 10 }}>
          Decoded Crash Logs ({panic.parsed_logs.length})
        </h3>
        {panic.parsed_logs.length === 0 ? (
          <div className="banner banner-info">
            No panic-full, ResetCounter, or Jetsam logs present on this device.
          </div>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Filename</th>
                  <th>Type</th>
                  <th>Severity</th>
                  <th>Decoded Hardware Signatures</th>
                  <th>Excerpt</th>
                </tr>
              </thead>
              <tbody>
                {panic.parsed_logs.map((log) => {
                  const isOpen = expandedFile === log.filename;
                  return (
                    <tr key={log.filename}>
                      <td className="mono">{log.filename}</td>
                      <td className="mono">{log.log_type}</td>
                      <td>
                        <SeverityBadge severity={log.severity} />
                      </td>
                      <td>
                        {log.matched_signatures.length > 0
                          ? log.matched_signatures.map((sig) => (
                              <div key={sig.id} style={{ marginBottom: 4 }}>
                                <strong>{sig.name}</strong> ({sig.subsystem})
                                <div className="brand-sub">{sig.buyer_action}</div>
                              </div>
                            ))
                          : "No panic signature match"}
                      </td>
                      <td>
                        <button
                          type="button"
                          className="btn btn-sm"
                          onClick={() =>
                            setExpandedFile(isOpen ? null : log.filename)
                          }
                        >
                          {isOpen ? "Hide Excerpt" : "View Excerpt"}
                        </button>
                        {isOpen && log.excerpt && (
                          <pre className="code-block">{log.excerpt}</pre>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </>
  );
}
