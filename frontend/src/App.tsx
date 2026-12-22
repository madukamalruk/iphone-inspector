import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  ArrowLeft,
  ArrowRight,
  BatteryCharging,
  BookOpen,
  ClipboardCheck,
  FileWarning,
  GitCompare,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Timer,
  Usb,
} from "lucide-react";
import appIconUrl from "./assets/app-icon.png";
import {
  clearHistory,
  confirmANumber,
  exportJsonReport,
  exportReport,
  exportWholeReport,
  fetchHealth,
  fetchHistory,
  fetchScenarios,
  loadHistoryEntry,
  openSavedReport,
  runScan,
} from "./api";
import { useChargeTest } from "./hooks/useChargeTest";
import { BatteryTab } from "./components/BatteryTab";
import { ChecklistImportTab } from "./components/ChecklistImportTab";
import { CreditsModal } from "./components/CreditsModal";
import { IdentityTab } from "./components/IdentityTab";
import { OverviewTab } from "./components/OverviewTab";
import { PanicTab } from "./components/PanicTab";
import { SecurityTab } from "./components/SecurityTab";
import { SessionCompareTab } from "./components/SessionCompareTab";
import type {
  BatteryPreset,
  BuyerScoreResult,
  Finding,
  ImportedVerificationReport,
  MockScenarioInfo,
  ScanResponse,
  SessionComparisonEntry,
  Severity,
  TargetProfile,
  UsbServiceStatus,
  WhCheckResult,
} from "./types";

type NavTab =
  | "overview"
  | "identity"
  | "battery"
  | "panic"
  | "security"
  | "checklist"
  | "compare";

const DEMO_DEFAULT_HEALTH: Record<string, string> = {
  clean_au_a3293: "94",
  ideal_sg_a3293_256: "97",
  acceptable_kr_a3293_256: "91",
  avoid_uae_ae_a3292_256: "93",
  avoid_hk_a3294_256: "92",
  boosted_battery_panic: "99",
  cut_sim_us_a3083_scam: "99",
};

const SHORTLIST_DEMO_IDS = [
  "ideal_sg_a3293_256",
  "clean_au_a3293",
  "acceptable_kr_a3293_256",
  "avoid_uae_ae_a3292_256",
  "avoid_hk_a3294_256",
];

export function App() {
  const [activeTab, setActiveTab] = useState<NavTab>("overview");
  const [mode, setMode] = useState<"usb" | "demo">("demo");
  const [targetProfile, setTargetProfile] = useState<TargetProfile>("iphone16pro_256");
  const [usbAvailable, setUsbAvailable] = useState(false);
  const [usbService, setUsbService] = useState<UsbServiceStatus | null>(null);
  const [scenarios, setScenarios] = useState<MockScenarioInfo[]>([]);
  const [presets, setPresets] = useState<Record<string, BatteryPreset>>({});
  const [scenarioId, setScenarioId] = useState("clean_au_a3293");
  const [settingsHealthInput, setSettingsHealthInput] = useState("94");
  const [documentedReplacement, setDocumentedReplacement] = useState(false);
  const [scan, setScan] = useState<ScanResponse | null>(null);
  const [savedReport, setSavedReport] = useState(false);
  const [reportLoading, setReportLoading] = useState(false);
  const [history, setHistory] = useState<SessionComparisonEntry[]>([]);
  const [shortlistLoading, setShortlistLoading] = useState(false);
  const [correlationFindings, setCorrelationFindings] = useState<Finding[]>([]);
  const [lastExportedReport, setLastExportedReport] = useState<{
    filename: string;
    saved_path: string | null;
  } | null>(null);
  const [lastExportedJson, setLastExportedJson] = useState<{
    filename: string;
    saved_path: string | null;
  } | null>(null);
  const [lastWholeReport, setLastWholeReport] = useState<{
    html_filename: string;
    html_saved_path: string | null;
    json_filename: string;
    json_saved_path: string | null;
  } | null>(null);
  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [exportingJson, setExportingJson] = useState(false);
  const [exportingWhole, setExportingWhole] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notes, setNotes] = useState("");
  const [creditsOpen, setCreditsOpen] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

  const liveAvailable = Boolean(
    scan && scan.snapshot.source_mode === mode && (!savedReport || mode === "demo") && !loading,
  );
  const chargeTelemetry = useChargeTest({
    enabled: liveAvailable,
    mode,
    scenarioId,
    udid: scan?.snapshot.identity.udid,
    designCapacityMah:
      scan?.battery?.design_capacity_mah ?? scan?.snapshot.battery?.design_capacity_mah ?? null,
  });

  const notify = useCallback((message: string) => {
    setToast(message);
    window.setTimeout(() => {
      setToast((curr) => (curr === message ? null : curr));
    }, 3200);
  }, []);

  const refreshHistory = useCallback(async () => {
    try {
      const res = await fetchHistory();
      setHistory(res.entries);
    } catch {
      // ignore background history sync errors
    }
  }, []);

  const executeScan = useCallback(
    async (opts: {
      targetMode: "usb" | "demo";
      targetScenario: string;
      healthPctText: string;
      replacement: boolean;
      profile: TargetProfile;
      stix2Json?: string;
      newUsbCandidate?: boolean;
      stayOnCurrentTab?: boolean;
      udid?: string;
    }) => {
      setLoading(true);
      setError(null);
      try {
        const parsedHealth = opts.healthPctText.trim()
          ? Number(opts.healthPctText)
          : null;
        const result = await runScan({
          mode: opts.targetMode,
          udid: opts.udid,
          scenario_id: opts.targetMode === "demo" ? opts.targetScenario : null,
          settings_health_pct:
            parsedHealth !== null && !Number.isNaN(parsedHealth)
              ? parsedHealth
              : null,
          documented_replacement: opts.replacement,
          target_profile: opts.profile,
          stix2_json: opts.stix2Json ?? null,
        });
        setScan(result);
        setSavedReport(false);
        if (opts.newUsbCandidate) {
          setSettingsHealthInput("");
          setDocumentedReplacement(false);
          if (!opts.stayOnCurrentTab) {
            setActiveTab("overview");
            window.scrollTo(0, 0);
          }
        }
        setCorrelationFindings([]);
        setLastExportedReport(null);
        setLastExportedJson(null);
        setLastWholeReport(null);
        await refreshHistory();
        return true;
      } catch (err: unknown) {
        setError(err instanceof Error ? err.message : "Scan failed");
        return false;
      } finally {
        setLoading(false);
      }
    },
    [refreshHistory],
  );

  useEffect(() => {
    let active = true;
    Promise.all([fetchHealth(), fetchScenarios()])
      .then(([healthData, scenarioData]) => {
        if (!active) {
          return;
        }
        setUsbAvailable(healthData.usb_available);
        setUsbService(healthData.usb_service ?? null);
        setScenarios(scenarioData.scenarios);
        setPresets(scenarioData.battery_presets);
        void executeScan({
          targetMode: "demo",
          targetScenario: "clean_au_a3293",
          healthPctText: "94",
          replacement: false,
          profile: "iphone16pro_256",
        });
      })
      .catch((err: unknown) => {
        if (active) {
          setError(
            err instanceof Error ? err.message : "Failed to initialize inspector API",
          );
        }
      });

    return () => {
      active = false;
    };
  }, [executeScan]);

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [activeTab]);

  const handleScenarioChange = (nextScenario: string) => {
    setScenarioId(nextScenario);
    const defaultHealth = DEMO_DEFAULT_HEALTH[nextScenario] ?? "94";
    setSettingsHealthInput(defaultHealth);
    setDocumentedReplacement(false);
    void executeScan({
      targetMode: "demo",
      targetScenario: nextScenario,
      healthPctText: defaultHealth,
      replacement: false,
      profile: targetProfile,
    });
  };

  const handleModeChange = (nextMode: "usb" | "demo") => {
    setMode(nextMode);
    const nextHealth =
      nextMode === "usb"
        ? ""
        : DEMO_DEFAULT_HEALTH[scenarioId] ?? "94";
    setSettingsHealthInput(nextHealth);
    setDocumentedReplacement(false);
    void executeScan({
      targetMode: nextMode,
      targetScenario: scenarioId,
      healthPctText: nextHealth,
      replacement: false,
      profile: targetProfile,
      newUsbCandidate: nextMode === "usb",
    });
  };

  const handleTargetProfileChange = (nextProfile: TargetProfile) => {
    setTargetProfile(nextProfile);
    const usbUdid = scan?.snapshot.source_mode === "usb" ? scan.snapshot.identity.udid : undefined;
    void executeScan({
      targetMode: mode,
      targetScenario: scenarioId,
      healthPctText: mode === "usb" && !usbUdid ? "" : settingsHealthInput,
      replacement: mode === "usb" && !usbUdid ? false : documentedReplacement,
      profile: nextProfile,
      udid: mode === "usb" ? usbUdid : undefined,
    });
  };

  const handleApplyBatteryContext = async (
    nextHealthPctText: string,
    nextReplacement: boolean,
  ) => {
    const updated = await executeScan({
      targetMode: mode,
      targetScenario: scenarioId,
      healthPctText: nextHealthPctText,
      replacement: nextReplacement,
      profile: targetProfile,
      udid: mode === "usb" ? scan?.snapshot.identity.udid : undefined,
    });
    if (updated) {
      setSettingsHealthInput(nextHealthPctText);
      setDocumentedReplacement(nextReplacement);
      notify("Battery comparison re-evaluated");
    }
  };

  const handleConfirmANumber = async (aNumber: string) => {
    setError(null);
    try {
      const updated = await confirmANumber(aNumber);
      setScan(updated);
      await refreshHistory();
      notify(
        aNumber
          ? `Confirmed A-number ${aNumber.toUpperCase()}`
          : "Cleared manual A-number override",
      );
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to confirm A-number");
    }
  };

  const handleLoadHistoryEntry = async (entryId: string) => {
    setReportLoading(true);
    setError(null);
    try {
      const loaded = await loadHistoryEntry(entryId);
      setScan(loaded);
      setSavedReport(true);
      if (loaded.snapshot.source_mode === "demo" && loaded.snapshot.scenario_id) {
        setScenarioId(loaded.snapshot.scenario_id);
      }
      const settings = loaded.battery;
      setSettingsHealthInput(
        settings?.settings_health_source !== "analytics" && settings?.settings_health_pct != null
          ? String(settings.settings_health_pct)
          : "",
      );
      setDocumentedReplacement(false);
      setCorrelationFindings([]);
      setLastExportedReport(null);
      setLastExportedJson(null);
      setLastWholeReport(null);
      setActiveTab("overview");
      notify(
        `Loaded full report: ${loaded.region.product_family} (${loaded.region.region_code || "N/A"})`,
      );
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load saved report");
    } finally {
      setReportLoading(false);
    }
  };

  const handleLoadDemoShortlist = async () => {
    setShortlistLoading(true);
    setError(null);
    try {
      let latestScan: ScanResponse | null = null;
      for (const sid of SHORTLIST_DEMO_IDS) {
        latestScan = await runScan({
          mode: "demo",
          scenario_id: sid,
          settings_health_pct: Number(DEMO_DEFAULT_HEALTH[sid] ?? "94"),
          documented_replacement: false,
          target_profile: targetProfile,
        });
      }
      if (latestScan) {
        setScan(latestScan);
        setSavedReport(false);
        setScenarioId("avoid_hk_a3294_256");
        setSettingsHealthInput(DEMO_DEFAULT_HEALTH.avoid_hk_a3294_256);
        setDocumentedReplacement(false);
      }
      await refreshHistory();
      notify("Ranked 5 iPhone 16 Pro 256GB candidates");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load shortlist");
    } finally {
      setShortlistLoading(false);
    }
  };

  const handleExportReport = async () => {
    setExporting(true);
    try {
      const exported = await exportReport(notes, true, chargeTelemetry.summary);
      setLastExportedReport({
        filename: exported.filename,
        saved_path: exported.saved_path,
      });
      const blob = new Blob([exported.html], { type: "text/html;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = exported.filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      notify(
        exported.saved_path
          ? `Saved report: ${exported.saved_path}`
          : `Saved report: ${exported.filename}`,
      );
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Report export failed");
    } finally {
      setExporting(false);
    }
  };

  const handleExportJsonReport = async () => {
    setExportingJson(true);
    try {
      const exported = await exportJsonReport(notes, true, chargeTelemetry.summary);
      setLastExportedJson({
        filename: exported.filename,
        saved_path: exported.saved_path,
      });
      const blob = new Blob([exported.json_text], {
        type: "application/json;charset=utf-8",
      });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = exported.filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      notify(
        exported.saved_path
          ? `Saved AI JSON: ${exported.saved_path}`
          : `Saved AI JSON: ${exported.filename}`,
      );
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "JSON audit export failed");
    } finally {
      setExportingJson(false);
    }
  };

  const handleExportWholeReport = async () => {
    setExportingWhole(true);
    try {
      const exported = await exportWholeReport(notes, true, chargeTelemetry.summary);
      setLastWholeReport({
        html_filename: exported.html_filename,
        html_saved_path: exported.html_saved_path,
        json_filename: exported.json_filename,
        json_saved_path: exported.json_saved_path,
      });
      for (const item of [
        { name: exported.html_filename, text: exported.html, mime: "text/html;charset=utf-8" },
        { name: exported.json_filename, text: exported.json_text, mime: "application/json;charset=utf-8" },
      ]) {
        const blob = new Blob([item.text], { type: item.mime });
        const url = URL.createObjectURL(blob);
        const link = document.createElement("a");
        link.href = url;
        link.download = item.name;
        document.body.appendChild(link);
        link.click();
        link.remove();
        URL.revokeObjectURL(url);
      }
      notify(
        exported.html_saved_path
          ? `Saved Whole Report (HTML + AI JSON) to ${exported.html_saved_path}`
          : "Exported Whole Report (HTML + AI JSON)",
      );
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Whole report export failed");
    } finally {
      setExportingWhole(false);
    }
  };

  const handleOpenSavedReport = async (
    savedPath: string,
    action: "open" | "reveal" = "open",
  ) => {
    try {
      await openSavedReport(savedPath, action);
      notify(action === "reveal" ? `Revealed ${savedPath}` : `Opened ${savedPath}`);
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : "Failed to open report");
    }
  };

  const handleWhResult = (wh: WhCheckResult, updatedScore: BuyerScoreResult | null) => {
    setScan((prev) =>
      prev
        ? {
            ...prev,
            wh_check: wh,
            buyer_score: updatedScore ?? prev.buyer_score,
          }
        : prev,
    );
    void refreshHistory();
    notify("Wh comparison and buyer verdict updated");
  };

  const handleScoreUpdate = (score: BuyerScoreResult) => {
    setScan((prev) => (prev ? { ...prev, buyer_score: score } : prev));
    void refreshHistory();
  };

  const handleImportAdded = (
    report: ImportedVerificationReport,
    newCorrelation: Finding[],
    updatedScore: BuyerScoreResult | null,
  ) => {
    setCorrelationFindings((prev) => [...prev, ...newCorrelation]);
    setScan((prev) => {
      if (!prev) {
        return prev;
      }
      return {
        ...prev,
        imports: [...prev.imports, report],
        buyer_score: updatedScore ?? prev.buyer_score,
      };
    });
    void refreshHistory();
    notify(`Imported ${report.filename}`);
  };

  const handleClearHistory = async () => {
    try {
      const res = await clearHistory();
      setHistory(res.entries);
      notify("Cleared session comparison history");
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : "Failed to clear history");
    }
  };

  const navItems: Array<{
    id: NavTab;
    label: string;
    icon: React.ReactNode;
    severity?: Severity;
  }> = [
    { id: "overview", label: "Overview", icon: <Activity size={16} /> },
    {
      id: "identity",
      label: "M1 Identity & Region",
      icon: <ShieldCheck size={16} />,
      severity: scan?.region.overall_severity,
    },
    {
      id: "battery",
      label: "M2 Battery & Wh Lab",
      icon: <BatteryCharging size={16} />,
      severity: scan?.battery?.overall_severity,
    },
    {
      id: "panic",
      label: "M3 Panic Logs",
      icon: <FileWarning size={16} />,
      severity: scan?.panic.overall_severity,
    },
    {
      id: "security",
      label: "M4 Security & MDM",
      icon: <ShieldAlert size={16} />,
      severity: scan?.security.overall_severity,
    },
    { id: "checklist", label: "M5 Checklist & Import", icon: <ClipboardCheck size={16} /> },
    {
      id: "compare",
      label: `Compare (${history.filter((entry) => entry.source_mode === mode).length})`,
      icon: <GitCompare size={16} />,
    },
  ];

  const scanControlsBusy = loading || shortlistLoading || reportLoading;

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand-block">
          <div className="brand-mark">
            <img src={appIconUrl} alt="" className="brand-icon" />
          </div>
          <div>
            <h1 className="brand-title">iPhone Inspector</h1>
          </div>
        </div>

        <nav className="nav-list" aria-label="Inspection Modules">
          {navItems.map((item) => (
            <button
              key={item.id}
              type="button"
              className={`nav-btn ${activeTab === item.id ? "active" : ""}`}
              aria-current={activeTab === item.id ? "page" : undefined}
              onClick={() => setActiveTab(item.id)}
            >
              <span className="nav-btn-left">
                {item.icon}
                <span>{item.label}</span>
              </span>
              {item.severity && (
                <span
                  className={`nav-dot nav-dot-${item.severity}`}
                  title={`Module status: ${item.severity}`}
                  aria-label={`Status ${item.severity}`}
                />
              )}
            </button>
          ))}
        </nav>

        <div className="sidebar-footer">
          {chargeTelemetry.chargeTest.running && (
            <button
              type="button"
              className="charge-live-pill tabular mono"
              onClick={() => setActiveTab("battery")}
              title="Live USB Charge Test stays active across all tabs — click to open M2 Battery"
            >
              <Timer size={13} aria-hidden="true" />
              <span>
                Charge Test {String(Math.floor(chargeTelemetry.chargeTest.elapsedSec / 60)).padStart(2, "0")}:
                {String(chargeTelemetry.chargeTest.elapsedSec % 60).padStart(2, "0")}
                {chargeTelemetry.summary.edge_delta_soc_pct != null
                  ? ` (+${chargeTelemetry.summary.edge_delta_soc_pct}%)`
                  : ""}
              </span>
            </button>
          )}
          <div className="readonly-pill">
            <ShieldCheck size={14} /> Read-Only Mode Active
          </div>
          {usbService && (
            <div
              className={`badge ${usbService.available ? "badge-PASS" : "badge-CAUTION"}`}
              style={{ justifyContent: "flex-start", padding: "6px 10px", borderRadius: 7 }}
              title={usbService.detail}
            >
              <Usb size={13} />
              <span>
                Apple USB: {usbService.available ? "Running" : usbService.status}
              </span>
            </div>
          )}
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => setCreditsOpen(true)}
          >
            <BookOpen size={14} /> Credits &amp; Notices
          </button>
        </div>
      </aside>

      <div className="main-column">
        <header className="topbar">
          <div className="device-summary">
            <div>
              <h2 className="device-title">
                {scan
                  ? scan.region.product_family
                  : "Awaiting Device Scan"}
              </h2>
              <div className="device-meta mono">
                {scan && (
                  <>
                    <span>SN: {scan.snapshot.identity.serial_number || "Unknown"}</span>
                    <span>iOS {scan.snapshot.identity.product_version || "Unknown"}</span>
                  </>
                )}
              </div>
            </div>
            {scan && (
              <span className="badge badge-PENDING">
                {loading || scan.snapshot.source_mode !== mode
                  ? "Previous scan"
                  : savedReport ? "Saved report" : "Scan result"}
                {" · "}{scan.snapshot.source_mode.toUpperCase()}
              </span>
            )}
          </div>

          <div className="toolbar-controls topbar-controls">
            <select
              aria-label="Target Phone Profile"
              className="select-input"
              value={targetProfile}
              disabled={scanControlsBusy}
              onChange={(e) => handleTargetProfileChange(e.target.value as TargetProfile)}
              title="Enforce model & 256GB storage checks for your target purchase"
            >
              <option value="iphone16pro_256">Target: 16 Pro 256GB</option>
              <option value="any">Target: Any iPhone</option>
            </select>

            <div className="segmented" role="group" aria-label="Device Source Mode">
              <button
                type="button"
                className={mode === "demo" ? "active" : ""}
                aria-pressed={mode === "demo"}
                disabled={scanControlsBusy}
                onClick={() => handleModeChange("demo")}
              >
                Demo
              </button>
              <button
                type="button"
                className={mode === "usb" ? "active" : ""}
                aria-pressed={mode === "usb"}
                disabled={scanControlsBusy}
                onClick={() => handleModeChange("usb")}
                title={
                  usbAvailable
                    ? "Inspect USB-connected iPhone"
                    : "USB provider unavailable"
                }
              >
                USB
              </button>
            </div>

            {mode === "demo" && (
              <select
                aria-label="Demo Scenario"
                className="select-input"
                value={scenarioId}
                disabled={scanControlsBusy}
                onChange={(e) => handleScenarioChange(e.target.value)}
              >
                {scenarios.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.label}
                  </option>
                ))}
              </select>
            )}

            <button
              type="button"
              className="btn btn-primary btn-sm scan-button"
              disabled={scanControlsBusy}
              onClick={() =>
                void executeScan({
                  targetMode: mode,
                  targetScenario: scenarioId,
                  healthPctText: mode === "usb" ? "" : settingsHealthInput,
                  replacement: mode === "usb" ? false : documentedReplacement,
                  profile: targetProfile,
                  newUsbCandidate: mode === "usb",
                })
              }
            >
              <RefreshCw size={14} /> {loading ? "Scanning..." : "Scan"}
            </button>
          </div>
        </header>

        <main className="content-area">
          {error && (
            <div className="banner banner-error" role="alert">
              <div>
                <strong>Scan Error:</strong> {error}
              </div>
            </div>
          )}

          {scan && activeTab === "overview" && (
            <OverviewTab
              key={scan.snapshot.captured_at}
              scan={scan}
              onNavigateTab={setActiveTab}
              onExportReport={() => void handleExportReport()}
              onExportJson={() => void handleExportJsonReport()}
              exporting={exporting}
              exportingJson={exportingJson}
              lastExportedReport={lastExportedReport}
              lastExportedJson={lastExportedJson}
              onOpenReport={(path, action) => void handleOpenSavedReport(path, action)}
              onNotify={notify}
            />
          )}

          {scan && activeTab === "identity" && (
            <IdentityTab
              identity={scan.snapshot.identity}
              region={scan.region}
              onConfirmANumber={handleConfirmANumber}
              onNotify={notify}
            />
          )}

          {scan && activeTab === "battery" && (
            <BatteryTab
              mode={mode}
              productType={scan.snapshot.identity.product_type}
              battery={scan.battery}
              rawBattery={scan.snapshot.battery}
              analyticsBattery={scan.analytics_battery ?? null}
              settingsHealthInput={settingsHealthInput}
              documentedReplacement={documentedReplacement}
              applyingContext={loading}
              onApplyBatteryContext={handleApplyBatteryContext}
              presets={presets}
              whCheck={scan.wh_check}
              onWhCheckResult={handleWhResult}
              liveAvailable={liveAvailable}
              chargeTelemetry={chargeTelemetry}
            />
          )}

          {scan && activeTab === "panic" && (
            <PanicTab
              panic={scan.panic}
              analyticsLogs={scan.snapshot.analytics_logs ?? []}
              analyticsBattery={scan.analytics_battery ?? null}
            />
          )}

          {scan && activeTab === "security" && (
            <SecurityTab
              security={scan.security}
              profiles={scan.snapshot.profiles}
              onRunWithStix2={(stix2Json) =>
                void executeScan({
                  targetMode: mode,
                  targetScenario: scenarioId,
                  healthPctText: settingsHealthInput,
                  replacement: documentedReplacement,
                  profile: targetProfile,
                  stix2Json,
                  udid: mode === "usb" ? scan.snapshot.identity.udid : undefined,
                })
              }
            />
          )}

          {scan && activeTab === "checklist" && (
            <ChecklistImportTab
              buyerScore={scan.buyer_score}
              imports={scan.imports}
              correlationFindings={correlationFindings}
              notes={notes}
              onNotesChange={setNotes}
              onScoreUpdate={handleScoreUpdate}
              onImportAdded={handleImportAdded}
              onExportReport={() => void handleExportReport()}
              onExportJson={() => void handleExportJsonReport()}
              exporting={exporting}
              exportingJson={exportingJson}
              lastExportedReport={lastExportedReport}
              lastExportedJson={lastExportedJson}
              onNotify={notify}
            />
          )}

          {activeTab === "compare" && (
            <SessionCompareTab
              mode={mode}
              entries={history}
              loadingShortlist={shortlistLoading}
              scanningUsb={loading}
              hasActiveScan={Boolean(scan)}
              exportingWhole={exportingWhole}
              lastWholeReport={lastWholeReport}
              onScanUsbNow={() =>
                void executeScan({
                  targetMode: "usb",
                  targetScenario: scenarioId,
                  healthPctText: "",
                  replacement: false,
                  profile: targetProfile,
                  newUsbCandidate: true,
                  stayOnCurrentTab: true,
                })
              }
              onExportWholeReport={() => void handleExportWholeReport()}
              onOpenReport={(path, action) => void handleOpenSavedReport(path, action)}
              onLoadEntry={handleLoadHistoryEntry}
              onLoadDemoShortlist={handleLoadDemoShortlist}
              onClearHistory={handleClearHistory}
            />
          )}

          {scan && (() => {
            const idx = navItems.findIndex((item) => item.id === activeTab);
            const prevItem = idx > 0 ? navItems[idx - 1] : null;
            const nextItem = idx >= 0 && idx < navItems.length - 1 ? navItems[idx + 1] : null;
            return (
              <nav className="step-footer-nav" aria-label="Step-by-step inspection navigation">
                <div>
                  {prevItem ? (
                    <button
                      type="button"
                      className="btn btn-sm"
                      onClick={() => setActiveTab(prevItem.id)}
                    >
                      <ArrowLeft size={14} aria-hidden="true" /> Previous: {prevItem.label}
                    </button>
                  ) : (
                    <span className="step-footer-status">Start of guided inspection</span>
                  )}
                </div>
                <span className="step-footer-status tabular">
                  Step {idx + 1} of {navItems.length}
                </span>
                <div>
                  {nextItem ? (
                    <button
                      type="button"
                      className="btn btn-primary btn-sm"
                      onClick={() => setActiveTab(nextItem.id)}
                    >
                      Next: {nextItem.label} <ArrowRight size={14} aria-hidden="true" />
                    </button>
                  ) : (
                    <span className="step-footer-status">Final stage: Export Whole Report above</span>
                  )}
                </div>
              </nav>
            );
          })()}
        </main>
      </div>

      <CreditsModal open={creditsOpen} onClose={() => setCreditsOpen(false)} />
      {toast && (
        <div className="toast" role="status">
          {toast}
        </div>
      )}
    </div>
  );
}
