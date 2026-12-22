import { Activity, AlertTriangle, Pause, Play, RotateCcw, RotateCw, Timer } from "lucide-react";
import type { ChargeTestInternalState } from "../hooks/useChargeTest";
import type { ChargeTestSummary, TelemetrySample } from "../types";
import { InfoTip } from "./InfoTip";

interface Props {
  mode: "usb" | "demo";
  streaming: boolean;
  samples: TelemetrySample[];
  latest: TelemetrySample | null;
  streamError: string | null;
  chargeTest: ChargeTestInternalState;
  summary: ChargeTestSummary;
  onStartChargeTest: () => void;
  onStopChargeTest: () => void;
  onResetChargeTest: () => void;
  onRetryStream: () => void;
  onToggleStreaming: () => void;
}

function formatElapsed(totalSec: number): string {
  const mins = Math.floor(totalSec / 60);
  const secs = Math.floor(totalSec % 60);
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export function LiveTelemetryChart({
  mode,
  streaming,
  samples,
  latest,
  streamError,
  chargeTest,
  summary,
  onStartChargeTest,
  onStopChargeTest,
  onResetChargeTest,
  onRetryStream,
  onToggleStreaming,
}: Props) {
  const frozenWarning = latest?.frozen_warning ?? null;
  const width = 560;
  const height = 132;
  const padX = 12;
  const padY = 14;

  const voltages = samples
    .map((s) => s.voltage_mv)
    .filter((v): v is number => v !== null);
  const currents = samples
    .map((s) => s.instant_amperage_ma)
    .filter((v): v is number => v !== null);

  const buildPath = (values: number[], minVal: number, maxVal: number): string => {
    if (values.length < 2) {
      return "";
    }
    const span = Math.max(1, maxVal - minVal);
    return values
      .map((val, idx) => {
        const x = padX + (idx / Math.max(1, values.length - 1)) * (width - padX * 2);
        const y = height - padY - ((val - minVal) / span) * (height - padY * 2);
        return `${idx === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");
  };

  const vMin = voltages.length ? Math.min(...voltages) - 20 : 3700;
  const vMax = voltages.length ? Math.max(...voltages) + 20 : 4300;
  const cMin = currents.length ? Math.min(...currents) - 100 : -500;
  const cMax = currents.length ? Math.max(...currents) + 100 : 2000;

  const deltaSocPct =
    chargeTest.startSocPct != null && chargeTest.currentSocPct != null
      ? chargeTest.currentSocPct - chargeTest.startSocPct
      : null;

  const confidenceBadge =
    summary.confidence === "high"
      ? "badge-PASS"
      : summary.confidence === "medium"
        ? "badge-INFO"
        : summary.confidence === "low"
          ? "badge-CAUTION"
          : "badge-PENDING";

  return (
    <div className="panel">
      <section className="charge-test-section">
        <div className="panel-header">
          <h3 className="panel-title">
            <Timer size={15} /> Timed USB Charge Test
            <InfoTip
              label="Timed USB Charge Test info"
              text="Runs uninterrupted across tabs. Integrates charging current between exact +1% SoC boundaries so integer % rounding cannot inflate projected health, and confirms live BMS current & thermistor response."
            />
          </h3>
          <div className="toolbar-controls">
            {!chargeTest.running ? (
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={onStartChargeTest}
              >
                <Play size={13} /> Start Charge Test
              </button>
            ) : (
              <button
                type="button"
                className="btn btn-sm"
                onClick={onStopChargeTest}
              >
                <Pause size={13} /> Stop
              </button>
            )}
            <button
              type="button"
              className="btn btn-sm"
              disabled={chargeTest.startMs === null}
              onClick={onResetChargeTest}
            >
              <RotateCcw size={13} /> Reset
            </button>
          </div>
        </div>
        <div className="inline-metrics">
          <span className={`badge ${streamError ? "badge-CAUTION" : "badge-INFO"}`} role="status">
            {summary.status}
          </span>
          {summary.confidence !== "none" && (
            <span className={`badge ${confidenceBadge}`}>
              Confidence: {summary.confidence.toUpperCase()}
            </span>
          )}
          {summary.cv_taper_warning && chargeTest.startMs !== null && (
            <span className="badge badge-CAUTION">CV Taper (&gt;=80% SoC)</span>
          )}
          <span className="supporting">Stays active across tab switches.</span>
        </div>

        {(chargeTest.running || chargeTest.sampleCount > 0 || chargeTest.startMs !== null) && (
          <div className="charge-test-bar">
            <div className="charge-metric">
              <span className="charge-metric-label">Elapsed / Samples</span>
              <span className="charge-metric-val tabular mono">
                {formatElapsed(chargeTest.elapsedSec)} ({chargeTest.sampleCount})
              </span>
            </div>
            <div className="charge-metric">
              <span className="charge-metric-label">
                Raw / Edge SoC{" "}
                <InfoTip
                  label="Edge SoC info"
                  text="Raw shows overall start-to-now %. Edge locks at the exact +1% increment tick to eliminate partial-% rounding bias."
                />
              </span>
              <span className="charge-metric-val tabular mono">
                {chargeTest.startSocPct ?? "—"}% -&gt; {chargeTest.currentSocPct ?? "—"}%
                {deltaSocPct != null ? ` (${deltaSocPct >= 0 ? "+" : ""}${deltaSocPct}%)` : ""}
                {summary.edge_delta_soc_pct != null ? ` · Edge +${summary.edge_delta_soc_pct}%` : ""}
              </span>
            </div>
            <div className="charge-metric">
              <span className="charge-metric-label">Integrated Intake</span>
              <span className="charge-metric-val tabular mono">
                {summary.accumulated_mah.toFixed(1)} mAh · {summary.accumulated_wh.toFixed(3)} Wh
                {summary.raw_current_delta_mah != null
                  ? ` (BMS +${summary.raw_current_delta_mah} mAh)`
                  : ""}
              </span>
            </div>
            <div className="charge-metric">
              <span className="charge-metric-label">Avg Power / Peak Temp</span>
              <span className="charge-metric-val tabular mono">
                {summary.avg_power_w != null ? `${summary.avg_power_w.toFixed(2)} W` : "—"} /{" "}
                {summary.peak_temp_c != null ? `${summary.peak_temp_c.toFixed(1)} °C` : "—"}
              </span>
            </div>
            <div className="charge-metric">
              <span className="charge-metric-label">Edge Health Estimate</span>
              <span className="charge-metric-val tabular mono">
                {summary.projected_health_pct != null
                  ? `~${summary.projected_health_pct.toFixed(1)}% (${summary.projected_pack_mah ?? "—"} mAh)`
                  : chargeTest.edgeStartSocPct == null
                    ? "Waiting 1st +1% boundary"
                    : `Edge +${summary.edge_delta_soc_pct ?? 0}% / +3% min`}
              </span>
            </div>
          </div>
        )}

        <div className="charge-guide-box">
          <strong>What this proves:</strong> {summary.interpretation}{" "}
          <span className="supporting">
            Because iOS powers the phone from USB alongside the battery (especially screen-on or above 80% SoC), use M2 BMS Nominal Capacity + iOS Analytics logs for exact ±2% battery health, and use this test to verify live current, thermals, and non-frozen telemetry.
          </span>
        </div>
      </section>

      <div className="panel-header telemetry-heading">
        <h3 className="panel-title">
          <Activity size={16} aria-hidden="true" /> {mode === "demo" ? "Demo" : "Live"} Charging Telemetry
          <InfoTip
            label="Live charging telemetry info"
            text="1 Hz read-only poll of AppleSmartBattery voltage, instant current, power, thermistor temperature, SoC, and AppleRawCurrentCapacity."
          />
        </h3>
        <div className="toolbar-controls">
          {streamError && (
            <button
              type="button"
              className="btn btn-sm"
              onClick={onRetryStream}
            >
              <RotateCw size={14} /> Retry Stream
            </button>
          )}
          <button
            type="button"
            className="btn btn-sm"
            onClick={onToggleStreaming}
          >
            {streaming ? <Pause size={14} /> : <Play size={14} />}
            {streaming ? "Pause Stream" : "Resume Stream"}
          </button>
        </div>
      </div>

      {streamError && (
        <div className="banner banner-info" style={{ marginBottom: 10 }}>
          {streamError}
        </div>
      )}

      {frozenWarning && (
        <div className="banner banner-hard-stop" role="alert" style={{ marginBottom: 10 }}>
          <div>
            <strong style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
              <AlertTriangle size={15} /> [{frozenWarning.code}] {frozenWarning.title}
            </strong>
            <div>{frozenWarning.detail}</div>
          </div>
        </div>
      )}

      <div className="telemetry-metrics">
        <div className="telemetry-metric">
          <div className="stat-tile-head">Voltage</div>
          <div className="stat-value tabular mono">
            {latest?.voltage_mv != null ? `${latest.voltage_mv} mV` : "—"}
          </div>
        </div>
        <div className="telemetry-metric">
          <div className="stat-tile-head">Instant Current</div>
          <div className="stat-value tabular mono">
            {latest?.instant_amperage_ma != null
              ? `${latest.instant_amperage_ma} mA`
              : "—"}
          </div>
        </div>
        <div className="telemetry-metric">
          <div className="stat-tile-head">Power Draw</div>
          <div className="stat-value tabular mono">
            {latest?.power_w != null ? `${latest.power_w.toFixed(2)} W` : "—"}
          </div>
        </div>
        <div className="telemetry-metric">
          <div className="stat-tile-head">Thermistor / SoC / Raw</div>
          <div className="stat-value tabular mono">
            {latest?.temperature_c != null ? `${latest.temperature_c.toFixed(1)} °C` : "—"}{" "}
            / {latest?.state_of_charge_pct != null ? `${latest.state_of_charge_pct}%` : "—"}
            {latest?.apple_raw_current_capacity_mah != null
              ? ` (${latest.apple_raw_current_capacity_mah} mAh)`
              : ""}
          </div>
        </div>
      </div>

      <svg
        viewBox={`0 0 ${width} ${height}`}
        width="100%"
        height="132"
        role="img"
        aria-label="Live battery voltage and current telemetry chart"
        style={{
          background: "#f8fafc",
          border: "1px solid var(--border)",
          borderRadius: 7,
          display: "block",
        }}
      >
        <line
          x1={padX}
          y1={height / 2}
          x2={width - padX}
          y2={height / 2}
          stroke="var(--control-border)"
          strokeDasharray="4 4"
        />
        {voltages.length >= 2 && (
          <path
            d={buildPath(voltages, vMin, vMax)}
            fill="none"
            stroke="#0f4c81"
            strokeWidth="2.2"
          />
        )}
        {currents.length >= 2 && (
          <path
            d={buildPath(currents, cMin, cMax)}
            fill="none"
            stroke="var(--pass-ink)"
            strokeDasharray="5 3"
            strokeWidth="2"
          />
        )}
      </svg>
      <div className="device-meta" style={{ marginTop: 6 }}>
        <span>Solid blue: Voltage (mV)</span>
        <span>Dashed green: Instant Current (mA)</span>
        <span className="tabular">Samples buffered: {samples.length}</span>
      </div>
    </div>
  );
}
