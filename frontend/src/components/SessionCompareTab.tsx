import { useState } from "react";
import { Download, ExternalLink, FolderOpen, FolderSearch, GitCompare, ListPlus, Trash2, Usb } from "lucide-react";
import type { SessionComparisonEntry } from "../types";
import { VerdictBadge } from "./Badge";
import { InfoTip } from "./InfoTip";
import { formatBatteryGap, formatBatteryPercent } from "./batteryEvidence";

interface Props {
  mode: "usb" | "demo";
  entries: SessionComparisonEntry[];
  loadingShortlist?: boolean;
  scanningUsb?: boolean;
  hasActiveScan?: boolean;
  exportingWhole?: boolean;
  lastWholeReport?: {
    html_filename: string;
    html_saved_path: string | null;
    json_filename: string;
    json_saved_path: string | null;
  } | null;
  onScanUsbNow?: () => void;
  onExportWholeReport?: () => void;
  onOpenReport?: (savedPath: string, action?: "open" | "reveal") => void;
  onLoadEntry: (entryId: string) => Promise<void>;
  onLoadDemoShortlist?: () => Promise<void>;
  onClearHistory: () => Promise<void>;
}

const TIER_META: Record<string, { label: string; badge: string }> = {
  TIER_1_BEST: { label: "Tier 1 Best", badge: "badge-PASS" },
  TIER_2_ACCEPTABLE: { label: "Tier 2 Acceptable", badge: "badge-INFO" },
  CAUTION_VERIFY: { label: "Verify", badge: "badge-CAUTION" },
  AVOID: { label: "Avoid Region", badge: "badge-AVOID" },
};

function serialLabel(entry: SessionComparisonEntry): string {
  return entry.serial_suffix ? `SN ••••${entry.serial_suffix}` : "Serial unavailable";
}

export function SessionCompareTab({
  mode,
  entries,
  loadingShortlist = false,
  scanningUsb = false,
  hasActiveScan = false,
  exportingWhole = false,
  lastWholeReport = null,
  onScanUsbNow,
  onExportWholeReport,
  onOpenReport,
  onLoadEntry,
  onLoadDemoShortlist,
  onClearHistory,
}: Props) {
  const [openingId, setOpeningId] = useState<string | null>(null);
  const [clearing, setClearing] = useState(false);
  // API order already incorporates verdict, score, optimum benchmark fit, and wear tie-breakers.
  const candidates = entries.filter((entry) => entry.source_mode === mode);
  const leader = candidates[0];
  const runnerUp = candidates[1];
  const hasWinner = leader?.verdict === "BUY";
  const busy = openingId !== null || loadingShortlist || clearing || scanningUsb;

  async function inspect(entryId: string) {
    setOpeningId(entryId);
    try {
      await onLoadEntry(entryId);
    } finally {
      setOpeningId(null);
    }
  }

  async function clear() {
    setClearing(true);
    try {
      await onClearHistory();
    } finally {
      setClearing(false);
    }
  }

  function reportButton(entry: SessionComparisonEntry, primary = false) {
    return (
      <button
        type="button"
        className={`btn btn-sm${primary ? " btn-primary" : ""}`}
        disabled={busy}
        onClick={() => void inspect(entry.id)}
      >
        <FolderSearch size={14} aria-hidden="true" />
        {openingId === entry.id ? "Opening…" : "Inspect Full Report"}
      </button>
    );
  }

  return (
    <section className="panel compare-panel">
      <div className="panel-header">
        <h2 className="panel-title">
          <GitCompare size={17} aria-hidden="true" />
          {mode === "usb" ? "USB shortlist" : "Demo shortlist"} ({candidates.length})
          <InfoTip
            label="Shortlist ranking info"
            text="Ranks any batch (2, 3, 5, 8+ phones) per mode by Verdict, Score, 2-Year Optimum Fit %, Region Tier, Panics, Battery %, Cycles, Disconnects, and Cell Impedance."
          />
        </h2>
        <div className="toolbar-controls">
          {mode === "usb" && onScanUsbNow && (
            <button
              type="button"
              className="btn btn-primary btn-sm"
              disabled={busy}
              onClick={onScanUsbNow}
            >
              <Usb size={14} aria-hidden="true" />
              {scanningUsb ? "Scanning USB..." : "Scan Connected USB Phone"}
            </button>
          )}
          {mode === "demo" && onLoadDemoShortlist && (
            <button
              type="button"
              className="btn btn-sm"
              disabled={busy}
              onClick={() => void onLoadDemoShortlist()}
            >
              <ListPlus size={14} aria-hidden="true" />
              {loadingShortlist ? "Loading 5 Phones..." : "Load 5-Phone Demo Shortlist"}
            </button>
          )}
          {entries.length > 0 && (
            <button
              type="button"
              className="btn btn-sm"
              disabled={busy}
              title="Clear all USB and Demo session entries"
              onClick={() => void clear()}
            >
              <Trash2 size={14} aria-hidden="true" /> Clear Session History
            </button>
          )}
        </div>
      </div>

      <div className="banner banner-info" style={{ marginBottom: 12 }}>
        <div>
          <strong>Shop Triage Workflow (Any Batch Size):</strong> Plug in &amp; Scan each shop unit sequentially (2, 3, 5, 8+ phones) → pick #1 with the best 2-Yr Optimum Fit &amp; lowest internal wear → click <em>Inspect Full Report</em> to finish manual M5 checks (True Tone, Auto-Brightness, Camera Control, Action Button, Manual Analytics &amp; VPN).
        </div>
      </div>

      {!leader ? (
        <p className="empty-state">
          {mode === "usb"
            ? "Connect and trust an iPhone, then select Scan to add it to the shortlist."
            : "Scan a demo phone or load the five-phone demo shortlist."}
        </p>
      ) : (
        <>
          <div className={`compare-lead${hasWinner ? " compare-lead-buy" : ""}`}>
            <div>
              <div className="compare-lead-heading">
                <h3>{hasWinner ? "#1 to inspect" : "No BUY candidate"}</h3>
                <VerdictBadge verdict={leader.verdict} />
              </div>
              <p>
                {hasWinner ? "" : "Highest-ranked: "}
                <strong>{leader.product_family}</strong> · <span className="mono">{serialLabel(leader)}</span>
              </p>
              <p className="supporting">
                {hasWinner
                  ? "Open the report and review the remaining checklist before purchase."
                  : "Review the findings before shortlisting this phone."}
              </p>
            </div>
            <dl className="compare-lead-metrics">
              <div>
                <dt>Buyer score</dt>
                <dd>{leader.score}/100</dd>
                {runnerUp && (
                  <dd className="supporting">
                    {leader.score > runnerUp.score ? "+" : leader.score < runnerUp.score ? "−" : ""}
                    {Math.abs(leader.score - runnerUp.score)} pts vs #2
                  </dd>
                )}
              </div>
              <div>
                <dt>Optimum Fit</dt>
                <dd>{leader.benchmark_fit_pct != null ? `${leader.benchmark_fit_pct}%` : "—"}</dd>
              </div>
              <div>
                <dt>BMS estimate</dt>
                <dd>{formatBatteryPercent(leader.real_battery_pct)}</dd>
              </div>
              <div>
                <dt>Panics found</dt>
                <dd>{leader.panic_full_total}</dd>
              </div>
            </dl>
            {reportButton(leader, hasWinner)}
          </div>

          <p className="compare-scroll-hint supporting">Scroll the comparison sideways for battery and report details.</p>
          <div className="table-wrap compare-table-wrap" tabIndex={0} aria-label="Ranked phone comparison">
            <table className="data-table compare-table">
              <thead>
                <tr>
                  <th scope="col">Rank &amp; phone</th>
                  <th scope="col">Verdict &amp; flags</th>
                  <th scope="col">Region &amp; storage</th>
                  <th scope="col" className="numeric-cell">BMS estimate</th>
                  <th scope="col" className="numeric-cell">Panics</th>
                  <th scope="col">Report</th>
                </tr>
              </thead>
              <tbody>
                {candidates.map((entry, index) => {
                  const isLeader = index === 0;
                  const tier = entry.region_tier ? TIER_META[entry.region_tier] : undefined;
                  const flags = entry.red_flags ?? [];
                  const healthDelta =
                    entry.real_battery_pct != null && leader.real_battery_pct != null
                      ? entry.real_battery_pct - leader.real_battery_pct
                      : null;
                  const panicDelta = entry.panic_full_total - leader.panic_full_total;

                  return (
                    <tr key={entry.id} className={isLeader ? "compare-leader-row" : undefined}>
                      <th scope="row">
                        <div className="compare-phone">
                          <span className="rank-label tabular">#{index + 1}</span>
                          <div>
                            <strong>{entry.product_family}</strong>
                            <div className="supporting mono">{serialLabel(entry)}</div>
                          </div>
                        </div>
                      </th>
                      <td>
                        <div className="inline-metrics">
                          <VerdictBadge verdict={entry.verdict} />
                          <strong className="mono tabular">{entry.score}/100</strong>
                          {entry.benchmark_fit_pct != null && (
                            <span className="badge badge-INFO tabular">{entry.benchmark_fit_pct}% Fit</span>
                          )}
                          {entry.is_supervised && <span className="badge badge-HARD_STOP">Supervised</span>}
                        </div>
                        {flags.length > 0 ? (
                          <div className="compare-flags">
                            <p>{flags[0]}</p>
                            {flags.length > 1 && (
                              <details>
                                <summary>+{flags.length - 1} more</summary>
                                <ul>{flags.slice(1).map((flag) => <li key={flag}>{flag}</li>)}</ul>
                              </details>
                            )}
                          </div>
                        ) : (
                          <div className="supporting">No flags reported</div>
                        )}
                      </td>
                      <td>
                        <div className="mono">{entry.a_number || "Unknown"} · {entry.region_code || "Unknown"}</div>
                        <div className="inline-metrics">
                          {tier && <span className={`badge ${tier.badge}`}>{tier.label}</span>}
                          <span className="supporting tabular">
                            {entry.storage_tier_gb == null ? "Storage unknown" : `${entry.storage_tier_gb} GB`}
                          </span>
                        </div>
                      </td>
                      <td className="numeric-cell">
                        <strong className="mono tabular">{formatBatteryPercent(entry.real_battery_pct)}</strong>
                        {isLeader || healthDelta == null ? null : (
                          <span className="table-delta mono">{formatBatteryGap(Number(healthDelta.toFixed(1)))} vs #1</span>
                        )}
                        <div className="supporting tabular">
                          {entry.cycle_count == null ? "Cycles unknown" : `${entry.cycle_count} cycles`}
                          {entry.weighted_ra != null ? ` · Ra ${entry.weighted_ra}` : ""}
                        </div>
                        {entry.analytics_max_capacity_pct != null && (
                          <div className="supporting tabular">
                            Analytics: {entry.analytics_max_capacity_pct}%
                            {entry.analytics_cycle_count != null ? ` (${entry.analytics_cycle_count}c)` : ""}
                          </div>
                        )}
                        <div className={entry.cell_disconnect_count ? "compare-issue tabular" : "supporting tabular"}>
                          {entry.cell_disconnect_count == null
                            ? "Disconnects unknown"
                            : `${entry.cell_disconnect_count} disconnects`}
                        </div>
                      </td>
                      <td className="numeric-cell">
                        <strong className="mono tabular">{entry.panic_full_total}</strong>
                        {!isLeader && panicDelta !== 0 && (
                          <span className="table-delta mono">{panicDelta > 0 ? "+" : ""}{panicDelta} vs #1</span>
                        )}
                      </td>
                      <td>{reportButton(entry)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      )}

      <div className="whole-export-panel">
        <div className="panel-header" style={{ marginBottom: 0 }}>
          <div>
            <h3 className="panel-title">
              Final Step — Export Whole AI Cross-Audit Report
              <InfoTip
                label="Whole report export info"
                text="Exports BOTH a standalone Whole HTML report and a complete AI JSON bundle containing the entire ranked batch shortlist, 2-year optimum comparison, extended Analytics logs, 3uTools/iMazing imports, Charge Test, and an AI cross-verification prompt."
              />
            </h3>
            <p className="supporting" style={{ marginTop: 4 }}>
              Upload the saved HTML/JSON along with your 3uTools &amp; iMazing screenshots into any AI chat to detect single-tool spoofing and confirm your #1 pick.
            </p>
          </div>
          <div className="toolbar-controls">
            {onExportWholeReport && (
              <button
                type="button"
                className="btn btn-primary"
                disabled={!hasActiveScan || exportingWhole}
                onClick={onExportWholeReport}
              >
                <Download size={14} aria-hidden="true" />
                {exportingWhole ? "Exporting Whole Report..." : "Export Whole Report (HTML + AI JSON)"}
              </button>
            )}
            {lastWholeReport?.html_saved_path && onOpenReport && (
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => onOpenReport(lastWholeReport.html_saved_path!, "open")}
              >
                <ExternalLink size={13} /> Open Whole HTML
              </button>
            )}
            {lastWholeReport?.json_saved_path && onOpenReport && (
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => onOpenReport(lastWholeReport.json_saved_path!, "reveal")}
              >
                <FolderOpen size={13} /> Reveal Whole JSON
              </button>
            )}
          </div>
        </div>
        {(lastWholeReport?.html_saved_path || lastWholeReport?.json_saved_path) && (
          <div className="banner banner-info">
            <div>
              {lastWholeReport.html_saved_path && (
                <div>
                  <strong>Whole HTML:</strong>{" "}
                  <span className="mono">{lastWholeReport.html_saved_path}</span>
                </div>
              )}
              {lastWholeReport.json_saved_path && (
                <div>
                  <strong>Whole AI JSON:</strong>{" "}
                  <span className="mono">{lastWholeReport.json_saved_path}</span>
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
