import { useEffect, useState } from "react";
import { Activity, Pause, Play } from "lucide-react";
import { openTelemetryStream } from "../api";
import type { TelemetrySample } from "../types";

interface Props {
  mode: "usb" | "demo";
  scenarioId: string;
  udid?: string;
}

const MAX_POINTS = 30;

export function LiveTelemetryChart({ mode, scenarioId, udid }: Props) {
  const [streaming, setStreaming] = useState(true);
  const [samples, setSamples] = useState<TelemetrySample[]>([]);
  const [streamError, setStreamError] = useState<string | null>(null);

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

    source.onmessage = (event) => {
      try {
        const parsed = JSON.parse(event.data) as TelemetrySample;
        setSamples((prev) => [...prev.slice(-(MAX_POINTS - 1)), parsed]);
        setStreamError(null);
      } catch {
        // ignore malformed tick
      }
    };

    source.addEventListener("error", () => {
      setStreamError("Telemetry stream disconnected or unavailable.");
    });

    return () => {
      source.close();
    };
  }, [mode, scenarioId, udid, streaming]);

  const latest = samples[samples.length - 1];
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
        const y =
          height - padY - ((val - minVal) / span) * (height - padY * 2);
        return `${idx === 0 ? "M" : "L"}${x.toFixed(1)},${y.toFixed(1)}`;
      })
      .join(" ");
  };

  const vMin = voltages.length ? Math.min(...voltages) - 20 : 3700;
  const vMax = voltages.length ? Math.max(...voltages) + 20 : 4300;
  const cMin = currents.length ? Math.min(...currents) - 100 : -500;
  const cMax = currents.length ? Math.max(...currents) + 100 : 2000;

  return (
    <div className="panel">
      <div className="panel-header">
        <h3 className="panel-title">
          <Activity size={16} /> Live 1 Hz Charging Telemetry
        </h3>
        <button
          type="button"
          className="btn btn-sm"
          onClick={() => setStreaming((prev) => !prev)}
        >
          {streaming ? <Pause size={14} /> : <Play size={14} />}
          {streaming ? "Pause Stream" : "Resume Stream"}
        </button>
      </div>

      {streamError && <div className="banner banner-info">{streamError}</div>}

      <div className="stats-grid" style={{ marginBottom: 12 }}>
        <div className="stat-tile">
          <div className="stat-tile-head">Voltage</div>
          <div className="stat-value tabular mono">
            {latest?.voltage_mv != null ? `${latest.voltage_mv} mV` : "—"}
          </div>
        </div>
        <div className="stat-tile">
          <div className="stat-tile-head">Instant Current</div>
          <div className="stat-value tabular mono">
            {latest?.instant_amperage_ma != null
              ? `${latest.instant_amperage_ma} mA`
              : "—"}
          </div>
        </div>
        <div className="stat-tile">
          <div className="stat-tile-head">Power Draw</div>
          <div className="stat-value tabular mono">
            {latest?.power_w != null ? `${latest.power_w.toFixed(2)} W` : "—"}
          </div>
        </div>
        <div className="stat-tile">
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
        <line x1={padX} y1={height / 2} x2={width - padX} y2={height / 2} stroke="#e2e8f0" strokeDasharray="4 4" />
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
            stroke="#15803d"
            strokeWidth="2"
          />
        )}
      </svg>
      <div className="device-meta" style={{ marginTop: 6 }}>
        <span>Blue: Voltage (mV)</span>
        <span>Green: Instant Current (mA)</span>
        <span className="tabular">Samples buffered: {samples.length}</span>
      </div>
    </div>
  );
}
