import { useEffect, useState } from "react";
import { BatteryCharging, Calculator } from "lucide-react";
import { runWhCheck } from "../api";
import type {
  BatteryAssessment,
  BatteryPreset,
  RawBatteryTelemetry,
  WhCheckResult,
} from "../types";
import { SeverityBadge } from "./Badge";
import { LiveTelemetryChart } from "./LiveTelemetryChart";

interface Props {
  mode: "usb" | "demo";
  scenarioId: string;
  udid?: string;
  productType: string;
  battery: BatteryAssessment | null;
  rawBattery: RawBatteryTelemetry | null;
  presets: Record<string, BatteryPreset>;
  whCheck: WhCheckResult | null;
  onWhCheckResult: (res: WhCheckResult) => void;
}

export function BatteryTab({
  mode,
  scenarioId,
  udid,
  productType,
  battery,
  rawBattery,
  presets,
  whCheck,
  onWhCheckResult,
}: Props) {
  const [selectedPreset, setSelectedPreset] = useState(
    presets[productType] ? productType : "iPhone17,1",
  );
  const [claimedHealth, setClaimedHealth] = useState(
    String(battery?.settings_health_pct ?? 94),
  );
  const [startSoc, setStartSoc] = useState("20");
  const [endSoc, setEndSoc] = useState("80");
  const [measuredWh, setMeasuredWh] = useState("9.0");
  const [submitting, setSubmitting] = useState(false);
  const [whError, setWhError] = useState<string | null>(null);

  useEffect(() => {
    if (presets[productType]) {
      setSelectedPreset(productType);
    }
    if (battery?.settings_health_pct != null) {
      setClaimedHealth(String(battery.settings_health_pct));
    }
  }, [productType, battery?.settings_health_pct, presets]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setWhError(null);
    try {
      const measuredVal = measuredWh.trim() ? Number(measuredWh) : null;
      const result = await runWhCheck({
        claimed_health_pct: Number(claimedHealth),
        measured_wh: measuredVal,
        product_type: selectedPreset,
        start_soc_pct: Number(startSoc),
        end_soc_pct: Number(endSoc),
      });
      onWhCheckResult(result);
    } catch (err: unknown) {
      setWhError(err instanceof Error ? err.message : "Wh check failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <>
      <div className="panel">
        <div className="panel-header">
          <h2 className="panel-title">
            <BatteryCharging size={16} /> M2 Deep Battery Forensics
          </h2>
          {battery && <SeverityBadge severity={battery.overall_severity} />}
        </div>

        {battery ? (
          <>
            <div className="kv-grid">
              <div className="kv-row">
                <span className="kv-label">Design Capacity</span>
                <span className="kv-value tabular mono">
                  {battery.design_capacity_mah ?? "N/A"} mAh
                </span>
              </div>
              <div className="kv-row">
                <span className="kv-label">Nominal / Raw Max</span>
                <span className="kv-value tabular mono">
                  {battery.nominal_charge_capacity_mah ?? "N/A"} /{" "}
                  {battery.apple_raw_max_capacity_mah ?? "N/A"} mAh
                </span>
              </div>
              <div className="kv-row">
                <span className="kv-label">Nominal vs Raw Health</span>
                <span className="kv-value tabular mono">
                  {battery.nominal_ratio_pct ?? "N/A"}% / {battery.raw_ratio_pct ?? "N/A"}%
                </span>
              </div>
              <div className="kv-row">
                <span className="kv-label">Effective Real Health</span>
                <span className="kv-value tabular mono">
                  {battery.effective_real_health_pct ?? "N/A"}%
                </span>
              </div>
              <div className="kv-row">
                <span className="kv-label">Settings Claim / Gap</span>
                <span className="kv-value tabular mono">
                  {battery.settings_health_pct ?? "N/A"}% (
                  {battery.settings_gap_pct != null
                    ? `${battery.settings_gap_pct >= 0 ? "+" : ""}${battery.settings_gap_pct} pp`
                    : "Enter Settings %"}
                  )
                </span>
              </div>
              <div className="kv-row">
                <span className="kv-label">Cycle Count &amp; Mfg Date</span>
                <span className="kv-value tabular mono">
                  {battery.cycle_count ?? "N/A"} cycles · {battery.manufacture_date ?? "N/A"}
                </span>
              </div>
              <div className="kv-row">
                <span className="kv-label">Battery Serial</span>
                <span className="kv-value mono">{rawBattery?.serial || "N/A"}</span>
              </div>
            </div>

            <div className="table-wrap" style={{ marginTop: 14 }}>
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Severity</th>
                    <th>Code</th>
                    <th>Finding</th>
                  </tr>
                </thead>
                <tbody>
                  {battery.findings.map((f, idx) => (
                    <tr key={`${f.code}-${idx}`}>
                      <td>
                        <SeverityBadge severity={f.severity} />
                      </td>
                      <td className="mono">{f.code}</td>
                      <td>
                        <strong>{f.title}</strong>
                        <div className="brand-sub">{f.detail}</div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        ) : (
          <p>No raw battery telemetry returned by provider.</p>
        )}
      </div>

      <LiveTelemetryChart mode={mode} scenarioId={scenarioId} udid={udid} />

      <div className="panel">
        <div className="panel-header">
          <h3 className="panel-title">
            <Calculator size={16} /> USB-C Power Meter Wh Comparator
          </h3>
          {whCheck?.finding && <SeverityBadge severity={whCheck.finding.severity} />}
        </div>

        <form onSubmit={(e) => void handleSubmit(e)}>
          <div className="form-grid">
            <div className="field">
              <label htmlFor="wh-preset">Device Preset</label>
              <select
                id="wh-preset"
                className="select-input"
                value={selectedPreset}
                onChange={(e) => setSelectedPreset(e.target.value)}
              >
                {Object.values(presets).map((preset) => (
                  <option key={preset.product_type} value={preset.product_type}>
                    {preset.marketing_name} ({preset.design_capacity_mah} mAh)
                  </option>
                ))}
              </select>
            </div>

            <div className="field">
              <label htmlFor="wh-claimed">Claimed Settings %</label>
              <input
                id="wh-claimed"
                type="number"
                step="0.5"
                min="1"
                max="120"
                className="text-input tabular"
                value={claimedHealth}
                onChange={(e) => setClaimedHealth(e.target.value)}
              />
            </div>

            <div className="field">
              <label htmlFor="wh-start">Start SoC %</label>
              <input
                id="wh-start"
                type="number"
                min="0"
                max="99"
                className="text-input tabular"
                value={startSoc}
                onChange={(e) => setStartSoc(e.target.value)}
              />
            </div>

            <div className="field">
              <label htmlFor="wh-end">End SoC %</label>
              <input
                id="wh-end"
                type="number"
                min="1"
                max="100"
                className="text-input tabular"
                value={endSoc}
                onChange={(e) => setEndSoc(e.target.value)}
              />
            </div>

            <div className="field">
              <label htmlFor="wh-measured">Measured Meter Wh</label>
              <input
                id="wh-measured"
                type="number"
                step="0.05"
                min="0.1"
                className="text-input tabular"
                value={measuredWh}
                onChange={(e) => setMeasuredWh(e.target.value)}
              />
            </div>

            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting ? "Calculating..." : "Verify Wh Intake"}
            </button>
          </div>
        </form>

        {whError && (
          <div className="banner banner-error" style={{ marginTop: 12 }}>
            {whError}
          </div>
        )}

        {whCheck && (
          <div style={{ marginTop: 14 }}>
            <div className="kv-grid">
              <div className="kv-row">
                <span className="kv-label">Expected Energy Window</span>
                <span className="kv-value tabular mono">
                  {whCheck.expected_min_wh.toFixed(2)} – {whCheck.expected_max_wh.toFixed(2)} Wh
                </span>
              </div>
              <div className="kv-row">
                <span className="kv-label">Estimated True Health</span>
                <span className="kv-value tabular mono">
                  {whCheck.estimated_health_mid_pct != null
                    ? `~${whCheck.estimated_health_mid_pct.toFixed(1)}% (${whCheck.estimated_health_min_pct}–${whCheck.estimated_health_max_pct}%)`
                    : "Enter Measured Wh"}
                </span>
              </div>
            </div>
            {whCheck.finding && (
              <div
                className={`banner ${
                  whCheck.finding.severity === "AVOID" ? "banner-hard-stop" : "banner-info"
                }`}
                style={{ marginTop: 10 }}
              >
                <div>
                  <strong>
                    [{whCheck.finding.code}] {whCheck.finding.title}
                  </strong>
                  <div>{whCheck.finding.detail}</div>
                </div>
                <SeverityBadge severity={whCheck.finding.severity} />
              </div>
            )}
          </div>
        )}
      </div>
    </>
  );
}
