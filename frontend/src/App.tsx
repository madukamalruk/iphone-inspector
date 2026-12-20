import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  BatteryCharging,
  BookOpen,
  ClipboardCheck,
  FileWarning,
  GitCompare,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Smartphone,
  Usb,
} from "lucide-react";
import {
  clearHistory,
  confirmANumber,
  exportReport,
  fetchHealth,
  fetchHistory,
  fetchScenarios,
  loadHistoryEntry,
  openSavedReport,
  runScan,
} from "./api";
import { VerdictBadge } from "./components/Badge";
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
  const [history, setHistory] = useState<SessionComparisonEntry[]>([]);
  const [shortlistLoading, setShortlistLoading] = useState(false);
  const [correlationFindings, setCorrelationFindings] = useState<Finding[]>([]);
  const [lastExportedReport, setLastExportedReport] = useState<{
    filename: string;
    saved_path: string | null;
  } | null>(null);
  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notes, setNotes] = useState("");
  const [creditsOpen, setCreditsOpen] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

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
    }) => {
      setLoading(true);
      setError(null);
      try {
        const parsedHealth = opts.healthPctText.trim()
          ? Number(opts.healthPctText)
          : null;
        const result = await runScan({
          mode: opts.targetMode,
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
        setCorrelationFindings([]);
        setLastExportedReport(null);
        await refreshHistory();
      } catch (err: unknown) {
        setError(err instanceof Error ? err.message : "Scan failed");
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

  const handleScenarioChange = (nextScenario: string) => {
    setScenarioId(nextScenario);
    const defaultHealth = DEMO_DEFAULT_HEALTH[nextScenario] ?? "94";
    setSettingsHealthInput(defaultHealth);
    void executeScan({
      targetMode: "demo",
      targetScenario: nextScenario,
      healthPctText: defaultHealth,
      replacement: documentedReplacement,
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
    void executeScan({
      targetMode: nextMode,
      targetScenario: scenarioId,
      healthPctText: nextHealth,
      replacement: documentedReplacement,
      profile: targetProfile,
    });
  };

  const handleTargetProfileChange = (nextProfile: TargetProfile) => {
    setTargetProfile(nextProfile);
    void executeScan({
      targetMode: mode,
      targetScenario: scenarioId,
      healthPctText: settingsHealthInput,
      replacement: documentedReplacement,
      profile: nextProfile,
    });
  };

  const handleApplyBatteryContext = async (
    nextHealthPctText: string,
    nextReplacement: boolean,
  ) => {
    setSettingsHealthInput(nextHealthPctText);
    setDocumentedReplacement(nextReplacement);
    await executeScan({
      targetMode: mode,
      targetScenario: scenarioId,
      healthPctText: nextHealthPctText,
      replacement: nextReplacement,
      profile: targetProfile,
    });
    notify("Battery comparison re-evaluated");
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
    setError(null);
    try {
      const loaded = await loadHistoryEntry(entryId);
      setScan(loaded);
      if (loaded.snapshot.source_mode === "demo" && loaded.snapshot.scenario_id) {
        setScenarioId(loaded.snapshot.scenario_id);
      }
      if (loaded.battery?.settings_health_pct != null) {
        setSettingsHealthInput(String(loaded.battery.settings_health_pct));
      }
      setCorrelationFindings([]);
      setLastExportedReport(null);
      setActiveTab("overview");
      notify(
        `Loaded full report: ${loaded.region.product_family} (${loaded.region.region_code || "N/A"})`,
      );
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load saved report");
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
        setScenarioId("avoid_hk_a3294_256");
        setSettingsHealthInput(DEMO_DEFAULT_HEALTH.avoid_hk_a3294_256);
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
      const exported = await exportReport(notes, true);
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

  const handleOpenSavedReport = async (savedPath: string) => {
    try {
      await openSavedReport(savedPath, "open");
      notify(`Opened ${savedPath}`);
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
      label: `Compare (${history.length})`,
      icon: <GitCompare size={16} />,
    },
  ];

  const showSettingsPrompt =
    mode === "usb" &&
    !settingsHealthInput.trim() &&
    scan?.battery?.settings_health_source !== "analytics";

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand-block">
          <div className="brand-mark">
            <Smartphone size={18} />
          </div>
          <div>
            <h1 className="brand-title">iPhone Inspector</h1>
            <div className="brand-sub">Pre-Purchase Diagnostics</div>
          </div>
        </div>

        <nav className="nav-list" aria-label="Inspection Modules">
          {navItems.map((item) => (
            <button
              key={item.id}
              type="button"
              className={`nav-btn ${activeTab === item.id ? "active" : ""}`}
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
                  ? `${scan.region.product_family} · ${scan.region.a_number || "N/A"} (${scan.region.region_code || "N/A"})`
                  : "Awaiting Device Scan"}
              </h2>
              <div className="device-meta mono">
                <span>SN: {scan?.snapshot.identity.serial_number || "—"}</span>
                <span>IMEI: {scan?.snapshot.identity.imei || "—"}</span>
                <span>iOS {scan?.snapshot.identity.product_version || "—"}</span>
              </div>
            </div>
            {scan && <VerdictBadge verdict={scan.buyer_score.verdict} />}
          </div>

          <div className="toolbar-controls">
            <select
              aria-label="Target Phone Profile"
              className="select-input"
              value={targetProfile}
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
                onClick={() => handleModeChange("demo")}
              >
                Demo
              </button>
              <button
                type="button"
                className={mode === "usb" ? "active" : ""}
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
              className="btn btn-primary btn-sm"
              disabled={loading}
              onClick={() =>
                void executeScan({
                  targetMode: mode,
                  targetScenario: scenarioId,
                  healthPctText: settingsHealthInput,
                  replacement: documentedReplacement,
                  profile: targetProfile,
                })
              }
            >
              <RefreshCw size={14} /> {loading ? "Scanning..." : "Scan"}
            </button>
          </div>
        </header>

        <main className="content-area">
          {showSettingsPrompt && (
            <div className="banner banner-info">
              <div>
                <strong>Settings Battery Health % not entered:</strong> Open{" "}
                <span className="mono">
                  Settings -&gt; Battery -&gt; Battery Health &amp; Charging
                </span>{" "}
                on the iPhone and enter the displayed percentage in{" "}
                <strong>M2 Battery &amp; Wh Lab</strong> to cross-check raw AppleSmartBattery capacity.
              </div>
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => setActiveTab("battery")}
              >
                Enter in M2 Battery
              </button>
            </div>
          )}

          {error && (
            <div className="banner banner-error" role="alert">
              <div>
                <strong>Scan Error:</strong> {error}
              </div>
            </div>
          )}

          {scan && activeTab === "overview" && (
            <OverviewTab
              scan={scan}
              onNavigateTab={setActiveTab}
              onExportReport={() => void handleExportReport()}
              exporting={exporting}
              lastExportedReport={lastExportedReport}
              onOpenReport={(path) => void handleOpenSavedReport(path)}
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
              scenarioId={scenarioId}
              udid={scan.snapshot.identity.udid}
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
              exporting={exporting}
              lastExportedReport={lastExportedReport}
              onNotify={notify}
            />
          )}

          {activeTab === "compare" && (
            <SessionCompareTab
              mode={mode}
              entries={history}
              loadingShortlist={shortlistLoading}
              onLoadEntry={handleLoadHistoryEntry}
              onLoadDemoShortlist={handleLoadDemoShortlist}
              onClearHistory={handleClearHistory}
            />
          )}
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
