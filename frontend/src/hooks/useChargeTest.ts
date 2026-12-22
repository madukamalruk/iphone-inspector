import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { openTelemetryStream } from "../api";
import type { ChargeTestConfidence, ChargeTestSummary, TelemetrySample } from "../types";

export interface ChargeTestInternalState {
  running: boolean;
  startMs: number | null;
  lastSampleMs: number | null;
  elapsedSec: number;
  startSocPct: number | null;
  currentSocPct: number | null;
  lastRawSocPct: number | null;
  edgeStartSocPct: number | null;
  edgeEndSocPct: number | null;
  edgeAccumulatedMah: number;
  edgeSnapshotMah: number;
  edgeRawCurrentStartMah: number | null;
  edgeRawCurrentEndMah: number | null;
  accumulatedMah: number;
  accumulatedWh: number;
  peakTempC: number | null;
  powerSumW: number;
  powerSamples: number;
  sampleCount: number;
}

const INITIAL_CHARGE_TEST: ChargeTestInternalState = {
  running: false,
  startMs: null,
  lastSampleMs: null,
  elapsedSec: 0,
  startSocPct: null,
  currentSocPct: null,
  lastRawSocPct: null,
  edgeStartSocPct: null,
  edgeEndSocPct: null,
  edgeAccumulatedMah: 0,
  edgeSnapshotMah: 0,
  edgeRawCurrentStartMah: null,
  edgeRawCurrentEndMah: null,
  accumulatedMah: 0,
  accumulatedWh: 0,
  peakTempC: null,
  powerSumW: 0,
  powerSamples: 0,
  sampleCount: 0,
};

const MAX_POINTS = 30;

interface UseChargeTestOptions {
  enabled: boolean;
  mode: "usb" | "demo";
  scenarioId: string;
  udid?: string;
  designCapacityMah?: number | null;
}

export function useChargeTest({
  enabled,
  mode,
  scenarioId,
  udid,
  designCapacityMah,
}: UseChargeTestOptions) {
  const [streaming, setStreaming] = useState(true);
  const [retrySeq, setRetrySeq] = useState(0);
  const [samples, setSamples] = useState<TelemetrySample[]>([]);
  const [streamError, setStreamError] = useState<string | null>(null);
  const [chargeTest, setChargeTest] = useState<ChargeTestInternalState>(INITIAL_CHARGE_TEST);
  const chargeRunningRef = useRef(false);

  const deviceKey = `${mode}:${mode === "demo" ? scenarioId : udid ?? ""}`;

  useEffect(() => {
    chargeRunningRef.current = chargeTest.running;
  }, [chargeTest.running]);

  useEffect(() => {
    chargeRunningRef.current = false;
    setChargeTest(INITIAL_CHARGE_TEST);
    setSamples([]);
    setStreamError(null);
  }, [deviceKey]);

  const stopChargeTest = useCallback(() => {
    chargeRunningRef.current = false;
    setChargeTest((prev) => (prev.running ? { ...prev, running: false } : prev));
  }, []);

  const resetChargeTest = useCallback(() => {
    chargeRunningRef.current = false;
    setChargeTest(INITIAL_CHARGE_TEST);
  }, []);

  useEffect(() => {
    if (!enabled || !streaming) {
      return;
    }

    setStreamError(null);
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

            const socNow = parsed.state_of_charge_pct;
            const rawCapNow = parsed.apple_raw_current_capacity_mah ?? null;
            let edgeStartSocPct = prev.edgeStartSocPct;
            let edgeEndSocPct = prev.edgeEndSocPct;
            let edgeAccumulatedMah = prev.edgeAccumulatedMah;
            let edgeSnapshotMah = prev.edgeSnapshotMah;
            let edgeRawCurrentStartMah = prev.edgeRawCurrentStartMah;
            let edgeRawCurrentEndMah = prev.edgeRawCurrentEndMah;

            if (socNow != null && prev.lastRawSocPct != null) {
              if (edgeStartSocPct === null) {
                if (socNow > prev.lastRawSocPct) {
                  // Lock exactly at first integer % increment to eliminate sub-1% rounding bias
                  edgeStartSocPct = socNow;
                  edgeEndSocPct = socNow;
                  edgeAccumulatedMah = 0;
                  edgeSnapshotMah = 0;
                  edgeRawCurrentStartMah = rawCapNow;
                  edgeRawCurrentEndMah = rawCapNow;
                }
              } else {
                edgeAccumulatedMah += deltaMah;
                if (socNow > (edgeEndSocPct ?? edgeStartSocPct)) {
                  edgeEndSocPct = socNow;
                  edgeSnapshotMah = edgeAccumulatedMah;
                  edgeRawCurrentEndMah = rawCapNow;
                }
              }
            }

            return {
              ...prev,
              startMs,
              lastSampleMs: nowMs,
              elapsedSec: Math.max(prev.elapsedSec, Math.round((nowMs - startMs) / 1000)),
              startSocPct: prev.startSocPct ?? socNow,
              currentSocPct: socNow ?? prev.currentSocPct,
              lastRawSocPct: socNow ?? prev.lastRawSocPct,
              edgeStartSocPct,
              edgeEndSocPct,
              edgeAccumulatedMah,
              edgeSnapshotMah,
              edgeRawCurrentStartMah,
              edgeRawCurrentEndMah,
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
  }, [enabled, mode, scenarioId, udid, streaming, retrySeq, stopChargeTest]);

  const latest = samples[samples.length - 1] ?? null;

  const startChargeTest = useCallback(() => {
    chargeRunningRef.current = true;
    if (!streaming) {
      setStreamError(null);
      setRetrySeq((seq) => seq + 1);
      setStreaming(true);
    }
    const anchorMs = latest ? Date.parse(latest.captured_at) : Date.now();
    const validMs = Number.isNaN(anchorMs) ? Date.now() : anchorMs;
    const initSoc = latest?.state_of_charge_pct ?? null;
    setChargeTest({
      ...INITIAL_CHARGE_TEST,
      running: true,
      startMs: validMs,
      lastSampleMs: latest ? validMs : null,
      startSocPct: initSoc,
      currentSocPct: initSoc,
      lastRawSocPct: initSoc,
      peakTempC: latest?.temperature_c ?? null,
    });
  }, [latest, streaming]);

  const retryStream = useCallback(() => {
    setStreamError(null);
    setRetrySeq((seq) => seq + 1);
    setStreaming(true);
  }, []);

  const toggleStreaming = useCallback(() => {
    if (streaming) {
      stopChargeTest();
    }
    setStreaming((prev) => !prev);
  }, [streaming, stopChargeTest]);

  const summary: ChargeTestSummary = useMemo(() => {
    const edgeDeltaSocPct =
      chargeTest.edgeStartSocPct != null && chargeTest.edgeEndSocPct != null
        ? chargeTest.edgeEndSocPct - chargeTest.edgeStartSocPct
        : null;
    const rawDelta =
      chargeTest.startSocPct != null && chargeTest.currentSocPct != null
        ? chargeTest.currentSocPct - chargeTest.startSocPct
        : null;
    const rawCurrentDeltaMah =
      chargeTest.edgeRawCurrentStartMah != null && chargeTest.edgeRawCurrentEndMah != null
        ? chargeTest.edgeRawCurrentEndMah - chargeTest.edgeRawCurrentStartMah
        : null;

    const hasEdgeProjection =
      edgeDeltaSocPct != null && edgeDeltaSocPct >= 3 && chargeTest.edgeSnapshotMah > 0;
    const projectedPackMah = hasEdgeProjection
      ? chargeTest.edgeSnapshotMah / (edgeDeltaSocPct / 100)
      : null;
    const projectedHealthPct =
      projectedPackMah != null && designCapacityMah && designCapacityMah > 0
        ? Math.round((projectedPackMah / designCapacityMah) * 1000) / 10
        : null;

    let confidence: ChargeTestConfidence = "none";
    if (hasEdgeProjection && edgeDeltaSocPct != null) {
      confidence = edgeDeltaSocPct >= 10 ? "high" : edgeDeltaSocPct >= 5 ? "medium" : "low";
    }

    const cvTaperWarning = (chargeTest.currentSocPct ?? 0) >= 80;
    const avgPowerW =
      chargeTest.powerSamples > 0
        ? Math.round((chargeTest.powerSumW / chargeTest.powerSamples) * 100) / 100
        : null;

    const status =
      streamError && chargeTest.startMs !== null
        ? "Interrupted"
        : chargeTest.running
          ? hasEdgeProjection
            ? "Projection available"
            : "Measuring"
          : chargeTest.startMs === null
            ? "Not started"
            : "Stopped";

    let interpretation =
      "Start while plugged into USB to confirm live current stability, thermal behavior, and BMS responsiveness across tab switches.";
    if (chargeTest.running && !hasEdgeProjection) {
      if (chargeTest.edgeStartSocPct == null) {
        interpretation =
          "Waiting for the first +1% battery rise to lock an exact edge-to-edge SoC boundary (prevents rounding inflate).";
      } else {
        interpretation = `Locked start boundary at ${chargeTest.edgeStartSocPct}%. Edge gain so far: +${edgeDeltaSocPct ?? 0}% (needs >= +3% edge gain for projection).`;
      }
    } else if (hasEdgeProjection && projectedHealthPct != null) {
      const capWarn =
        projectedHealthPct > 106
          ? " Projection exceeds 106% due to short span, screen/background draw, or taper current; run >= 10% below 80% SoC or cross-check M2 BMS Nominal health."
          : "";
      interpretation = `Measured ${chargeTest.edgeSnapshotMah.toFixed(1)} mAh across exact +${edgeDeltaSocPct}% edge transition (${confidence} confidence).${capWarn}`;
    } else if (chargeTest.sampleCount > 0) {
      interpretation = `Recorded ${rawDelta ?? 0}% raw window change. Needs >= 3 exact edge-to-edge SoC steps for an unbiased capacity projection.`;
    }

    return {
      status,
      elapsed_sec: chargeTest.elapsedSec,
      sample_count: chargeTest.sampleCount,
      start_soc_pct: chargeTest.startSocPct,
      current_soc_pct: chargeTest.currentSocPct,
      edge_start_soc_pct: chargeTest.edgeStartSocPct,
      edge_end_soc_pct: chargeTest.edgeEndSocPct,
      edge_delta_soc_pct: edgeDeltaSocPct,
      accumulated_mah: Math.round(chargeTest.accumulatedMah * 10) / 10,
      accumulated_wh: Math.round(chargeTest.accumulatedWh * 1000) / 1000,
      edge_accumulated_mah: Math.round(chargeTest.edgeSnapshotMah * 10) / 10,
      raw_current_delta_mah: rawCurrentDeltaMah,
      projected_pack_mah: projectedPackMah ? Math.round(projectedPackMah) : null,
      projected_health_pct: projectedHealthPct,
      confidence,
      cv_taper_warning: cvTaperWarning,
      avg_power_w: avgPowerW,
      peak_temp_c: chargeTest.peakTempC,
      interpretation,
    };
  }, [chargeTest, designCapacityMah, streamError]);

  return {
    streaming,
    samples,
    latest,
    streamError,
    chargeTest,
    summary,
    startChargeTest,
    stopChargeTest,
    resetChargeTest,
    retryStream,
    toggleStreaming,
  };
}
