import { useState } from "react";
import { Activity, FileWarning, Lock } from "lucide-react";
import type {
  AnalyticsBatteryAssessment,
  PanicAssessment,
  RawCrashLog,
} from "../types";
import { SeverityBadge } from "./Badge";
import { InfoTip } from "./InfoTip";

interface Props {
  panic: PanicAssessment;
  analyticsLogs?: RawCrashLog[];
  analyticsBattery?: AnalyticsBatteryAssessment | null;
}

export function PanicTab({ panic, analyticsLogs = [], analyticsBattery }: Props) {
  const [expandedFile, setExpandedFile] = useState<string | null>(null);
  const [expandedAnalytics, setExpandedAnalytics] = useState<string | null>(null);

  return (
    <>
      <div className="panel priority-card">
        <div className="panel-header">
          <h2 className="panel-title">
            <FileWarning size={16} /> M3 Kernel Panic &amp; Reset Log Decoder
            <InfoTip
              label="M3 Kernel Panic info"
              text="Pulls .ips logs read-only (erase=False). panic-full logs indicate motherboard, power IC, sensor flex, or NAND/thermal hardware faults; JetsamEvent logs are normal app memory kills."
            />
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
            <div className="stat-tile-head">
              Total panic-full{" "}
              <InfoTip
                label="panic-full info"
                text="Any recent panic-full kernel crash warrants walking away unless verified harmless; zero panic-full is expected on healthy phones."
              />
            </div>
            <div className="stat-value tabular">{panic.panic_full_total}</div>
          </div>
          <div className="stat-tile">
            <div className="stat-tile-head">7d / 30d / 90d</div>
            <div className="stat-value tabular mono">
              {panic.panic_7d_count} / {panic.panic_30d_count} / {panic.panic_90d_count}
            </div>
          </div>
          <div className="stat-tile">
            <div className="stat-tile-head">
              Reset / Jetsam{" "}
              <InfoTip
                label="Reset & Jetsam info"
                text="ResetCounter logs track unexpected reboots; JetsamEvent logs are benign low-RAM background app terminations on iOS."
              />
            </div>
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

      <div className="panel">
        <div className="panel-header">
          <h3 className="panel-title">
            <Activity size={16} /> Pulled iOS Daily Analytics Logs ({analyticsLogs.length})
          </h3>
          {analyticsBattery && <SeverityBadge severity={analyticsBattery.overall_severity} />}
        </div>

        {analyticsLogs.length === 0 ? (
          <div className="banner banner-info">
            No Analytics-*.ips logs found over USB. On real iPhones, enable Settings -&gt; Privacy
            &amp; Security -&gt; Analytics &amp; Improvements -&gt; Share iPhone Analytics and plug back
            in, or import an Analytics-*.ips file in M5 Checklist &amp; Import.
          </div>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Analytics File</th>
                  <th>Date</th>
                  <th>Max Capacity</th>
                  <th>Nominal / Raw</th>
                  <th>Cycles</th>
                  <th>Temp Range</th>
                  <th>Preview</th>
                </tr>
              </thead>
              <tbody>
                {analyticsLogs.map((raw) => {
                  const snap = analyticsBattery?.history.find(
                    (h) => h.filename === raw.filename,
                  );
                  const isOpen = expandedAnalytics === raw.filename;
                  return (
                    <tr key={raw.filename}>
                      <td className="mono">{raw.filename}</td>
                      <td className="mono">{snap?.log_date ?? "—"}</td>
                      <td className="tabular mono">
                        {snap?.max_capacity_pct != null ? `${snap.max_capacity_pct}%` : "N/A"}
                      </td>
                      <td className="tabular mono">
                        {snap?.nominal_charge_capacity_mah ?? "N/A"} /{" "}
                        {snap?.apple_raw_max_capacity_mah ?? "N/A"} mAh
                      </td>
                      <td className="tabular mono">{snap?.cycle_count ?? "N/A"}</td>
                      <td className="tabular mono">
                        {snap?.min_temp_c != null && snap?.max_temp_c != null
                          ? `${snap.min_temp_c.toFixed(1)}–${snap.max_temp_c.toFixed(1)} °C`
                          : "—"}
                      </td>
                      <td>
                        <button
                          type="button"
                          className="btn btn-sm"
                          onClick={() =>
                            setExpandedAnalytics(isOpen ? null : raw.filename)
                          }
                        >
                          {isOpen ? "Hide Raw" : "View Snippet"}
                        </button>
                        {isOpen && (
                          <pre className="code-block">{raw.content.slice(0, 700)}</pre>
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
