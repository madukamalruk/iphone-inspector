import { useEffect, useRef, useState } from "react";
import { Activity, AlertTriangle, Pause, Play, RotateCcw, RotateCw, Timer } from "lucide-react";
import { openTelemetryStream } from "../api";
import type { TelemetrySample } from "../types";

interface Props {
  mode: "usb" | "demo";
  scenarioId: string;
  udid?: string;
  designCapacityMah?: number | null;
}

interface ChargeTestState {
  running: boolean;
  startMs: number | null;
  lastSampleMs: number | null;
  elapsedSec: number;
  startSocPct: number | null;
  currentSocPct: number | null;
  accumulatedMah: number;
  accumulatedWh: number;
  peakTempC: number | null;
  powerSumW: number;
  powerSamples: number;
  sampleCount: number;
}

const INITIAL_CHARGE_TEST: ChargeTestState = {
  running: false,
  startMs: null,
  lastSampleMs: null,
  elapsedSec: 0,
  startSocPct: null,
  currentSocPct: null,
  accumulatedMah: 0,
  accumulatedWh: 0,
  peakTempC: null,
  powerSumW: 0,
  powerSamples: 0,
  sampleCount: 0,
};

const MAX_POINTS = 30;

function formatElapsed(totalSec: number): string {
  const mins = Math.floor(totalSec / 60);
  const secs = Math.floor(totalSec % 60);
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export function LiveTelemetryChart({
  mode,
  scenarioId,
  udid,
  designCapacityMah,
}: Props) {
  const [streaming, setStreaming] = useState(true);
  const [retrySeq, setRetrySeq] = useState(0);
  const [samples, setSamples] = useState<TelemetrySample[]>([]);
  const [streamError, setStreamError] = useState<string | null>(null);
  const [chargeTest, setChargeTest] = useState<ChargeTestState>(INITIAL_CHARGE_TEST);
  const chargeRunningRef = useRef(false);

  useEffect(() => {
    chargeRunningRef.current = chargeTest.running;
  }, [chargeTest.running]);

  useEffect(() => {
    setChargeTest(INITIAL_CHARGE_TEST);
    chargeRunningRef.current = false;
  }, [mode, scenarioId, udid]);

  useEffect(() => {
    setSamples([]);
    setStreamError(null);
    if (!streaming) {
      return;
    }

    const source = openTelemetryStream({
      mode,
      scenarioId: mode === "demo" ? scenarioId : null,
      udid: mode === "usb" ? udid : null,
    });
    let closedIntentionally = false;
    let errorCount = 0;

    source.onmessage = (event) => {
      try {
        const parsed = JSON.parse(event.data) as TelemetrySample;
        errorCount = 0;
        setSamples((prev) => [...prev.slice(-(MAX_POINTS - 1)), parsed]);
        setStreamError(null);

        if (chargeRunningRef.current) {
          const parsedMs = Date.parse(parsed.captured_at);
          const nowMs = Number.isNaN(parsedMs) ? Date.now() : parsedMs;
          setChargeTest((prev) => {
            if (!prev.running) {
              return prev;
            }
            const startMs = prev.startMs ?? nowMs;
            const dtSec =
              prev.lastSampleMs !== null
                ? Math.max(0.2, Math.min(10.0, (nowMs - prev.lastSampleMs) / 1000))
                : 0;
            const dtHours = dtSec / 3600;
            const chargeMa = Math.max(0, parsed.instant_amperage_ma ?? 0);
            const voltageV = Math.max(0, (parsed.voltage_mv ?? 0) / 1000);
            const chargeWatts = voltageV * (chargeMa / 1000);
            const deltaMah = chargeMa * dtHours;
            const deltaWh = chargeWatts * dtHours;
            const nextPeakTemp =
              parsed.temperature_c != null
                ? prev.peakTempC != null
                  ? Math.max(prev.peakTempC, parsed.temperature_c)
                  : parsed.temperature_c
                : prev.peakTempC;

            return {
              ...prev,
              startMs,
              lastSampleMs: nowMs,
              elapsedSec: Math.max(prev.elapsedSec, Math.round((nowMs - startMs) / 1000)),
              startSocPct: prev.startSocPct ?? parsed.state_of_charge_pct,
              currentSocPct: parsed.state_of_charge_pct ?? prev.currentSocPct,
              accumulatedMah: prev.accumulatedMah + deltaMah,
              accumulatedWh: prev.accumulatedWh + deltaWh,
              peakTempC: nextPeakTemp,
              powerSumW: prev.powerSumW + (parsed.power_w ?? chargeWatts),
              powerSamples: prev.powerSamples + 1,
              sampleCount: prev.sampleCount + 1,
            };
          });
        }
      } catch {
        // ignore malformed tick
      }
    };

    source.addEventListener("error", (event) => {
      if (closedIntentionally) {
        return;
      }
      const messageEvent = event as MessageEvent<string>;
      if (typeof messageEvent.data === "string" && messageEvent.data.trim()) {
        try {
          const payload = JSON.parse(messageEvent.data) as { detail?: string };
          setStreamError(payload.detail ?? "Telemetry stream reported an error.");
        } catch {
          setStreamError("Telemetry stream reported an error.");
        }
        closedIntentionally = true;
        source.close();
        stopChargeTest();
        setStreaming(false);
        return;
      }
      errorCount += 1;
      if (errorCount >= 2) {
        setStreamError("Telemetry stream disconnected or unavailable.");
        closedIntentionally = true;
        source.close();
        stopChargeTest();
        setStreaming(false);
      }
    });

    return () => {
      closedIntentionally = true;
      source.close();
    };
  }, [mode, scenarioId, udid, streaming, retrySeq]);

  const latest = samples[samples.length - 1];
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
  const estimatedPackMah =
    deltaSocPct != null && deltaSocPct >= 3 && chargeTest.accumulatedMah > 0
      ? chargeTest.accumulatedMah / (deltaSocPct / 100)
      : null;
  const projectedHealthPct =
    estimatedPackMah != null && designCapacityMah && designCapacityMah > 0
      ? Math.min(120, Math.round((estimatedPackMah / designCapacityMah) * 1000) / 10)
      : null;
  const avgWatts =
    chargeTest.powerSamples > 0 ? chargeTest.powerSumW / chargeTest.powerSamples : null;

  const testStatus = streamError && chargeTest.startMs !== null
    ? "Interrupted"
    : chargeTest.running
      ? projectedHealthPct == null ? "Measuring" : "Projection available"
      : chargeTest.startMs === null ? "Not started" : "Stopped";

  function stopChargeTest() {
    chargeRunningRef.current = false;
    setChargeTest((prev) => prev.running ? { ...prev, running: false } : prev);
  }

  const handleStartChargeTest = () => {
    chargeRunningRef.current = true;
    if (!streaming) {
      setStreamError(null);
      setRetrySeq((seq) => seq + 1);
      setStreaming(true);
    }
    const anchorMs = latest ? Date.parse(latest.captured_at) : Date.now();
    const validMs = Number.isNaN(anchorMs) ? Date.now() : anchorMs;
    setChargeTest({
      running: true,
      startMs: validMs,
      lastSampleMs: latest ? validMs : null,
      elapsedSec: 0,
      startSocPct: latest?.state_of_charge_pct ?? null,
      currentSocPct: latest?.state_of_charge_pct ?? null,
      accumulatedMah: 0,
      accumulatedWh: 0,
      peakTempC: latest?.temperature_c ?? null,
      powerSumW: 0,
      powerSamples: 0,
      sampleCount: 0,
    });
  };

  return (
    <div className="panel">
      <section className="charge-test-section">
        <div className="panel-header">
          <h3 className="panel-title">
            <Timer size={15} /> Timed USB Charge Test
          </h3>
          <div className="toolbar-controls">
            {!chargeTest.running ? (
              <button
                type="button"
                className="btn btn-primary btn-sm"
                onClick={handleStartChargeTest}
              >
                <Play size={13} /> Start Charge Test
              </button>
            ) : (
              <button
                type="button"
                className="btn btn-sm"
                onClick={stopChargeTest}
              >
                <Pause size={13} /> Stop
              </button>
            )}
            <button
              type="button"
              className="btn btn-sm"
              disabled={chargeTest.startMs === null}
              onClick={() => {
                chargeRunningRef.current = false;
                setChargeTest(INITIAL_CHARGE_TEST);
              }}
            >
              <RotateCcw size={13} /> Reset
            </button>
          </div>
        </div>
        <div className="inline-metrics">
          <span className={`badge ${streamError ? "badge-CAUTION" : "badge-INFO"}`} role="status">
            {testStatus}
          </span>
          <span className="supporting">Health projection needs at least a 3-point charge increase.</span>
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
              <span className="charge-metric-label">SoC Window</span>
              <span className="charge-metric-val tabular mono">
                {chargeTest.startSocPct ?? "—"}% -&gt; {chargeTest.currentSocPct ?? "—"}%
                {deltaSocPct != null ? ` (${deltaSocPct >= 0 ? "+" : ""}${deltaSocPct}%)` : ""}
              </span>
            </div>
            <div className="charge-metric">
              <span className="charge-metric-label">Integrated Intake</span>
              <span className="charge-metric-val tabular mono">
                {chargeTest.accumulatedMah.toFixed(1)} mAh · {chargeTest.accumulatedWh.toFixed(3)} Wh
              </span>
            </div>
            <div className="charge-metric">
              <span className="charge-metric-label">Avg Power / Peak Temp</span>
              <span className="charge-metric-val tabular mono">
                {avgWatts != null ? `${avgWatts.toFixed(2)} W` : "—"} /{" "}
                {chargeTest.peakTempC != null ? `${chargeTest.peakTempC.toFixed(1)} °C` : "—"}
              </span>
            </div>
            <div className="charge-metric">
              <span className="charge-metric-label">Projected Health</span>
              <span className="charge-metric-val tabular mono">
                {projectedHealthPct != null
                  ? `~${projectedHealthPct.toFixed(1)}% (${Math.round(estimatedPackMah!)} mAh)`
                  : deltaSocPct != null && deltaSocPct < 3
                    ? "Needs +3 pp SoC"
                    : chargeTest.running ? "Waiting for data" : "Unavailable"}
              </span>
            </div>
          </div>
        )}
      </section>

      <div className="panel-header telemetry-heading">
        <h3 className="panel-title">
          <Activity size={16} aria-hidden="true" /> {mode === "demo" ? "Demo" : "Live"} Charging Telemetry
        </h3>
        <div className="toolbar-controls">
          {streamError && (
            <button
              type="button"
              className="btn btn-sm"
              onClick={() => {
                setStreamError(null);
                setRetrySeq((seq) => seq + 1);
                setStreaming(true);
              }}
            >
              <RotateCw size={14} /> Retry Stream
            </button>
          )}
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => {
              if (streaming) stopChargeTest();
              setStreaming(!streaming);
            }}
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
          <div className="stat-tile-head">Thermistor / SoC</div>
          <div className="stat-value tabular mono">
            {latest?.temperature_c != null ? `${latest.temperature_c.toFixed(1)} °C` : "—"}{" "}
            / {latest?.state_of_charge_pct != null ? `${latest.state_of_charge_pct}%` : "—"}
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
