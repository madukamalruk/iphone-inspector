import { GitCompare, Trash2 } from "lucide-react";
import type { SessionComparisonEntry } from "../types";
import { VerdictBadge } from "./Badge";

interface Props {
  entries: SessionComparisonEntry[];
  onClearHistory: () => Promise<void>;
}

export function SessionCompareTab({ entries, onClearHistory }: Props) {
  const bestBuyId = entries
    .filter((e) => e.verdict === "BUY")
    .sort((a, b) => b.score - a.score)[0]?.id;

  return (
    <div className="panel">
      <div className="panel-header">
        <h2 className="panel-title">
          <GitCompare size={16} /> Session Phone Comparison ({entries.length})
        </h2>
        {entries.length > 0 && (
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => void onClearHistory()}
          >
            <Trash2 size={13} /> Clear Session History
          </button>
        )}
      </div>

      {entries.length < 2 && (
        <div className="banner banner-info" style={{ marginBottom: 12 }}>
          <div>
            <strong>Shop Counter Comparison Ready:</strong> Scan 2 or more candidate iPhones (or
            switch Demo scenarios) to compare real battery health, cycle count, disconnects,
            operating hours, kernel panics, and buyer score side by side.
          </div>
        </div>
      )}

      {entries.length === 0 ? (
        <p className="brand-sub">No devices recorded in this session yet.</p>
      ) : (
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Model · A-Number</th>
                <th>Region / Storage</th>
                <th>SN Suffix</th>
                <th>Real Battery</th>
                <th>Cycles</th>
                <th>Disconnects</th>
                <th>Op Hours</th>
                <th>Panics</th>
                <th>Supervised</th>
                <th>Score &amp; Verdict</th>
              </tr>
            </thead>
            <tbody>
              {entries.map((entry) => {
                const isBest = entry.id === bestBuyId && entries.length >= 2;
                return (
                  <tr
                    key={entry.id}
                    className={isBest ? "table-row-top" : undefined}
                  >
                    <td>
                      <strong>{entry.product_family}</strong>
                      <div className="brand-sub mono">
                        {entry.a_number || "N/A"} · {entry.source_mode.toUpperCase()}
                      </div>
                    </td>
                    <td className="mono">
                      {entry.region_code || "N/A"}
                      {entry.storage_tier_gb ? ` · ${entry.storage_tier_gb} GB` : ""}
                    </td>
                    <td className="mono">…{entry.serial_suffix || "—"}</td>
                    <td className="tabular mono">
                      {entry.real_battery_pct != null
                        ? `${entry.real_battery_pct.toFixed(1)}%`
                        : "N/A"}
                    </td>
                    <td className="tabular mono">{entry.cycle_count ?? "N/A"}</td>
                    <td className="tabular mono">
                      {entry.cell_disconnect_count ?? "—"}
                    </td>
                    <td className="tabular mono">
                      {entry.total_operating_hours != null
                        ? `${Math.round(entry.total_operating_hours)} h`
                        : "—"}
                    </td>
                    <td className="tabular mono">{entry.panic_full_total}</td>
                    <td>{entry.is_supervised ? "YES" : "No"}</td>
                    <td>
                      <div className="toolbar-controls" style={{ gap: 6 }}>
                        <span className="tabular mono" style={{ fontWeight: 700 }}>
                          {entry.score}/100
                        </span>
                        <VerdictBadge verdict={entry.verdict} />
                        {isBest && <span className="badge badge-PASS">Top Pick</span>}
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
