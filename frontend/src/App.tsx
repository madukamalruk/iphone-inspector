import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  BatteryCharging,
  BookOpen,
  ClipboardCheck,
  FileWarning,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Smartphone,
  Usb,
} from "lucide-react";
import {
  confirmANumber,
  exportReport,
  fetchHealth,
  fetchScenarios,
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
import type {
  BatteryPreset,
  BuyerScoreResult,
  Finding,
  ImportedVerificationReport,
  MockScenarioInfo,
  ScanResponse,
  UsbServiceStatus,
  WhCheckResult,
} from "./types";

type NavTab = "overview" | "identity" | "battery" | "panic" | "security" | "checklist";

export function App() {
  const [activeTab, setActiveTab] = useState<NavTab>("overview");
  const [mode, setMode] = useState<"usb" | "demo">("demo");
  const [usbAvailable, setUsbAvailable] = useState(false);
  const [usbService, setUsbService] = useState<UsbServiceStatus | null>(null);
  const [scenarios, setScenarios] = useState<MockScenarioInfo[]>([]);
  const [presets, setPresets] = useState<Record<string, BatteryPreset>>({});
  const [scenarioId, setScenarioId] = useState("clean_au_a3293");
  const [settingsHealthInput, setSettingsHealthInput] = useState("94");
  const [documentedReplacement, setDocumentedReplacement] = useState(false);
  const [scan, setScan] = useState<ScanResponse | null>(null);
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

  const executeScan = useCallback(
    async (opts: {
      targetMode: "usb" | "demo";
      targetScenario: string;
      healthPctText: string;
      replacement: boolean;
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
          stix2_json: opts.stix2Json ?? null,
        });
        setScan(result);
        setCorrelationFindings([]);
        setLastExportedReport(null);
      } catch (err: unknown) {
        setError(err instanceof Error ? err.message : "Scan failed");
      } finally {
        setLoading(false);
      }
    },
    [],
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
    const defaultHealth = nextScenario === "clean_au_a3293" ? "94" : "99";
    setSettingsHealthInput(defaultHealth);
    void executeScan({
      targetMode: "demo",
      targetScenario: nextScenario,
      healthPctText: defaultHealth,
      replacement: documentedReplacement,
    });
  };

  const handleModeChange = (nextMode: "usb" | "demo") => {
    setMode(nextMode);
    const nextHealth =
      nextMode === "usb"
        ? ""
        : scenarioId === "clean_au_a3293"
          ? "94"
          : "99";
    setSettingsHealthInput(nextHealth);
    void executeScan({
      targetMode: nextMode,
      targetScenario: scenarioId,
      healthPctText: nextHealth,
      replacement: documentedReplacement,
    });
  };

  const handleConfirmANumber = async (aNumber: string) => {
    setError(null);
    try {
      const updated = await confirmANumber(aNumber);
      setScan(updated);
      notify(
        aNumber
          ? `Confirmed A-number ${aNumber.toUpperCase()}`
          : "Cleared manual A-number override",
      );
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to confirm A-number");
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
    notify("Wh comparison and buyer verdict updated");
  };

  const handleScoreUpdate = (score: BuyerScoreResult) => {
    setScan((prev) => (prev ? { ...prev, buyer_score: score } : prev));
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
    notify(`Imported ${report.filename}`);
  };

  const navItems: Array<{ id: NavTab; label: string; icon: React.ReactNode }> = [
    { id: "overview", label: "Overview", icon: <Activity size={16} /> },
    { id: "identity", label: "M1 Identity & Region", icon: <ShieldCheck size={16} /> },
    { id: "battery", label: "M2 Battery & Wh Lab", icon: <BatteryCharging size={16} /> },
    { id: "panic", label: "M3 Panic Logs", icon: <FileWarning size={16} /> },
    { id: "security", label: "M4 Security & MDM", icon: <ShieldAlert size={16} /> },
    { id: "checklist", label: "M5 Checklist & Import", icon: <ClipboardCheck size={16} /> },
  ];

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

            <label
              className="device-meta"
              style={{ gap: 6 }}
              title="Enter the Maximum Capacity % shown in iPhone Settings -> Battery -> Battery Health & Charging"
            >
              <span>Settings %</span>
              <input
                type="number"
                min="1"
                max="100"
                placeholder={mode === "usb" ? "Enter %" : "94"}
                aria-label="Settings Battery Health Percent"
                className="text-input tabular"
                style={{ width: 76 }}
                value={settingsHealthInput}
                onChange={(e) => setSettingsHealthInput(e.target.value)}
              />
            </label>

            <label className="device-meta" style={{ gap: 5, cursor: "pointer" }}>
              <input
                type="checkbox"
                checked={documentedReplacement}
                onChange={(e) => setDocumentedReplacement(e.target.checked)}
              />
              <span>Apple Battery Receipt</span>
            </label>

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
                })
              }
            >
              <RefreshCw size={14} /> {loading ? "Scanning..." : "Scan"}
            </button>
          </div>
        </header>

        <main className="content-area">
          {mode === "usb" && !settingsHealthInput.trim() && (
            <div className="banner banner-info">
              <div>
                <strong>Settings Battery Health % not entered:</strong> Open{" "}
                <span className="mono">
                  Settings -&gt; Battery -&gt; Battery Health &amp; Charging
                </span>{" "}
                on the iPhone and enter the displayed percentage above, then click{" "}
                <strong>Scan</strong> to compare against raw AppleSmartBattery capacity.
              </div>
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
              presets={presets}
              whCheck={scan.wh_check}
              onWhCheckResult={handleWhResult}
            />
          )}

          {scan && activeTab === "panic" && <PanicTab panic={scan.panic} />}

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
