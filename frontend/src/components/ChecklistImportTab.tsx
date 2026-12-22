import { useRef, useState } from "react";
import { ClipboardCheck, Download, ExternalLink, FileJson, FolderOpen, Upload } from "lucide-react";
import { importArtifact, openSavedReport, updateChecklist } from "../api";
import type {
  BuyerScoreResult,
  ChecklistStatus,
  Finding,
  ImportedVerificationReport,
} from "../types";
import { ChecklistBadge, SeverityBadge, VerdictBadge } from "./Badge";

interface Props {
  buyerScore: BuyerScoreResult;
  imports: ImportedVerificationReport[];
  correlationFindings: Finding[];
  notes: string;
  onNotesChange: (notes: string) => void;
  onScoreUpdate: (score: BuyerScoreResult) => void;
  onImportAdded: (
    report: ImportedVerificationReport,
    correlationFindings: Finding[],
    updatedScore: BuyerScoreResult | null,
  ) => void;
  onExportReport: () => void;
  onExportJson: () => void;
  exporting: boolean;
  exportingJson: boolean;
  lastExportedReport: { filename: string; saved_path: string | null } | null;
  lastExportedJson: { filename: string; saved_path: string | null } | null;
  onNotify: (message: string) => void;
}

const MANUAL_OPTIONS: ChecklistStatus[] = ["PASS", "CAUTION", "FAIL", "NA"];

export function ChecklistImportTab({
  buyerScore,
  imports,
  correlationFindings,
  notes,
  onNotesChange,
  onScoreUpdate,
  onImportAdded,
  onExportReport,
  onExportJson,
  exporting,
  exportingJson,
  lastExportedReport,
  lastExportedJson,
  onNotify,
}: Props) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [dragging, setDragging] = useState(false);
  const [importError, setImportError] = useState<string | null>(null);

  const handleToggle = async (stageId: string, status: ChecklistStatus) => {
    try {
      const updated = await updateChecklist({ [stageId]: status });
      onScoreUpdate(updated);
    } catch (err: unknown) {
      setImportError(
        err instanceof Error ? err.message : "Failed to update checklist",
      );
    }
  };

  const processFile = async (file: File) => {
    setImportError(null);
    try {
      const content = await file.text();
      const response = await importArtifact(file.name, content);
      onImportAdded(response.report, response.correlation_findings, response.buyer_score);
    } catch (err: unknown) {
      setImportError(err instanceof Error ? err.message : "Import failed");
    }
  };

  const handleOpenSaved = async (savedPath: string | null | undefined, action: "open" | "reveal") => {
    if (!savedPath) {
      return;
    }
    try {
      await openSavedReport(savedPath, action);
      onNotify(action === "open" ? "Opened saved report" : "Revealed file in Explorer");
    } catch (err: unknown) {
      setImportError(
        err instanceof Error ? err.message : "Unable to open saved report",
      );
    }
  };

  return (
    <>
      <div className="panel">
        <div className="panel-header">
          <h2 className="panel-title">
            <ClipboardCheck size={16} /> M5 30-Minute Buyer Checklist
          </h2>
          <div className="toolbar-controls">
            <span className="tabular mono">
              {buyerScore.score}/100 ({buyerScore.completed_count}/13)
            </span>
            <VerdictBadge verdict={buyerScore.verdict} />
          </div>
        </div>

        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>#</th>
                <th>Stage</th>
                <th>Weight</th>
                <th>Status</th>
                <th>Action / Auto Result</th>
              </tr>
            </thead>
            <tbody>
              {buyerScore.items.map((item) => (
                <tr key={item.id}>
                  <td className="tabular mono">{item.order}</td>
                  <td>
                    <strong>{item.title}</strong>
                    <div className="brand-sub">{item.note}</div>
                  </td>
                  <td className="tabular mono">{item.weight}</td>
                  <td>
                    <ChecklistBadge status={item.status} />
                  </td>
                  <td>
                    {item.kind === "auto" ? (
                      <span className="brand-sub">Auto-verified</span>
                    ) : (
                      <div className="toolbar-controls">
                        {MANUAL_OPTIONS.map((opt) => (
                          <button
                            key={opt}
                            type="button"
                            className={`btn btn-sm ${
                              item.status === opt ? "btn-primary" : ""
                            }`}
                            onClick={() => void handleToggle(item.id, opt)}
                          >
                            {opt}
                          </button>
                        ))}
                      </div>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="panel">
        <div className="panel-header">
          <h3 className="panel-title">
            <Upload size={16} /> Import External Logs &amp; Reports (.ips, 3uTools, iMazing)
          </h3>
        </div>

        <div
          className={`dropzone ${dragging ? "dragging" : ""}`}
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            const file = e.dataTransfer.files?.[0];
            if (file) {
              void processFile(file);
            }
          }}
          onClick={() => fileInputRef.current?.click()}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") {
              fileInputRef.current?.click();
            }
          }}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".ips,.synced,.panic,.txt,.html,.htm,.csv,.json"
            style={{ display: "none" }}
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) {
                void processFile(file);
              }
              e.target.value = "";
            }}
          />
          <strong>Drop 3uTools (.txt/.html/.json), iMazing (.csv/.json), or .ips file here</strong>
          <div className="brand-sub" style={{ marginTop: 4 }}>
            Or click to browse local diagnostic exports for Serial/IMEI cross-correlation
          </div>
        </div>

        {importError && (
          <div className="banner banner-error" style={{ marginTop: 12 }}>
            {importError}
          </div>
        )}

        {correlationFindings.length > 0 && (
          <div style={{ marginTop: 12 }}>
            {correlationFindings.map((f, idx) => (
              <div
                key={`${f.code}-${idx}`}
                className={`banner ${
                  f.severity === "HARD_STOP" ? "banner-hard-stop" : "banner-info"
                }`}
                style={{ marginBottom: 8 }}
              >
                <div>
                  <strong>{f.title}</strong>
                  <div>{f.detail}</div>
                </div>
                <SeverityBadge severity={f.severity} />
              </div>
            ))}
          </div>
        )}

        {imports.length > 0 && (
          <div className="table-wrap" style={{ marginTop: 12 }}>
            <table className="data-table">
              <thead>
                <tr>
                  <th>File</th>
                  <th>Format</th>
                  <th>Serial</th>
                  <th>Severity</th>
                  <th>Summary</th>
                </tr>
              </thead>
              <tbody>
                {imports.map((imp, idx) => (
                  <tr key={`${imp.filename}-${idx}`}>
                    <td className="mono">{imp.filename}</td>
                    <td className="mono">{imp.source_format}</td>
                    <td className="mono">{imp.serial_number || "N/A"}</td>
                    <td>
                      <SeverityBadge severity={imp.overall_severity} />
                    </td>
                    <td>
                      Score: {imp.verification_score ?? "N/A"} · Changed:{" "}
                      {imp.changed_parts.length ? imp.changed_parts.join(", ") : "None"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="panel">
        <div className="panel-header">
          <h3 className="panel-title">Inspector Notes &amp; Report Export</h3>
          <div className="toolbar-controls">
            <button
              type="button"
              className="btn btn-primary"
              onClick={onExportReport}
              disabled={exporting}
            >
              <Download size={14} />{" "}
              {exporting ? "Saving Report..." : "Export Standalone HTML / Print-PDF"}
            </button>
            <button
              type="button"
              className="btn"
              onClick={onExportJson}
              disabled={exportingJson}
              title="Export complete JSON audit bundle (identity, M1-M4, telemetry, charge test, shortlist) for AI agent verification"
            >
              <FileJson size={14} />{" "}
              {exportingJson ? "Saving JSON..." : "Export AI Audit JSON"}
            </button>
            {lastExportedReport?.saved_path && (
              <>
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => void handleOpenSaved(lastExportedReport.saved_path, "open")}
                >
                  <ExternalLink size={14} /> Open HTML
                </button>
                <button
                  type="button"
                  className="btn btn-sm"
                  onClick={() => void handleOpenSaved(lastExportedReport.saved_path, "reveal")}
                >
                  <FolderOpen size={14} /> Reveal HTML
                </button>
              </>
            )}
            {lastExportedJson?.saved_path && (
              <button
                type="button"
                className="btn btn-sm"
                onClick={() => void handleOpenSaved(lastExportedJson.saved_path, "reveal")}
              >
                <FolderOpen size={14} /> Reveal JSON
              </button>
            )}
          </div>
        </div>

        {(lastExportedReport?.saved_path || lastExportedJson?.saved_path) && (
          <div className="banner banner-info" style={{ marginBottom: 12 }}>
            <div>
              {lastExportedReport?.saved_path && (
                <div>
                  <strong>Saved HTML:</strong>{" "}
                  <span className="mono">{lastExportedReport.saved_path}</span>
                </div>
              )}
              {lastExportedJson?.saved_path && (
                <div>
                  <strong>Saved AI JSON:</strong>{" "}
                  <span className="mono">{lastExportedJson.saved_path}</span>
                </div>
              )}
            </div>
          </div>
        )}

        <div className="field">
          <label htmlFor="inspector-notes">Shop / Seller Notes (Included in Report)</label>
          <textarea
            id="inspector-notes"
            rows={3}
            className="textarea-input"
            placeholder="Record physical screw check, True Tone, seller invoice details..."
            value={notes}
            onChange={(e) => onNotesChange(e.target.value)}
          />
        </div>
      </div>
    </>
  );
}
