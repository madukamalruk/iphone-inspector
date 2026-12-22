import { useState } from "react";
import { ShieldAlert, Upload } from "lucide-react";
import type { ConfigurationProfile, SecurityAssessment } from "../types";
import { SeverityBadge } from "./Badge";
import { InfoTip } from "./InfoTip";

interface Props {
  security: SecurityAssessment;
  profiles: ConfigurationProfile[];
  onRunWithStix2: (stix2Json: string) => void;
}

export function SecurityTab({ security, profiles, onRunWithStix2 }: Props) {
  const [stixFilename, setStixFilename] = useState<string | null>(null);

  const handleStixFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) {
      return;
    }
    const text = await file.text();
    setStixFilename(file.name);
    onRunWithStix2(text);
  };

  return (
    <>
      <div className="panel priority-card">
        <div className="panel-header">
          <h2 className="panel-title">
            <ShieldAlert size={16} /> M4 Security, MDM &amp; Configuration Profiles
            <InfoTip
              label="M4 Security info"
              text="Detects corporate MDM remote management locks (IsSupervised / MDM payload), untrusted SSL root CAs, and forced VPN/DNS bypass profiles."
            />
          </h2>
          <SeverityBadge severity={security.overall_severity} />
        </div>

        <div className="stats-grid">
          <div className="stat-tile">
            <div className="stat-tile-head">
              Supervised{" "}
              <InfoTip
                label="IsSupervised info"
                text="If YES, a company or reseller controls this iPhone via MDM and can remotely lock or wipe it after reset. Immediate WALK AWAY."
              />
            </div>
            <div className="stat-value">
              {security.is_supervised ? "YES (HARD STOP)" : "No"}
            </div>
          </div>
          <div className="stat-tile">
            <div className="stat-tile-head">MDM Profiles</div>
            <div className="stat-value tabular">{security.mdm_count}</div>
          </div>
          <div className="stat-tile">
            <div className="stat-tile-head">Untrusted Root CAs</div>
            <div className="stat-value tabular">{security.root_ca_count}</div>
          </div>
          <div className="stat-tile">
            <div className="stat-tile-head">VPN / DNS / IOC Hits</div>
            <div className="stat-value tabular">
              {security.vpn_dns_count} / {security.ioc_match_count}
            </div>
          </div>
        </div>

        <div className="toolbar-controls" style={{ marginTop: 14 }}>
          <label className="btn btn-sm" style={{ cursor: "pointer" }}>
            <Upload size={14} /> Load Optional STIX2 IOC Bundle (.json)
            <input
              type="file"
              accept=".json"
              style={{ display: "none" }}
              onChange={(e) => void handleStixFile(e)}
            />
          </label>
          {stixFilename && (
            <span className="brand-sub">Loaded STIX2 file: {stixFilename}</span>
          )}
        </div>
      </div>

      <div className="panel">
        <h3 className="panel-title" style={{ marginBottom: 10 }}>
          Installed Configuration Profiles ({profiles.length})
        </h3>
        {profiles.length === 0 ? (
          <div className="banner banner-info">
            No configuration profiles installed on the device.
          </div>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Display Name</th>
                  <th>Identifier</th>
                  <th>Organization</th>
                  <th>Flags</th>
                </tr>
              </thead>
              <tbody>
                {profiles.map((p) => (
                  <tr key={p.identifier}>
                    <td>
                      <strong>{p.display_name}</strong>
                    </td>
                    <td className="mono">{p.identifier}</td>
                    <td>{p.organization || "N/A"}</td>
                    <td>
                      {p.is_mdm && <span className="badge badge-HARD_STOP">MDM</span>}{" "}
                      {p.has_root_ca && (
                        <span className="badge badge-AVOID">ROOT CA</span>
                      )}{" "}
                      {p.has_vpn_or_dns && (
                        <span className="badge badge-CAUTION">VPN/DNS</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </>
  );
}
