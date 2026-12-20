import { useMemo, useState } from "react";
import { AlertOctagon, Copy, Download, ExternalLink, FolderOpen } from "lucide-react";
import type { ScanResponse, Severity } from "../types";
import { SeverityBadge, VerdictBadge } from "./Badge";

interface Props {
  scan: ScanResponse;
  onNavigateTab: (
    tab: "identity" | "battery" | "panic" | "security" | "checklist" | "compare",
  ) => void;
  onExportReport: () => void;
  exporting: boolean;
  lastExportedReport: { filename: string; saved_path: string | null } | null;
  onOpenReport: (savedPath: string) => void;
  onNotify: (message: string) => void;
}

const SEVERITY_ORDER: Record<Severity, number> = {
  HARD_STOP: 0,
  AVOID: 1,
  CAUTION: 2,
  INFO: 3,
  PASS: 4,
};

function copyFallback(text: string): boolean {
  const textarea = document.createElement("textarea");
  textarea.value = text;
  textarea.setAttribute("readonly", "");
  textarea.style.position = "fixed";
  textarea.style.opacity = "0";
  document.body.appendChild(textarea);
  textarea.select();
  let ok = false;
  try {
    ok = document.execCommand("copy");
  } catch {
    ok = false;
  }
  textarea.remove();
  return ok;
}

export function OverviewTab({
  scan,
  onNavigateTab,
  onExportReport,
  exporting,
  lastExportedReport,
  onOpenReport,
  onNotify,
}: Props) {
  const { buyer_score, region, battery, analytics_battery, panic, security, snapshot } = scan;
  const [filterMode, setFilterMode] = useState<"all" | "warnings">("all");

  const sortedFindings = useMemo(() => {
    const ordered = [...buyer_score.findings].sort(
      (a, b) => SEVERITY_ORDER[a.severity] - SEVERITY_ORDER[b.severity],
    );
    if (filterMode === "warnings") {
      return ordered.filter(
        (f) => f.severity === "HARD_STOP" || f.severity === "AVOID" || f.severity === "CAUTION",
      );
    }
    return ordered;
  }, [buyer_score.findings, filterMode]);

  const warningCount = useMemo(
    () =>
      buyer_score.findings.filter(
        (f) => f.severity === "HARD_STOP" || f.severity === "AVOID" || f.severity === "CAUTION",
      ).length,
    [buyer_score.findings],
  );

  const handleCopy = async (label: string, text: string) => {
    if (!text) {
      onNotify(`${label} unavailable`);
      return;
    }
    try {
      await navigator.clipboard.writeText(text);
      onNotify(`Copied ${label}`);
    } catch {
      if (copyFallback(text)) {
        onNotify(`Copied ${label}`);
      } else {
        onNotify(`Clipboard blocked — copy manually: ${text}`);
      }
    }
  };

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
            {buyer_score.completed_count}/13 stages evaluated · {warningCount} warning(s)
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
          <div className="brand-sub">
            {region.storage_tier_gb ? `${region.storage_tier_gb} GB · ` : ""}
            {region.sim_hardware}
          </div>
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
              ? ` · Gap ${battery.settings_gap_pct >= 0 ? "+" : ""}${battery.settings_gap_pct.toFixed(1)} pp`
              : ""}
            {analytics_battery && analytics_battery.log_count > 0
              ? ` · ${analytics_battery.log_count} analytics log(s)`
              : ""}
            {battery?.cell_disconnect_count != null && battery.cell_disconnect_count > 0
              ? ` · ${battery.cell_disconnect_count} disconnect(s)`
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

      <div className="action-strip">
        <div className="action-strip-group">
          <span className="kv-label">Quick Shop Actions:</span>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => void handleCopy("Serial Number", snapshot.identity.serial_number)}
          >
            <Copy size={13} /> Copy Serial
          </button>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() =>
              void handleCopy(`TRCSL SMS (${region.trcsl_sms_number})`, region.trcsl_sms_text)
            }
          >
            <Copy size={13} /> Copy TRCSL 1909 SMS
          </button>
          <a
            className="btn btn-sm"
            href={region.check_coverage_url}
            target="_blank"
            rel="noreferrer"
          >
            <ExternalLink size={13} /> checkcoverage.apple.com
          </a>
        </div>

        <div className="action-strip-group">
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={onExportReport}
            disabled={exporting}
          >
            <Download size={14} /> {exporting ? "Exporting..." : "Export HTML Report"}
          </button>
          {lastExportedReport?.saved_path && (
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => onOpenReport(lastExportedReport.saved_path!)}
            >
              <FolderOpen size={13} /> Open Saved Report
            </button>
          )}
        </div>
      </div>

      <div className="panel">
        <div className="panel-header">
          <h2 className="panel-title">
            All Diagnostic Findings ({sortedFindings.length}
            {filterMode === "warnings" ? ` of ${buyer_score.findings.length}` : ""})
          </h2>
          <div className="filter-pills" role="group" aria-label="Findings Filter">
            <button
              type="button"
              className={`filter-pill ${filterMode === "all" ? "active" : ""}`}
              onClick={() => setFilterMode("all")}
            >
              All ({buyer_score.findings.length})
            </button>
            <button
              type="button"
              className={`filter-pill ${filterMode === "warnings" ? "active" : ""}`}
              onClick={() => setFilterMode("warnings")}
            >
              Warnings Only ({warningCount})
            </button>
          </div>
        </div>

        {sortedFindings.length === 0 ? (
          <div className="banner banner-info">
            No CAUTION, AVOID, or HARD STOP findings detected — all active automated stages passed.
          </div>
        ) : (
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
                {sortedFindings.map((finding, idx) => (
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
        )}
      </div>
    </>
  );
}
