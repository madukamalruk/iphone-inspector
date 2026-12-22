import { useMemo, useState } from "react";
import { AlertOctagon, CheckCircle2, Copy, Download, ExternalLink, FileJson, FolderOpen, GitCompare } from "lucide-react";
import type { BenchmarkStatus, RelativeVerdict, ScanResponse, Severity } from "../types";
import { SeverityBadge, VerdictBadge } from "./Badge";
import { InfoTip } from "./InfoTip";
import { batteryClaimLabel, formatBatteryGap, formatBatteryPercent } from "./batteryEvidence";

interface Props {
  scan: ScanResponse;
  onNavigateTab: (
    tab: "identity" | "battery" | "panic" | "security" | "checklist" | "compare",
  ) => void;
  onExportReport: () => void;
  onExportJson: () => void;
  exporting: boolean;
  exportingJson: boolean;
  lastExportedReport: { filename: string; saved_path: string | null } | null;
  lastExportedJson: { filename: string; saved_path: string | null } | null;
  onOpenReport: (savedPath: string, action?: "open" | "reveal") => void;
  onNotify: (message: string) => void;
}

const SEVERITY_ORDER: Record<Severity, number> = {
  HARD_STOP: 0,
  AVOID: 1,
  CAUTION: 2,
  INFO: 3,
  PASS: 4,
};

function renderBreakableCode(code: string) {
  const parts = code.split("_");
  return parts.map((part, idx) => (
    <span key={`${part}-${idx}`}>
      {part}
      {idx < parts.length - 1 && (
        <>
          _<wbr />
        </>
      )}
    </span>
  ));
}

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

const BENCHMARK_BADGE: Record<BenchmarkStatus, { label: string; cls: string }> = {
  OPTIMUM: { label: "Optimum", cls: "badge-PASS" },
  ACCEPTABLE: { label: "Acceptable", cls: "badge-INFO" },
  BELOW: { label: "Below Target", cls: "badge-CAUTION" },
  AVOID: { label: "Avoid", cls: "badge-AVOID" },
  UNKNOWN: { label: "Unknown", cls: "badge-PENDING" },
};

const RELATIVE_VERDICT_BADGE: Record<RelativeVerdict, { label: string; cls: string }> = {
  ABOVE_OPTIMUM: { label: "Above 2-Yr Optimum", cls: "badge-PASS" },
  MEETS_OPTIMUM: { label: "Meets 2-Yr Optimum", cls: "badge-PASS" },
  BELOW_OPTIMUM: { label: "Below 2-Yr Optimum", cls: "badge-CAUTION" },
  AVOID: { label: "Avoid Target", cls: "badge-AVOID" },
};

export function OverviewTab({
  scan,
  onNavigateTab,
  onExportReport,
  onExportJson,
  exporting,
  exportingJson,
  lastExportedReport,
  lastExportedJson,
  onOpenReport,
  onNotify,
}: Props) {
  const { buyer_score, benchmark, region, battery, analytics_battery, panic, security, snapshot } = scan;
  const [selectedFilter, setSelectedFilter] = useState<"all" | "warnings" | null>(null);

  const ordered = useMemo(
    () => [...buyer_score.findings].sort(
      (a, b) => SEVERITY_ORDER[a.severity] - SEVERITY_ORDER[b.severity],
    ),
    [buyer_score.findings],
  );
  const warnings = ordered.filter((finding) => SEVERITY_ORDER[finding.severity] <= SEVERITY_ORDER.CAUTION);
  const filterMode = selectedFilter ?? (warnings.length ? "warnings" : "all");
  const findings = filterMode === "warnings" ? warnings : ordered;
  const logsRead = analytics_battery?.log_count ?? 0;
  const bmsSeverity = battery?.overall_severity ?? "CAUTION";
  const analyticsSeverity = analytics_battery?.overall_severity ?? "INFO";
  const batterySeverity = SEVERITY_ORDER[bmsSeverity] <= SEVERITY_ORDER[analyticsSeverity]
    ? bmsSeverity
    : analyticsSeverity;
  const aNumberSource = {
    lockdown: "Lockdown",
    inferred: "Inferred",
    manual: "Confirmed",
    missing: "Missing",
  }[region.a_number_source ?? "missing"];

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
        onNotify(`Clipboard blocked - copy manually: ${text}`);
      }
    }
  };

  return (
    <>
      {buyer_score.hard_stop_reasons.length > 0 && (
        <div className="banner banner-hard-stop" role="alert">
          <div>
            <strong className="inline-metrics">
              <AlertOctagon size={16} aria-hidden="true" /> HARD STOP TRIGGERS DETECTED
            </strong>
            <ul className="warning-list">
              {buyer_score.hard_stop_reasons.map((reason) => <li key={reason}>{reason}</li>)}
            </ul>
          </div>
          <VerdictBadge verdict={buyer_score.verdict} />
        </div>
      )}

      <section className="panel overview-brief priority-card">
        <div className="overview-decision">
          <div className="overview-scoreline">
            <h2 className="panel-title">
              Buyer Score
              <InfoTip
                label="Buyer Score info"
                text="Weighted 0-100 score across M1-M4 automatic diagnostics plus 9 manual physical checks (True Tone, Face ID, cameras, live erase). Any HARD STOP forces WALK_AWAY."
              />
            </h2>
            <strong className="readout mono tabular">{buyer_score.score}<small>/100</small></strong>
            <VerdictBadge verdict={buyer_score.verdict} />
          </div>
          <button type="button" className="text-action" onClick={() => onNavigateTab("checklist")}>
            {buyer_score.pending_count > 0
              ? `${buyer_score.pending_count} checklist stages pending`
              : `${buyer_score.completed_count}/${buyer_score.items.length} checklist stages evaluated`}
          </button>
          <button type="button" className="btn btn-sm" onClick={() => onNavigateTab("compare")}>
            <GitCompare size={14} aria-hidden="true" /> Compare Shortlist
          </button>
        </div>

        <div className="overview-modules">
          <button type="button" className="module-readout" onClick={() => onNavigateTab("identity")}>
            <span className="module-label">M1 Region &amp; A-Number</span>
            <SeverityBadge severity={region.overall_severity} />
            <strong className="mono">{region.a_number || "Unknown"} · {region.region_code || "Unknown"}</strong>
            <span className="supporting">
              {aNumberSource} · {region.storage_tier_gb == null ? "Storage unknown" : `${region.storage_tier_gb} GB`}
            </span>
          </button>

          <button type="button" className="module-readout" onClick={() => onNavigateTab("battery")}>
            <span className="module-label">M2 Battery</span>
            <SeverityBadge severity={batterySeverity} />
            <span className="battery-pair">
              <span><small>BMS estimate</small><strong className="mono tabular">{formatBatteryPercent(battery?.effective_real_health_pct)}</strong></span>
              <span><small>{batteryClaimLabel(battery)}</small><strong className="mono tabular">{formatBatteryPercent(battery?.settings_health_pct)}</strong></span>
            </span>
            <span className="supporting tabular">
              Gap {formatBatteryGap(battery?.settings_gap_pct)} · {logsRead ? `${logsRead} analytics logs` : "No analytics logs"}
            </span>
          </button>

          <button type="button" className="module-readout" onClick={() => onNavigateTab("panic")}>
            <span className="module-label">M3 Panic Logs</span>
            <SeverityBadge severity={panic.overall_severity} />
            <strong className="mono tabular">{panic.panic_full_total} panics found</strong>
            <span className="supporting tabular">{panic.panic_30d_count} in the last 30 days</span>
          </button>

          <button type="button" className="module-readout" onClick={() => onNavigateTab("security")}>
            <span className="module-label">M4 Security &amp; MDM</span>
            <SeverityBadge severity={security.overall_severity} />
            <strong className="mono tabular">{security.mdm_count} MDM profiles</strong>
            <span className="supporting">Supervised: {security.is_supervised ? "Yes" : "No"}</span>
          </button>
        </div>
      </section>

      {benchmark && (
        <section className="panel benchmark-card">
          <div className="panel-header">
            <div>
              <h2 className="panel-title">
                <CheckCircle2 size={16} aria-hidden="true" /> {benchmark.profile_name}
                <InfoTip
                  label="2-Year Optimum Benchmark info"
                  text="Compares this used phone against realistic ~2-year used expectations (AU/SG/NZ/UK/EU/JP/KR green, >=85–88% BMS battery, <=450 cycles, <=250 impedance, <=45 C peak temp, 0 disconnects/panics) rather than unfair 100% brand-new specs."
                />
              </h2>
              <p className="supporting" style={{ marginTop: 4 }}>{benchmark.summary}</p>
            </div>
            <div className="toolbar-controls">
              <strong className="mono tabular benchmark-fit-readout">{benchmark.fit_pct}% Fit</strong>
              <span className={`badge ${RELATIVE_VERDICT_BADGE[benchmark.relative_verdict].cls}`}>
                {RELATIVE_VERDICT_BADGE[benchmark.relative_verdict].label}
              </span>
            </div>
          </div>

          <div className="benchmark-bar-track" aria-hidden="true">
            <div
              className={`benchmark-bar-fill benchmark-bar-${benchmark.relative_verdict}`}
              style={{ width: `${Math.max(4, Math.min(100, benchmark.fit_pct))}%` }}
            />
          </div>

          <div className="benchmark-grid">
            {benchmark.metrics.map((metric) => {
              const badge = BENCHMARK_BADGE[metric.status];
              return (
                <div key={metric.id} className="benchmark-metric-row">
                  <div className="benchmark-metric-top">
                    <span className="benchmark-metric-label">{metric.label}</span>
                    <span className={`badge ${badge.cls}`}>{badge.label}</span>
                  </div>
                  <div className="benchmark-metric-vals mono">
                    <strong>{metric.actual_label}</strong>
                    <span className="supporting">Target: {metric.target_label}</span>
                  </div>
                  <div className="supporting">{metric.note}</div>
                </div>
              );
            })}
          </div>
        </section>
      )}

      {snapshot.warnings.length > 0 && (
        <div className="banner banner-caution">
          <div>
            <strong>Scan coverage warnings</strong>
            <ul className="warning-list">
              {snapshot.warnings.map((warning, index) => <li key={`${warning}-${index}`}>{warning}</li>)}
            </ul>
          </div>
        </div>
      )}

      <section className="panel">
        <div className="panel-header">
          <h2 className="panel-title">Diagnostic Findings</h2>
          <div className="filter-pills" role="group" aria-label="Findings Filter">
            <button
              type="button"
              className={`filter-pill ${filterMode === "warnings" ? "active" : ""}`}
              aria-pressed={filterMode === "warnings"}
              onClick={() => setSelectedFilter("warnings")}
            >
              Warnings Only ({warnings.length})
            </button>
            <button
              type="button"
              className={`filter-pill ${filterMode === "all" ? "active" : ""}`}
              aria-pressed={filterMode === "all"}
              onClick={() => setSelectedFilter("all")}
            >
              All ({ordered.length})
            </button>
          </div>
        </div>

        {findings.length === 0 ? (
          <p className="empty-state">
            {filterMode === "warnings" ? "No CAUTION, AVOID, or HARD_STOP findings were recorded." : "No diagnostic findings were returned."}
          </p>
        ) : (
          <div className="table-wrap" tabIndex={0} aria-label="Diagnostic findings table">
            <table className="data-table findings-table">
              <thead>
                <tr>
                  <th scope="col">Severity</th>
                  <th scope="col">Finding</th>
                  <th scope="col">Module &amp; code</th>
                </tr>
              </thead>
              <tbody>
                {findings.map((finding, index) => (
                  <tr key={`${finding.code}-${index}`}>
                    <td><SeverityBadge severity={finding.severity} /></td>
                    <td>
                      <strong>{finding.title}</strong>
                      <div className="supporting">{finding.detail}</div>
                    </td>
                    <td className="finding-reference mono">
                      {finding.module}
                      <br />
                      {renderBreakableCode(finding.code)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <div className="action-strip">
        <div className="action-strip-group">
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
          <a className="btn btn-sm" href={region.check_coverage_url} target="_blank" rel="noreferrer">
            <ExternalLink size={13} /> checkcoverage.apple.com
          </a>
        </div>
        <div className="action-strip-group">
          <button type="button" className="btn btn-sm" onClick={onExportReport} disabled={exporting}>
            <Download size={14} /> {exporting ? "Exporting..." : "Export HTML Report"}
          </button>
          <button type="button" className="btn btn-sm btn-primary" onClick={onExportJson} disabled={exportingJson}>
            <FileJson size={14} /> {exportingJson ? "Exporting JSON..." : "Export AI Audit JSON"}
          </button>
          {lastExportedReport?.saved_path && (
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => onOpenReport(lastExportedReport.saved_path!, "open")}
            >
              <FolderOpen size={13} /> Open HTML
            </button>
          )}
          {lastExportedJson?.saved_path && (
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => onOpenReport(lastExportedJson.saved_path!, "reveal")}
              title={lastExportedJson.saved_path}
            >
              <FolderOpen size={13} /> Reveal JSON
            </button>
          )}
        </div>
      </div>
    </>
  );
}
