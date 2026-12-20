import { Copy, ExternalLink, ShieldCheck } from "lucide-react";
import type { DeviceIdentity, RegionAssessment } from "../types";
import { SeverityBadge } from "./Badge";

interface Props {
  identity: DeviceIdentity;
  region: RegionAssessment;
  onNotify: (message: string) => void;
}

export function IdentityTab({ identity, region, onNotify }: Props) {
  const copyText = async (label: string, text: string) => {
    if (!text) {
      onNotify(`${label} unavailable`);
      return;
    }
    try {
      await navigator.clipboard.writeText(text);
      onNotify(`Copied ${label}`);
    } catch {
      onNotify(`Clipboard blocked — copy manually: ${text}`);
    }
  };

  return (
    <>
      <div className="panel">
        <div className="panel-header">
          <h2 className="panel-title">
            <ShieldCheck size={16} /> M1 Identity, Region &amp; Scam Guard
          </h2>
          <SeverityBadge severity={region.overall_severity} />
        </div>

        <div className="kv-grid">
          <div className="kv-row">
            <span className="kv-label">Marketing Name</span>
            <span className="kv-value">
              {region.product_family} ({identity.product_type || "N/A"})
            </span>
          </div>
          <div className="kv-row">
            <span className="kv-label">Regulatory A-Number</span>
            <span className="kv-value mono">
              {region.a_number || "N/A"} — {region.a_number_region}
            </span>
          </div>
          <div className="kv-row">
            <span className="kv-label">Model &amp; Region Suffix</span>
            <span className="kv-value mono">
              {identity.model_number || "N/A"} ({region.region_code || "N/A"} · {region.region_name})
            </span>
          </div>
          <div className="kv-row">
            <span className="kv-label">SIM Hardware Spec</span>
            <span className="kv-value">{region.sim_hardware}</span>
          </div>
          <div className="kv-row">
            <span className="kv-label">Serial Number</span>
            <span className="kv-value mono">{identity.serial_number || "N/A"}</span>
          </div>
          <div className="kv-row">
            <span className="kv-label">IMEI / IMEI2</span>
            <span className="kv-value mono">
              {identity.imei || "N/A"} / {identity.imei2 || "N/A"}
            </span>
          </div>
          <div className="kv-row">
            <span className="kv-label">iOS / Build</span>
            <span className="kv-value mono">
              {identity.product_version || "N/A"} ({identity.build_version || "N/A"})
            </span>
          </div>
          <div className="kv-row">
            <span className="kv-label">Storage &amp; Color</span>
            <span className="kv-value">
              {identity.total_disk_capacity_bytes
                ? `${Math.round(identity.total_disk_capacity_bytes / 1024 ** 3)} GB`
                : "N/A"}{" "}
              · {identity.device_color || "N/A"}
            </span>
          </div>
          <div className="kv-row">
            <span className="kv-label">Supervised (IsSupervised)</span>
            <span className="kv-value">
              {region.is_supervised ? "YES — HARD STOP" : "No"}
            </span>
          </div>
          <div className="kv-row">
            <span className="kv-label">Carrier Lock Hint</span>
            <span className="kv-value">{identity.carrier_lock_hint || "N/A"}</span>
          </div>
        </div>

        <div className="toolbar-controls" style={{ marginTop: 14 }}>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() => void copyText("Serial Number", identity.serial_number)}
          >
            <Copy size={13} /> Copy Serial
          </button>
          <button
            type="button"
            className="btn btn-sm"
            onClick={() =>
              void copyText(`TRCSL SMS (${region.trcsl_sms_number})`, region.trcsl_sms_text)
            }
          >
            <Copy size={13} /> Copy TRCSL 1909 SMS
          </button>
          <a
            className="btn btn-sm"
            href={region.check_coverage_url}
            target="_blank"
            rel="noreferrer"
          >
            <ExternalLink size={13} /> Open checkcoverage.apple.com
          </a>
        </div>
      </div>

      <div className="panel">
        <h3 className="panel-title" style={{ marginBottom: 10 }}>
          Region &amp; Lock Evaluation Findings
        </h3>
        <div className="table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Severity</th>
                <th>Code</th>
                <th>Finding</th>
              </tr>
            </thead>
            <tbody>
              {region.findings.map((f, idx) => (
                <tr key={`${f.code}-${idx}`}>
                  <td>
                    <SeverityBadge severity={f.severity} />
                  </td>
                  <td className="mono">{f.code}</td>
                  <td>
                    <strong>{f.title}</strong>
                    <div className="brand-sub">{f.detail}</div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <h3 className="panel-title" style={{ marginTop: 16, marginBottom: 8 }}>
          Physical Cross-Check Prompts
        </h3>
        <ul style={{ margin: 0, paddingLeft: 18 }}>
          {region.cross_check_prompts.map((prompt) => (
            <li key={prompt} style={{ marginBottom: 4 }}>
              {prompt}
            </li>
          ))}
        </ul>
      </div>
    </>
  );
}
