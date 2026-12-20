import { FolderSearch, GitCompare, ListPlus, Trash2 } from "lucide-react";
import type { SessionComparisonEntry } from "../types";
import { VerdictBadge } from "./Badge";

interface Props {
  mode: "usb" | "demo";
  entries: SessionComparisonEntry[];
  loadingShortlist?: boolean;
  onLoadEntry: (entryId: string) => Promise<void>;
  onLoadDemoShortlist?: () => Promise<void>;
  onClearHistory: () => Promise<void>;
}

const TIER_META: Record<string, { label: string; badge: string }> = {
  TIER_1_BEST: { label: "Tier 1 Best", badge: "badge-PASS" },
  TIER_2_ACCEPTABLE: { label: "Tier 2 Acceptable", badge: "badge-INFO" },
  CAUTION_VERIFY: { label: "Verify", badge: "badge-CAUTION" },
  AVOID: { label: "Avoid", badge: "badge-AVOID" },
};

export function SessionCompareTab({
  mode,
  entries,
  loadingShortlist = false,
  onLoadEntry,
  onLoadDemoShortlist,
  onClearHistory,
}: Props) {
  return (
    <div className="panel">
      <div className="panel-header">
        <h2 className="panel-title">
          <GitCompare size={16} /> Ranked Shop Phone Comparison ({entries.length})
        </h2>
        <div className="toolbar-controls">
          {mode === "demo" && onLoadDemoShortlist && (
            <button
              type="button"
              className="btn btn-primary btn-sm"
              disabled={loadingShortlist}
              onClick={() => void onLoadDemoShortlist()}
            >
              <ListPlus size={13} />{" "}
              {loadingShortlist ? "Loading 5 Phones..." : "Load 5-Phone Demo Shortlist"}
            </button>
          )}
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
      </div>

      <div className="banner banner-info" style={{ marginBottom: 12 }}>
        <div>
          <strong>5-Phone Shop Counter Workflow:</strong> Plug Phone -&gt; Trust -&gt; Scan -&gt;
          Unplug -&gt; Repeat for all candidates. Devices are ranked automatically from{" "}
          <strong>#1 Best</strong> to <strong>Worst</strong>. Click{" "}
          <strong>Inspect Full Report</strong> on the winner to review M1–M5 and physical checks in
          depth.
        </div>
      </div>

      {entries.length === 0 ? (
        <p className="brand-sub">No devices recorded in this session yet.</p>
      ) : (
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Rank</th>
                <th>Model · A-Number</th>
                <th>Region &amp; Tier</th>
                <th>Storage</th>
                <th>Battery / Cycles / Disc</th>
                <th>Panics</th>
                <th>Key Red Flags</th>
                <th>Score &amp; Verdict</th>
                <th>Full Report</th>
              </tr>
            </thead>
            <tbody>
              {entries.map((entry, idx) => {
                const rank = entry.rank ?? idx + 1;
                const isWinner = rank === 1 && entry.verdict === "BUY";
                const tierInfo = entry.region_tier ? TIER_META[entry.region_tier] : undefined;
                const flags = entry.red_flags ?? [];
                return (
                  <tr
                    key={entry.id}
                    className={isWinner ? "table-row-top" : undefined}
                  >
                    <td className="tabular mono">
                      <strong>#{rank}</strong>
                    </td>
                    <td>
                      <strong>{entry.product_family}</strong>
                      <div className="brand-sub mono">
                        {entry.a_number || "N/A"} · …{entry.serial_suffix || "—"} ·{" "}
                        {entry.source_mode.toUpperCase()}
                      </div>
                    </td>
                    <td>
                      <div className="mono">{entry.region_code || "N/A"}</div>
                      {tierInfo && (
                        <span className={`badge ${tierInfo.badge}`}>{tierInfo.label}</span>
                      )}
                    </td>
                    <td className="tabular mono">
                      {entry.storage_tier_gb ? `${entry.storage_tier_gb} GB` : "N/A"}
                    </td>
                    <td className="tabular mono">
                      {entry.real_battery_pct != null
                        ? `${entry.real_battery_pct.toFixed(1)}%`
                        : "N/A"}{" "}
                      · {entry.cycle_count ?? "—"}c · {entry.cell_disconnect_count ?? 0}d
                    </td>
                    <td className="tabular mono">{entry.panic_full_total}</td>
                    <td>
                      {flags.length === 0 ? (
                        <span className="badge badge-PASS">Clean</span>
                      ) : (
                        <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                          {flags.slice(0, 2).map((flag) => (
                            <div key={flag} className="brand-sub">
                              • {flag}
                            </div>
                          ))}
                          {flags.length > 2 && (
                            <div className="brand-sub">+{flags.length - 2} more</div>
                          )}
                        </div>
                      )}
                    </td>
                    <td>
                      <div className="toolbar-controls" style={{ gap: 6 }}>
                        <span className="tabular mono" style={{ fontWeight: 700 }}>
                          {entry.score}/100
                        </span>
                        <VerdictBadge verdict={entry.verdict} />
                        {isWinner && entries.length >= 2 && (
                          <span className="badge badge-PASS">#1 Recommended Pick</span>
                        )}
                      </div>
                    </td>
                    <td>
                      <button
                        type="button"
                        className="btn btn-sm"
                        style={{ whiteSpace: "nowrap" }}
                        onClick={() => void onLoadEntry(entry.id)}
                      >
                        <FolderSearch size={13} /> Inspect Full Report
                      </button>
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
