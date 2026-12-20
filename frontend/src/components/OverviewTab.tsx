import { AlertOctagon, Download } from "lucide-react";
import type { ScanResponse } from "../types";
import { SeverityBadge, VerdictBadge } from "./Badge";

interface Props {
  scan: ScanResponse;
  onNavigateTab: (tab: "identity" | "battery" | "panic" | "security" | "checklist") => void;
  onExportReport: () => void;
  exporting: boolean;
}

export function OverviewTab({
  scan,
  onNavigateTab,
  onExportReport,
  exporting,
}: Props) {
  const { buyer_score, region, battery, panic, security } = scan;

  return (
    <>
      {buyer_score.hard_stop_reasons.length > 0 && (
        <div className="banner banner-hard-stop" role="alert">
          <div>
            <strong style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
              <AlertOctagon size={16} /> HARD STOP TRIGGERS DETECTED
            </strong>
            <ul style={{ margin: "6px 0 0 18px", padding: 0 }}>
              {buyer_score.hard_stop_reasons.map((reason) => (
                <li key={reason}>{reason}</li>
              ))}
            </ul>
          </div>
          <VerdictBadge verdict={buyer_score.verdict} />
        </div>
      )}

      <div className="stats-grid">
        <div className="stat-tile">
          <div className="stat-tile-head">
            <span>Buyer Score</span>
            <VerdictBadge verdict={buyer_score.verdict} />
          </div>
          <div className="stat-value tabular">
            {buyer_score.score} <span style={{ fontSize: 13, fontWeight: 500 }}>/ 100</span>
          </div>
          <div className="brand-sub">
            {buyer_score.completed_count}/13 stages evaluated
          </div>
        </div>

        <button
          type="button"
          className="stat-tile"
          style={{ textAlign: "left", cursor: "pointer" }}
          onClick={() => onNavigateTab("identity")}
        >
          <div className="stat-tile-head">
            <span>M1 Region &amp; A-Number</span>
            <SeverityBadge severity={region.overall_severity} />
          </div>
          <div className="stat-value mono">
            {region.a_number || "N/A"} · {region.region_code || "N/A"}
          </div>
          <div className="brand-sub">{region.sim_hardware}</div>
        </button>

        <button
          type="button"
          className="stat-tile"
          style={{ textAlign: "left", cursor: "pointer" }}
          onClick={() => onNavigateTab("battery")}
        >
          <div className="stat-tile-head">
            <span>M2 Raw Battery</span>
            <SeverityBadge severity={battery?.overall_severity ?? "CAUTION"} />
          </div>
          <div className="stat-value tabular">
            {battery?.effective_real_health_pct != null
              ? `${battery.effective_real_health_pct.toFixed(1)}%`
              : "N/A"}
          </div>
          <div className="brand-sub tabular">
            {battery?.cycle_count ?? "N/A"} cycles
            {battery?.settings_gap_pct != null
              ? ` · Settings gap ${battery.settings_gap_pct >= 0 ? "+" : ""}${battery.settings_gap_pct.toFixed(1)} pp`
              : ""}
          </div>
        </button>

        <button
          type="button"
          className="stat-tile"
          style={{ textAlign: "left", cursor: "pointer" }}
          onClick={() => onNavigateTab("panic")}
        >
          <div className="stat-tile-head">
            <span>M3 Panic &amp; M4 Security</span>
            <SeverityBadge
              severity={
                security.overall_severity === "HARD_STOP"
                  ? "HARD_STOP"
                  : panic.overall_severity
              }
            />
          </div>
          <div className="stat-value tabular">
            {panic.panic_full_total} panics · {security.profile_count} profiles
          </div>
          <div className="brand-sub">
            Panic verdict: {panic.verdict_label} · Supervised:{" "}
            {security.is_supervised ? "YES" : "No"}
          </div>
        </button>
      </div>

      <div className="panel">
        <div className="panel-header">
          <h2 className="panel-title">All Diagnostic Findings ({buyer_score.findings.length})</h2>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={onExportReport}
            disabled={exporting}
          >
            <Download size={14} /> {exporting ? "Exporting..." : "Export HTML Report"}
          </button>
        </div>

        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Module</th>
                <th>Severity</th>
                <th>Code</th>
                <th>Summary</th>
              </tr>
            </thead>
            <tbody>
              {buyer_score.findings.map((finding, idx) => (
                <tr key={`${finding.code}-${idx}`}>
                  <td className="mono">{finding.module}</td>
                  <td>
                    <SeverityBadge severity={finding.severity} />
                  </td>
                  <td className="mono">{finding.code}</td>
                  <td>
                    <strong>{finding.title}</strong>
                    <div className="brand-sub">{finding.detail}</div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}
