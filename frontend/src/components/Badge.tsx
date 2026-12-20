import type { BuyerVerdict, ChecklistStatus, Severity } from "../types";

export function SeverityBadge({ severity }: { severity: Severity }) {
  return <span className={`badge badge-${severity}`}>{severity}</span>;
}

export function VerdictBadge({ verdict }: { verdict: BuyerVerdict }) {
  return <span className={`badge badge-${verdict}`}>{verdict}</span>;
}

export function ChecklistBadge({ status }: { status: ChecklistStatus }) {
  return <span className={`badge badge-${status}`}>{status}</span>;
}
