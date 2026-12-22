import { useEffect, useState } from "react";
import { Activity, BatteryCharging, Calculator, ChevronDown, RefreshCw } from "lucide-react";
import { runWhCheck } from "../api";
import type { useChargeTest } from "../hooks/useChargeTest";
import type {
  AnalyticsBatteryAssessment,
  BatteryAssessment,
  BatteryPreset,
  BuyerScoreResult,
  RawBatteryTelemetry,
  WhCheckResult,
} from "../types";
import { SeverityBadge } from "./Badge";
import { batteryClaimLabel, formatBatteryGap, formatBatteryPercent } from "./batteryEvidence";
import { InfoTip } from "./InfoTip";
import { LiveTelemetryChart } from "./LiveTelemetryChart";

interface Props {
  mode: "usb" | "demo";
  productType: string;
  battery: BatteryAssessment | null;
  rawBattery: RawBatteryTelemetry | null;
  analyticsBattery?: AnalyticsBatteryAssessment | null;
  settingsHealthInput: string;
  documentedReplacement: boolean;
  applyingContext: boolean;
  onApplyBatteryContext: (healthPctText: string, documentedReplacement: boolean) => Promise<void>;
  presets: Record<string, BatteryPreset>;
  whCheck: WhCheckResult | null;
  onWhCheckResult: (res: WhCheckResult, updatedScore: BuyerScoreResult | null) => void;
  liveAvailable?: boolean;
  chargeTelemetry: ReturnType<typeof useChargeTest>;
}

export function BatteryTab({
  mode,
  productType,
  battery,
  rawBattery,
  analyticsBattery,
  settingsHealthInput,
  documentedReplacement,
  applyingContext,
  onApplyBatteryContext,
  presets,
  whCheck,
  onWhCheckResult,
  liveAvailable = true,
  chargeTelemetry,
}: Props) {
  const DEVICE_CUSTOM_PRESET = "__device__";
  const deviceDesignMah = battery?.design_capacity_mah ?? rawBattery?.design_capacity_mah ?? null;
  const resolveInitialPreset = (): string => {
    if (presets[productType]) {
      return productType;
    }
    if (deviceDesignMah && deviceDesignMah > 0) {
      return DEVICE_CUSTOM_PRESET;
    }
    return Object.keys(presets)[0] ?? "iPhone17,1";
  };

  const [localSettingsHealth, setLocalSettingsHealth] = useState(settingsHealthInput);
  const [localReceipt, setLocalReceipt] = useState(documentedReplacement);
  const [selectedPreset, setSelectedPreset] = useState(resolveInitialPreset);
  const [claimedHealth, setClaimedHealth] = useState(
    String(
      battery?.settings_health_pct ??
        battery?.effective_real_health_pct ??
        94,
    ),
  );
  const [startSoc, setStartSoc] = useState("20");
  const [endSoc, setEndSoc] = useState("80");
  const [measuredWh, setMeasuredWh] = useState("9.0");
  const [submitting, setSubmitting] = useState(false);
  const [whError, setWhError] = useState<string | null>(null);

  useEffect(() => {
    setLocalSettingsHealth(settingsHealthInput);
  }, [settingsHealthInput]);

  useEffect(() => {
    setLocalReceipt(documentedReplacement);
  }, [documentedReplacement]);

  useEffect(() => {
    if (presets[productType]) {
      setSelectedPreset(productType);
    } else if (deviceDesignMah && deviceDesignMah > 0) {
      setSelectedPreset(DEVICE_CUSTOM_PRESET);
    }
    if (battery?.settings_health_pct != null) {
      setClaimedHealth(String(battery.settings_health_pct));
    } else if (battery?.effective_real_health_pct != null) {
      setClaimedHealth(String(battery.effective_real_health_pct));
    }
  }, [
    productType,
    deviceDesignMah,
    battery?.settings_health_pct,
    battery?.effective_real_health_pct,
    presets,
  ]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setWhError(null);
    try {
      const measuredVal = measuredWh.trim() ? Number(measuredWh) : null;
      const useCustomDevice = selectedPreset === DEVICE_CUSTOM_PRESET;
      const result = await runWhCheck({
        claimed_health_pct: Number(claimedHealth),
        measured_wh: measuredVal,
        product_type: useCustomDevice ? productType : selectedPreset,
        design_capacity_mah: useCustomDevice ? deviceDesignMah : null,
        start_soc_pct: Number(startSoc),
        end_soc_pct: Number(endSoc),
      });
      onWhCheckResult(result.wh_check, result.buyer_score);
    } catch (err: unknown) {
      setWhError(err instanceof Error ? err.message : "Wh check failed");
    } finally {
      setSubmitting(false);
    }
  };

  const handleApplyContext = async (e: React.FormEvent) => {
    e.preventDefault();
    await onApplyBatteryContext(localSettingsHealth, localReceipt);
  };

  const opHours = battery?.total_operating_hours ?? rawBattery?.total_operating_hours ?? null;
  const opDays = opHours != null ? Math.round((opHours / 24) * 10) / 10 : null;
  const disconnectCount =
    battery?.cell_disconnect_count ?? rawBattery?.cell_disconnect_count ?? null;
  const lifeMinT = battery?.lifetime_min_temp_c ?? rawBattery?.lifetime_min_temp_c ?? null;
  const lifeMaxT = battery?.lifetime_max_temp_c ?? rawBattery?.lifetime_max_temp_c ?? null;
  const lifeMinV = battery?.lifetime_min_voltage_mv ?? rawBattery?.lifetime_min_voltage_mv ?? null;
  const lifeMaxV = battery?.lifetime_max_voltage_mv ?? rawBattery?.lifetime_max_voltage_mv ?? null;
  const adapterW = battery?.adapter_watts ?? rawBattery?.adapter_watts ?? null;
  const gasGauge = battery?.gas_gauge_firmware ?? rawBattery?.gas_gauge_firmware ?? "";
  const weightedRa = battery?.weighted_ra ?? rawBattery?.weighted_ra ?? null;
  const lifeAvgT = battery?.lifetime_avg_temp_c ?? rawBattery?.lifetime_avg_temp_c ?? null;
  const chargerDesc = battery?.charger_description || rawBattery?.charger_description || "";
  const gaugeResets = battery?.gauge_reset_count ?? rawBattery?.gauge_reset_count ?? null;
  const logCount = analyticsBattery?.log_count ?? 0;
  const latestAnalytics = analyticsBattery?.latest;
  const batteryWarnings = battery?.findings.filter(
    ({ severity }) => severity === "HARD_STOP" || severity === "AVOID" || severity === "CAUTION",
  ) ?? [];

  return (
    <>
      <section className="panel battery-brief priority-card">
        <div className="panel-header">
          <h2 className="panel-title">
            <BatteryCharging size={16} aria-hidden="true" /> M2 Battery Evidence
            <InfoTip
              label="M2 Battery Evidence info"
              text="Primary anti-scam battery check: compares raw AppleSmartBattery NominalChargeCapacity against what iOS Settings or Analytics claims. A >= 10 percentage-point gap flags a boosted BMS."
            />
          </h2>
          {battery && <SeverityBadge severity={battery.overall_severity} />}
        </div>

        <dl className="battery-evidence-grid">
          <div>
            <dt>
              BMS health estimate
              <InfoTip
                label="BMS health estimate info"
                text="True hardware health computed directly from NominalChargeCapacity / DesignCapacity (minimum of Nominal and RawMax ratios). Harder to fake than iOS Settings %."
              />
            </dt>
            <dd className="readout mono tabular">{formatBatteryPercent(battery?.effective_real_health_pct)}</dd>
            <dd className="supporting">{battery?.cycle_count == null ? "Cycles unknown" : `${battery.cycle_count} cycles`}</dd>
          </div>
          <div>
            <dt>
              {batteryClaimLabel(battery)}
              <InfoTip
                label="Claimed capacity info"
                text="Check Settings -> Battery -> Battery Health & Charging on the phone and type Maximum Capacity % below to detect boosted numbers."
              />
            </dt>
            <dd className="readout mono tabular">{formatBatteryPercent(battery?.settings_health_pct)}</dd>
            <dd className="supporting">
              {battery?.settings_health_source === "analytics" ? "From the latest available log" : "Maximum Capacity entered in this app"}
            </dd>
          </div>
          <div>
            <dt>
              Claim minus BMS
              <InfoTip
                label="Settings gap info"
                text="Gap >= +5 pp requires verification; >= +10 pp indicates BMS reprogramming / battery boost. Cell disconnects >= 1 means the battery connector was unplugged."
              />
            </dt>
            <dd className="readout mono tabular">{formatBatteryGap(battery?.settings_gap_pct)}</dd>
            <dd className="supporting">
              {disconnectCount == null ? "Disconnects unknown" : `${disconnectCount} disconnects`}
            </dd>
          </div>
          <div>
            <dt>
              <a className="text-action" href="#battery-analytics">Analytics history</a>
              <InfoTip
                label="Analytics history info"
                text="If Share iPhone Analytics is off or freshly reset, Apple writes 0 daily Analytics-*.ips logs. Check Privacy & Security -> Analytics -> Analytics Data."
              />
            </dt>
            <dd className="readout mono tabular">{logCount ? `${logCount} ${logCount === 1 ? "log" : "logs"}` : "No logs"}</dd>
            <dd className="supporting">
              {latestAnalytics
                ? `${latestAnalytics.log_date ?? "Date unknown"} · ${formatBatteryPercent(latestAnalytics.max_capacity_pct)}`
                : "No cross-check available"}
            </dd>
            {analyticsBattery && <dd><SeverityBadge severity={analyticsBattery.overall_severity} /></dd>}
          </div>
        </dl>

        {batteryWarnings.length > 0 && (
          <ul className="battery-warning-list">
            {batteryWarnings.map((finding, index) => (
              <li key={`${finding.code}-${index}`}>
                <SeverityBadge severity={finding.severity} />
                <span>{finding.title}</span>
              </li>
            ))}
          </ul>
        )}

        <form
          onSubmit={(e) => void handleApplyContext(e)}
          className="battery-context"
        >
          <div className="action-strip-group">
            <label
              className="device-meta"
              style={{ gap: 6 }}
              title="Enter the Maximum Capacity % shown in iPhone Settings -> Battery -> Battery Health & Charging"
            >
              <span>iOS Settings Battery Health %</span>
              <input
                type="number"
                min="1"
                max="100"
                placeholder={
                  battery?.settings_health_source === "analytics" &&
                  battery.settings_health_pct != null
                    ? String(battery.settings_health_pct)
                    : "e.g. 94"
                }
                aria-label="Settings Battery Health Percent"
                className="text-input tabular battery-settings-input"
                value={localSettingsHealth}
                onChange={(e) => setLocalSettingsHealth(e.target.value)}
              />
            </label>

            <label className="device-meta" style={{ gap: 5, cursor: "pointer" }}>
              <input
                type="checkbox"
                checked={localReceipt}
                onChange={(e) => setLocalReceipt(e.target.checked)}
              />
              <span>Verified Apple Battery Receipt</span>
            </label>
          </div>

          <button type="submit" className="btn btn-primary btn-sm" disabled={applyingContext}>
            <RefreshCw size={13} /> {applyingContext ? "Updating..." : "Apply & Re-Scan"}
          </button>
        </form>
        {mode === "usb" && !settingsHealthInput.trim() && (
          <p className="supporting battery-context-help">
            On this iPhone, open Settings → Battery → Battery Health and enter Maximum Capacity.
          </p>
        )}
      </section>

      {liveAvailable ? (
        <LiveTelemetryChart
          mode={mode}
          streaming={chargeTelemetry.streaming}
          samples={chargeTelemetry.samples}
          latest={chargeTelemetry.latest}
          streamError={chargeTelemetry.streamError}
          chargeTest={chargeTelemetry.chargeTest}
          summary={chargeTelemetry.summary}
          onStartChargeTest={chargeTelemetry.startChargeTest}
          onStopChargeTest={chargeTelemetry.stopChargeTest}
          onResetChargeTest={chargeTelemetry.resetChargeTest}
          onRetryStream={chargeTelemetry.retryStream}
          onToggleStreaming={chargeTelemetry.toggleStreaming}
        />
      ) : (
        <section className="panel">
          <h3 className="panel-title">Timed USB Charge Test <span className="badge badge-PENDING">Unavailable</span></h3>
          <p className="supporting">Scan this phone over USB to start a live test.</p>
        </section>
      )}

      <section className="panel battery-forensics">
        <div className="panel-header">
          <h3 className="panel-title">BMS Findings &amp; Lifetime Data</h3>
        </div>
        {battery ? (
          <>
            <details className="inline-disclosure">
              <summary>Battery register readings</summary>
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
                  <span className="kv-label">
                    {battery.settings_health_source === "analytics"
                      ? "Analytics Health / Gap"
                      : "Settings Claim / Gap"}
                  </span>
                  <span className="kv-value tabular mono">
                    {battery.settings_health_pct != null
                      ? `${battery.settings_health_pct}%`
                      : "N/A"}{" "}
                    (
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
                <div className="kv-row">
                  <span className="kv-label">Cell Disconnects</span>
                  <span className="kv-value tabular mono">
                    {disconnectCount != null ? disconnectCount : "N/A"}
                  </span>
                </div>
                <div className="kv-row">
                  <span className="kv-label">Total Operating Time</span>
                  <span className="kv-value tabular mono">
                    {opHours != null ? `${Math.round(opHours)} h (~${opDays} d)` : "N/A"}
                  </span>
                </div>
                <div className="kv-row">
                  <span className="kv-label">Lifetime Temp (Min–Max / Avg)</span>
                  <span className="kv-value tabular mono">
                    {lifeMinT != null && lifeMaxT != null
                      ? `${lifeMinT.toFixed(1)} to ${lifeMaxT.toFixed(1)} °C`
                      : lifeMinT != null
                        ? `Min ${lifeMinT.toFixed(1)} °C`
                        : "N/A"}
                    {lifeAvgT != null ? ` (Avg ${lifeAvgT.toFixed(1)} °C)` : ""}
                  </span>
                </div>
                <div className="kv-row">
                  <span className="kv-label">Lifetime Pack Voltage</span>
                  <span className="kv-value tabular mono">
                    {lifeMinV != null && lifeMaxV != null
                      ? `${lifeMinV} – ${lifeMaxV} mV`
                      : "N/A"}
                  </span>
                </div>
                <div className="kv-row">
                  <span className="kv-label">Charger &amp; Gauge FW</span>
                  <span className="kv-value mono">
                    {adapterW != null ? `${adapterW} W` : "—"} {chargerDesc ? `(${chargerDesc})` : ""} · {gasGauge || "N/A"}
                  </span>
                </div>
                <div className="kv-row">
                  <span className="kv-label">
                    Internal Resistance (WeightedRa) / Resets
                    <InfoTip
                      label="WeightedRa info"
                      text="AppleSmartBattery cell impedance indicator. Healthy Li-ion cells typically read ~120-250; >= 400 warns of high aging or sudden shutdown risk."
                    />
                  </span>
                  <span className="kv-value tabular mono">
                    {weightedRa != null ? weightedRa : "N/A"} /{" "}
                    {gaugeResets != null ? gaugeResets : "N/A"}
                  </span>
                </div>
              </div>
            </details>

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
      </section>

      <section className="panel" id="battery-analytics">
        <div className="panel-header">
          <h3 className="panel-title">
            <Activity size={16} aria-hidden="true" /> Analytics Battery History ({logCount})
          </h3>
          {analyticsBattery && <SeverityBadge severity={analyticsBattery.overall_severity} />}
        </div>

        {!analyticsBattery || analyticsBattery.log_count === 0 ? (
          <div className="banner banner-info">
            No Analytics-*.ips battery telemetry found on this device. Enable iPhone Settings -&gt;
            Privacy &amp; Security -&gt; Analytics &amp; Improvements -&gt; Share iPhone Analytics or
            drop an Analytics-*.ips file in M5 Checklist &amp; Import to cross-check multi-day
            MaximumCapacityPct and CycleCount.
          </div>
        ) : (
          <>
            <div className="table-wrap analytics-table-wrap" tabIndex={0} aria-label="Daily battery analytics">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Date / Log</th>
                    <th>Max Capacity</th>
                    <th>Nominal / Raw Max</th>
                    <th>Cycles</th>
                    <th>FCC (Min–Max)</th>
                    <th>Ra / OpTime</th>
                    <th>Daily SoC</th>
                    <th>Avg / Max Temp</th>
                    <th>Shutdowns / Thermal</th>
                  </tr>
                </thead>
                <tbody>
                  {[...analyticsBattery.history].reverse().map((snap) => (
                    <tr key={snap.filename}>
                      <td className="mono">
                        <strong>{snap.log_date ?? "—"}</strong>
                        <div className="brand-sub">{snap.filename}</div>
                      </td>
                      <td className="tabular mono">
                        {snap.max_capacity_pct != null ? `${snap.max_capacity_pct}%` : "N/A"}
                      </td>
                      <td className="tabular mono">
                        {snap.nominal_charge_capacity_mah ?? "N/A"} /{" "}
                        {snap.apple_raw_max_capacity_mah ?? "N/A"} mAh
                      </td>
                      <td className="tabular mono">{snap.cycle_count ?? "N/A"}</td>
                      <td className="tabular mono">
                        {snap.minimum_fcc_mah != null || snap.maximum_fcc_mah != null
                          ? `${snap.minimum_fcc_mah ?? "—"}–${snap.maximum_fcc_mah ?? "—"}`
                          : "—"}
                      </td>
                      <td className="tabular mono">
                        {snap.weighted_ra != null ? `Ra ${snap.weighted_ra}` : "—"} ·{" "}
                        {snap.total_operating_hours != null
                          ? `${Math.round(snap.total_operating_hours)}h`
                          : "—"}
                      </td>
                      <td className="tabular mono">
                        {snap.daily_min_soc != null && snap.daily_max_soc != null
                          ? `${snap.daily_min_soc}%–${snap.daily_max_soc}%`
                          : "—"}
                      </td>
                      <td className="tabular mono">
                        {snap.avg_temp_c != null ? `${snap.avg_temp_c.toFixed(1)} °C` : "—"} /{" "}
                        {snap.max_temp_c != null ? `${snap.max_temp_c.toFixed(1)} °C` : "—"}
                      </td>
                      <td className="tabular mono">
                        {snap.unexpected_shutdowns_count ?? 0} / {snap.thermal_events_count ?? 0}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Severity</th>
                    <th>Code</th>
                    <th>Analytics Assessment</th>
                  </tr>
                </thead>
                <tbody>
                  {analyticsBattery.findings.map((f, idx) => (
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
        )}
      </section>

      <details className="disclosure-panel">
        <summary className="disclosure-summary">
          <span style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
            <Calculator size={16} /> Optional: External USB-C Power Meter Wh Comparator
          </span>
          <span style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
            {whCheck?.finding && <SeverityBadge severity={whCheck.finding.severity} />}
            <ChevronDown size={15} />
          </span>
        </summary>

        <div className="disclosure-body">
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
                  {deviceDesignMah && deviceDesignMah > 0 && (
                    <option value={DEVICE_CUSTOM_PRESET}>
                      Connected Device ({deviceDesignMah} mAh)
                    </option>
                  )}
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
                  <span className="kv-label">Meter-based Health Estimate</span>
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
      </details>
    </>
  );
}
