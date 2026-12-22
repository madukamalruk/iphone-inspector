import type {
  BuyerScoreResult,
  ChargeTestSummary,
  ChecklistStatus,
  CreditsResponse,
  HealthResponse,
  ImportResponse,
  ReportExportResponse,
  ReportJsonExportResponse,
  ScanResponse,
  ScenariosResponse,
  SessionComparisonEntry,
  TargetProfile,
  WhCheckResponse,
  WholeReportExportResponse,
} from "./types";

declare global {
  interface Window {
    __INSPECTOR_TOKEN__?: string;
  }
}

export function getInspectorToken(): string {
  const metaToken = document
    .querySelector('meta[name="inspector-token"]')
    ?.getAttribute("content");
  if (metaToken && metaToken.trim().length > 0) {
    return metaToken.trim();
  }
  if (typeof window !== "undefined" && window.__INSPECTOR_TOKEN__) {
    return window.__INSPECTOR_TOKEN__.trim();
  }
  return "";
}

async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const token = getInspectorToken();
  if (token) {
    headers.set("X-Inspector-Token", token);
  }
  if (init.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(path, { ...init, headers });
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const payload = (await response.json()) as { detail?: string };
      if (payload.detail) {
        detail = payload.detail;
      }
    } catch {
      // keep fallback status text
    }
    throw new Error(detail);
  }
  return (await response.json()) as T;
}

export function fetchHealth(): Promise<HealthResponse> {
  return apiFetch<HealthResponse>("/api/health");
}

export function fetchScenarios(): Promise<ScenariosResponse> {
  return apiFetch<ScenariosResponse>("/api/scenarios");
}

export function runScan(params: {
  mode: "usb" | "demo";
  scenario_id?: string | null;
  udid?: string | null;
  settings_health_pct?: number | null;
  documented_replacement?: boolean;
  manual_a_number?: string | null;
  target_profile?: TargetProfile;
  stix2_json?: string | null;
}): Promise<ScanResponse> {
  return apiFetch<ScanResponse>("/api/scan", {
    method: "POST",
    body: JSON.stringify(params),
  });
}

export function confirmANumber(a_number: string): Promise<ScanResponse> {
  return apiFetch<ScanResponse>("/api/region/a-number", {
    method: "POST",
    body: JSON.stringify({ a_number }),
  });
}

export function runWhCheck(params: {
  claimed_health_pct: number;
  measured_wh?: number | null;
  product_type?: string | null;
  design_capacity_mah?: number | null;
  start_soc_pct: number;
  end_soc_pct: number;
}): Promise<WhCheckResponse> {
  return apiFetch<WhCheckResponse>("/api/battery/wh-check", {
    method: "POST",
    body: JSON.stringify(params),
  });
}

export function importArtifact(filename: string, content: string): Promise<ImportResponse> {
  return apiFetch<ImportResponse>("/api/import", {
    method: "POST",
    body: JSON.stringify({ filename, content }),
  });
}

export function updateChecklist(
  manual_statuses: Record<string, ChecklistStatus>,
): Promise<BuyerScoreResult> {
  return apiFetch<BuyerScoreResult>("/api/checklist/score", {
    method: "POST",
    body: JSON.stringify({ manual_statuses }),
  });
}

export function exportReport(
  notes: string,
  save_to_disk = true,
  charge_test: ChargeTestSummary | null = null,
): Promise<ReportExportResponse> {
  return apiFetch<ReportExportResponse>("/api/report/export", {
    method: "POST",
    body: JSON.stringify({ notes, save_to_disk, charge_test }),
  });
}

export function exportJsonReport(
  notes: string,
  save_to_disk = true,
  charge_test: ChargeTestSummary | null = null,
): Promise<ReportJsonExportResponse> {
  return apiFetch<ReportJsonExportResponse>("/api/report/export-json", {
    method: "POST",
    body: JSON.stringify({ notes, save_to_disk, charge_test }),
  });
}

export function exportWholeReport(
  notes: string,
  save_to_disk = true,
  charge_test: ChargeTestSummary | null = null,
): Promise<WholeReportExportResponse> {
  return apiFetch<WholeReportExportResponse>("/api/report/export-whole", {
    method: "POST",
    body: JSON.stringify({ notes, save_to_disk, charge_test }),
  });
}

export function openSavedReport(
  saved_path: string,
  action: "open" | "reveal" = "open",
): Promise<{ status: string; action: string; path: string }> {
  return apiFetch<{ status: string; action: string; path: string }>(
    "/api/report/open",
    {
      method: "POST",
      body: JSON.stringify({ saved_path, action }),
    },
  );
}

export function fetchCredits(): Promise<CreditsResponse> {
  return apiFetch<CreditsResponse>("/api/credits");
}

export function fetchHistory(): Promise<{ entries: SessionComparisonEntry[] }> {
  return apiFetch<{ entries: SessionComparisonEntry[] }>("/api/history");
}

export function loadHistoryEntry(entryId: string): Promise<ScanResponse> {
  return apiFetch<ScanResponse>(`/api/history/${encodeURIComponent(entryId)}/load`, {
    method: "POST",
  });
}

export function clearHistory(): Promise<{ entries: SessionComparisonEntry[] }> {
  return apiFetch<{ entries: SessionComparisonEntry[] }>("/api/history", {
    method: "DELETE",
  });
}

export function openTelemetryStream(params: {
  mode: "usb" | "demo";
  scenarioId?: string | null;
  udid?: string | null;
}): EventSource {
  const query = new URLSearchParams();
  query.set("mode", params.mode);
  if (params.scenarioId) {
    query.set("scenario_id", params.scenarioId);
  }
  if (params.udid) {
    query.set("udid", params.udid);
  }
  query.set("interval_s", "1.0");
  const token = getInspectorToken();
  if (token) {
    query.set("token", token);
  }
  return new EventSource(`/api/telemetry/stream?${query.toString()}`);
}
