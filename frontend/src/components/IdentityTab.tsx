import { useEffect, useState } from "react";
import { Check, Copy, ExternalLink, ShieldCheck } from "lucide-react";
import type { DeviceIdentity, RegionAssessment } from "../types";
import { SeverityBadge } from "./Badge";
import { InfoTip } from "./InfoTip";

interface Props {
  identity: DeviceIdentity;
  region: RegionAssessment;
  onConfirmANumber: (aNumber: string) => Promise<void>;
  onNotify: (message: string) => void;
}

function fallbackCopy(text: string): boolean {
  const textarea = document.createElement("textarea");
  textarea.value = text;
  textarea.setAttribute("readonly", "");
  textarea.style.position = "fixed";
  textarea.style.opacity = "0";
  document.body.appendChild(textarea);
  textarea.select();
  let copied = false;
  try {
    copied = document.execCommand("copy");
  } catch {
    copied = false;
  }
  textarea.remove();
  return copied;
}

const SOURCE_LABELS: Record<string, { label: string; badge: string }> = {
  lockdown: { label: "Lockdown", badge: "badge-PASS" },
  manual: { label: "Confirmed", badge: "badge-PASS" },
  inferred: { label: "Inferred", badge: "badge-INFO" },
  missing: { label: "Missing", badge: "badge-CAUTION" },
};

const TIER_LABELS: Record<string, { label: string; badge: string }> = {
  TIER_1_BEST: { label: "Tier 1 Best", badge: "badge-PASS" },
  TIER_2_ACCEPTABLE: { label: "Tier 2 Acceptable", badge: "badge-INFO" },
  CAUTION_VERIFY: { label: "Verify", badge: "badge-CAUTION" },
  AVOID: { label: "Avoid Region", badge: "badge-AVOID" },
};

export function IdentityTab({ identity, region, onConfirmANumber, onNotify }: Props) {
  const [manualANumber, setManualANumber] = useState(region.a_number || "");
  const [confirming, setConfirming] = useState(false);

  useEffect(() => {
    setManualANumber(region.a_number || "");
  }, [region.a_number, identity.udid]);

  const copyText = async (label: string, text: string) => {
    if (!text) {
      onNotify(`${label} unavailable`);
      return;
    }
    try {
      await navigator.clipboard.writeText(text);
      onNotify(`Copied ${label}`);
    } catch {
      if (fallbackCopy(text)) {
        onNotify(`Copied ${label}`);
      } else {
        onNotify(`Clipboard blocked — copy manually: ${text}`);
      }
    }
  };

  const handleConfirm = async (e: React.FormEvent) => {
    e.preventDefault();
    setConfirming(true);
    try {
      await onConfirmANumber(manualANumber.trim());
    } finally {
      setConfirming(false);
    }
  };

  return (
    <>
      <div className="panel priority-card">
        <div className="panel-header">
          <h2 className="panel-title">
            <ShieldCheck size={16} /> M1 Identity, Region &amp; Scam Guard
            <InfoTip
              label="M1 Region & Identity info"
              text="Verifies genuine Apple region (avoid LL/A cut-SIM housing swaps and CH/A or ZP/A units missing eSIM/FaceTime), origin prefix (M=New, N=Replacement, 3=Demo), and TRCSL IMEI registration readiness."
            />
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
            <span className="kv-label">
              Regulatory A-Number
              <InfoTip
                label="A-number info"
                text="iOS 17+ hides RegulatoryModelNumber over USB lockdown on many phones. Check inside the USB-C/Lightning port or Settings -> General -> About -> Model Number (tap once) and confirm below."
              />
            </span>
            <span className="kv-value mono">
              {region.a_number || "N/A"} — {region.a_number_region}{" "}
              {region.a_number_source && SOURCE_LABELS[region.a_number_source] && (
                <span className={`badge ${SOURCE_LABELS[region.a_number_source].badge}`}>
                  {SOURCE_LABELS[region.a_number_source].label}
                </span>
              )}
            </span>
          </div>
          <div className="kv-row">
            <span className="kv-label">
              Model &amp; Region Suffix
              <InfoTip
                label="Region suffix info"
                text="Best for Sri Lanka: SG/A, AU/NZ (X/A), UK/EU (B/A, ZD/A). KR/A requires silent switch/Live Photo workaround for shutter sound. Avoid LL/A (cut-SIM risk), CH/A, ZP/A, and AE/A."
              />
            </span>
            <span className="kv-value mono">
              {identity.model_number || "N/A"} ({region.region_code || "N/A"} · {region.region_name}){" "}
              {region.region_tier && TIER_LABELS[region.region_tier] && (
                <span className={`badge ${TIER_LABELS[region.region_tier].badge}`}>
                  {TIER_LABELS[region.region_tier].label}
                </span>
              )}
            </span>
          </div>
          <div className="kv-row">
            <span className="kv-label">
              Model Origin Prefix
              <InfoTip
                label="Model prefix info"
                text="M = Brand new retail unit; F = Apple Refurbished; N = Official AppleCare replacement; P = Engraved; 3 = Store Demo unit (avoid)."
              />
            </span>
            <span className="kv-value">
              {region.model_prefix_code
                ? `${region.model_prefix_code} — ${region.model_prefix_label}`
                : "N/A"}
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
              {region.storage_tier_gb
                ? `${region.storage_tier_gb} GB`
                : identity.total_disk_capacity_bytes
                  ? `${Math.round(identity.total_disk_capacity_bytes / 1024 ** 3)} GB`
                  : "N/A"}
              {identity.total_data_available_bytes != null
                ? ` (${(identity.total_data_available_bytes / 1e9).toFixed(1)} GB free)`
                : ""}{" "}
              · {region.device_color_name || identity.device_color || "N/A"}
            </span>
          </div>
          <div className="kv-row">
            <span className="kv-label">Board / SoC / Baseband</span>
            <span className="kv-value mono">
              {identity.hardware_model || "N/A"} / {identity.hardware_platform || "N/A"} · BB{" "}
              {identity.baseband_version || "N/A"}
            </span>
          </div>
          <div className="kv-row">
            <span className="kv-label">Carrier / Time Zone</span>
            <span className="kv-value mono">
              {identity.carrier_name || "None / No SIM"} · {identity.time_zone || "N/A"}
            </span>
          </div>
          <div className="kv-row">
            <span className="kv-label">Supervised (IsSupervised)</span>
            <span className="kv-value">
              {region.is_supervised ? "YES — HARD STOP" : "No"}
            </span>
          </div>
          <div className="kv-row">
            <span className="kv-label">Carrier Lock Status</span>
            <span className="kv-value">
              {identity.carrier_lock_hint || "No lock reported (Verify 'No SIM restrictions' in About)"}
            </span>
          </div>
        </div>

        <form
          onSubmit={(e) => void handleConfirm(e)}
          className="toolbar-controls"
          style={{ marginTop: 14 }}
        >
          <label className="device-meta" style={{ gap: 6 }}>
            <span>Confirm USB-C / About A-Number:</span>
            <input
              type="text"
              placeholder="e.g. A3293"
              aria-label="Manual A-Number"
              className="text-input mono"
              style={{ width: 112 }}
              value={manualANumber}
              onChange={(e) => setManualANumber(e.target.value)}
            />
          </label>
          <button type="submit" className="btn btn-sm btn-primary" disabled={confirming}>
            <Check size={13} /> {confirming ? "Applying..." : "Confirm A-Number"}
          </button>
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
        </form>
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
