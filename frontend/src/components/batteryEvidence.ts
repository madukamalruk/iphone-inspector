import type { BatteryAssessment } from "../types";

export function formatBatteryPercent(value: number | null | undefined): string {
  return value == null ? "Unknown" : `${value.toFixed(1)}%`;
}

export function formatBatteryGap(value: number | null | undefined): string {
  if (value == null) return "Unknown";
  return `${value > 0 ? "+" : ""}${value.toFixed(1)} pp`;
}

export function batteryClaimLabel(battery: BatteryAssessment | null): string {
  return battery?.settings_health_source === "analytics" ? "Analytics claim" : "iOS Settings";
}
