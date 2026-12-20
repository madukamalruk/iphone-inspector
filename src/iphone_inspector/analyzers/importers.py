"""Module 5: External report & log importers (.ips, 3uTools, iMazing)."""

from __future__ import annotations

import csv
import io
import json
import re
from html.parser import HTMLParser
from typing import Any, Literal

from pydantic import BaseModel, Field

from iphone_inspector.analyzers.analytics_battery import (
    analyze_analytics_battery_logs,
    is_analytics_battery_content,
)
from iphone_inspector.analyzers.panic import analyze_crash_logs
from iphone_inspector.core.models import (
    DeviceSnapshot,
    Finding,
    RawCrashLog,
    Severity,
    worst_severity,
)

MAX_IMPORT_BYTES = 10 * 1024 * 1024

_KV_LINE_PATTERN = re.compile(r"^\s*([A-Za-z0-9 /()_-]+?)\s*[:=]\s*(.+?)\s*$")
_SCORE_PATTERN = re.compile(r"(?:Test\s*Score|Score)\s*[:=]?\s*(\d{1,3})", re.IGNORECASE)
_SERIAL_PATTERN = re.compile(r"\bSerial(?:\s*Number)?\s*[:=]\s*([A-Z0-9]{8,20})\b", re.IGNORECASE)
_IMEI_PATTERN = re.compile(r"\bIMEI\s*[:=]\s*(\d{14,16})\b", re.IGNORECASE)


class ImportedPartRow(BaseModel):
    """Normalized component verification row from 3uTools exports."""

    item: str
    value: str = ""
    status: str = ""
    flagged: bool = False


class ImportedVerificationReport(BaseModel):
    """Normalized summary of an imported .ips, 3uTools, or iMazing export."""

    filename: str
    source_format: Literal[
        "ips",
        "analytics_ips",
        "3utools_txt",
        "3utools_html",
        "3utools_json",
        "imazing_csv",
        "imazing_json",
        "generic_text",
    ]
    overall_severity: Severity
    serial_number: str = ""
    imei: str = ""
    region_code: str = ""
    verification_score: int | None = None
    battery_health_pct: float | None = None
    cycle_count: int | None = None
    changed_parts: list[str] = Field(default_factory=list)
    parts: list[ImportedPartRow] = Field(default_factory=list)
    crash_logs: list[RawCrashLog] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    raw_summary: dict[str, Any] = Field(default_factory=dict)


class _TableHTMLParser(HTMLParser):
    """Minimal stdlib HTML table extractor avoiding unsafe regex/XML parsers."""

    def __init__(self) -> None:
        super().__init__()
        self._in_cell = False
        self._current_cell: list[str] = []
        self._current_row: list[str] = []
        self.rows: list[list[str]] = []
        self.text_chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag_lower = tag.lower()
        if tag_lower == "tr":
            self._current_row = []
        elif tag_lower in {"td", "th"}:
            self._in_cell = True
            self._current_cell = []

    def handle_endtag(self, tag: str) -> None:
        tag_lower = tag.lower()
        if tag_lower in {"td", "th"} and self._in_cell:
            cell_text = " ".join("".join(self._current_cell).split())
            self._current_row.append(cell_text)
            self._in_cell = False
        elif tag_lower == "tr" and self._current_row:
            self.rows.append(self._current_row)
            self._current_row = []

    def handle_data(self, data: str) -> None:
        cleaned = data.strip()
        if cleaned:
            self.text_chunks.append(cleaned)
        if self._in_cell:
            self._current_cell.append(data)


def _is_changed_status(status_text: str) -> bool:
    lowered = status_text.lower()
    return any(
        token in lowered
        for token in ("may be changed", "changed", "abnormal", "replaced", "mismatch")
    )


def _parse_float(raw_value: Any) -> float | None:
    if isinstance(raw_value, bool) or raw_value is None:
        return None
    if isinstance(raw_value, (int, float)):
        return float(raw_value)
    text = str(raw_value).strip().rstrip("%")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _parse_int(raw_value: Any) -> int | None:
    parsed = _parse_float(raw_value)
    return int(round(parsed)) if parsed is not None else None


def _finalize_3utools_findings(
    *,
    score: int | None,
    changed_parts: list[str],
    tool_label: str,
) -> list[Finding]:
    findings: list[Finding] = []
    if changed_parts:
        findings.append(
            Finding(
                code="IMPORT_3UTOOLS_PARTS_CHANGED",
                module="M5",
                severity=Severity.AVOID,
                title=(
                    f"{tool_label} flagged potential part swap: {', '.join(changed_parts)}"
                ),
                detail=(
                    "One or more serialized components were flagged as 'May be changed'. "
                    "Cross-check Apple Parts & Service History and seller invoices."
                ),
                evidence={"changed_parts": changed_parts},
            )
        )
    if score is not None and score < 90:
        findings.append(
            Finding(
                code="IMPORT_3UTOOLS_LOW_SCORE",
                module="M5",
                severity=Severity.AVOID if score < 80 else Severity.CAUTION,
                title=f"{tool_label} verification score is {score}/100",
                detail="Scores below 90 indicate hardware or serial mismatches.",
                evidence={"verification_score": score},
            )
        )
    if not findings:
        findings.append(
            Finding(
                code="IMPORT_3UTOOLS_CLEAN",
                module="M5",
                severity=Severity.PASS,
                title=f"{tool_label} verification export shows normal components",
                detail="No changed parts or low-score anomalies were reported.",
                evidence={"verification_score": score},
            )
        )
    return findings


def _finalize_imazing_findings(
    *,
    battery_health_pct: float | None,
    cycle_count: int | None,
) -> list[Finding]:
    findings: list[Finding] = []
    if battery_health_pct is not None and battery_health_pct < 80.0:
        findings.append(
            Finding(
                code="IMPORT_IMAZING_BATTERY_DEGRADED",
                module="M5",
                severity=Severity.AVOID,
                title=f"iMazing reports degraded battery ({battery_health_pct:.1f}%)",
                detail=(
                    f"Effective max charge is below 80% (cycles: {cycle_count or 'N/A'})."
                ),
                evidence={
                    "battery_health_pct": battery_health_pct,
                    "cycle_count": cycle_count,
                },
            )
        )
    elif battery_health_pct is not None and battery_health_pct < 85.0:
        findings.append(
            Finding(
                code="IMPORT_IMAZING_BATTERY_AGED",
                module="M5",
                severity=Severity.CAUTION,
                title=f"iMazing reports aged battery ({battery_health_pct:.1f}%)",
                detail="Battery capacity is between 80% and 85%; factor into negotiation.",
                evidence={"battery_health_pct": battery_health_pct},
            )
        )
    else:
        findings.append(
            Finding(
                code="IMPORT_IMAZING_BATTERY_HEALTHY",
                module="M5",
                severity=Severity.PASS,
                title="iMazing battery export is healthy",
                detail=(
                    f"Reported battery health: {battery_health_pct or 'N/A'}% "
                    f"(cycles: {cycle_count or 'N/A'})."
                ),
            )
        )
    return findings


def _import_3utools_txt(filename: str, content: str) -> ImportedVerificationReport:
    serial = ""
    imei = ""
    region = ""
    score: int | None = None
    parts: list[ImportedPartRow] = []
    changed_parts: list[str] = []

    serial_m = _SERIAL_PATTERN.search(content)
    if serial_m:
        serial = serial_m.group(1).strip()
    imei_m = _IMEI_PATTERN.search(content)
    if imei_m:
        imei = imei_m.group(1).strip()
    score_m = _SCORE_PATTERN.search(content)
    if score_m:
        score = int(score_m.group(1))

    for line in content.splitlines():
        if "|" in line and ":" in line:
            left, status_part = line.split("|", 1)
            item_name, val_part = left.split(":", 1)
            item_clean = item_name.strip()
            status_clean = status_part.strip()
            flagged = _is_changed_status(status_clean)
            parts.append(
                ImportedPartRow(
                    item=item_clean,
                    value=val_part.strip(),
                    status=status_clean,
                    flagged=flagged,
                )
            )
            if flagged:
                changed_parts.append(item_clean)
        else:
            kv = _KV_LINE_PATTERN.match(line)
            if kv:
                key, val = kv.group(1).strip().lower(), kv.group(2).strip()
                if "region" in key and not region:
                    region = val

    return ImportedVerificationReport(
        filename=filename,
        source_format="3utools_txt",
        overall_severity=worst_severity(
            f.severity
            for f in _finalize_3utools_findings(
                score=score, changed_parts=changed_parts, tool_label="3uTools"
            )
        ),
        serial_number=serial,
        imei=imei,
        region_code=region,
        verification_score=score,
        changed_parts=changed_parts,
        parts=parts,
        findings=_finalize_3utools_findings(
            score=score, changed_parts=changed_parts, tool_label="3uTools"
        ),
    )


def _import_3utools_html(filename: str, content: str) -> ImportedVerificationReport:
    parser = _TableHTMLParser()
    parser.feed(content)

    serial = ""
    imei = ""
    region = ""
    score: int | None = None
    parts: list[ImportedPartRow] = []
    changed_parts: list[str] = []

    for row in parser.rows:
        if len(row) < 2:
            continue
        item = row[0].strip()
        value = row[1].strip()
        status = row[2].strip() if len(row) >= 3 else ""
        lowered_item = item.lower()

        if "serial number" in lowered_item and not serial:
            serial = value
        elif lowered_item == "imei" and not imei:
            imei = value
        elif "region" in lowered_item and not region:
            region = value
        elif "score" in lowered_item and score is None:
            score = _parse_int(value)

        if status:
            flagged = _is_changed_status(status)
            parts.append(
                ImportedPartRow(item=item, value=value, status=status, flagged=flagged)
            )
            if flagged:
                changed_parts.append(item)

    findings = _finalize_3utools_findings(
        score=score, changed_parts=changed_parts, tool_label="3uTools"
    )
    return ImportedVerificationReport(
        filename=filename,
        source_format="3utools_html",
        overall_severity=worst_severity(f.severity for f in findings),
        serial_number=serial,
        imei=imei,
        region_code=region,
        verification_score=score,
        changed_parts=changed_parts,
        parts=parts,
        findings=findings,
    )


def _import_imazing_csv(filename: str, content: str) -> ImportedVerificationReport:
    reader = csv.DictReader(io.StringIO(content))
    rows = list(reader)
    if not rows:
        raise ValueError("CSV file contains no data rows")
    row = {str(k).strip().lower(): str(v).strip() for k, v in rows[0].items() if k}

    serial = row.get("serial number") or row.get("serialnumber") or row.get("serial") or ""
    imei = row.get("imei") or ""
    health = _parse_float(
        row.get("battery health")
        or row.get("battery health percent")
        or row.get("health")
    )
    cycles = _parse_int(
        row.get("battery charge cycles")
        or row.get("cycle count")
        or row.get("cycles")
    )
    design_max = _parse_int(row.get("battery design max charge"))
    effective_max = _parse_int(row.get("battery effective max charge"))
    if health is None and design_max and effective_max:
        health = round((effective_max / design_max) * 100.0, 1)

    findings = _finalize_imazing_findings(battery_health_pct=health, cycle_count=cycles)
    return ImportedVerificationReport(
        filename=filename,
        source_format="imazing_csv",
        overall_severity=worst_severity(f.severity for f in findings),
        serial_number=serial,
        imei=imei,
        battery_health_pct=health,
        cycle_count=cycles,
        findings=findings,
        raw_summary=row,
    )


def _import_json_report(filename: str, content: str) -> ImportedVerificationReport:
    try:
        data = json.loads(content)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON import '{filename}': {exc}") from exc

    if not isinstance(data, dict):
        raise ValueError("JSON import root must be an object")

    tool_hint = str(data.get("tool") or data.get("source") or "").lower()
    is_imazing = "imazing" in tool_hint or any(
        key in data
        for key in (
            "BatteryHealthPercent",
            "BatteryChargeCycles",
            "BatteryDesignMaxCharge",
        )
    )

    serial = str(data.get("SerialNumber") or data.get("serial_number") or "").strip()
    imei = str(data.get("IMEI") or data.get("imei") or "").strip()

    if is_imazing:
        health = _parse_float(
            data.get("BatteryHealthPercent") or data.get("battery_health_pct")
        )
        cycles = _parse_int(
            data.get("BatteryChargeCycles") or data.get("cycle_count")
        )
        findings = _finalize_imazing_findings(
            battery_health_pct=health, cycle_count=cycles
        )
        return ImportedVerificationReport(
            filename=filename,
            source_format="imazing_json",
            overall_severity=worst_severity(f.severity for f in findings),
            serial_number=serial,
            imei=imei,
            battery_health_pct=health,
            cycle_count=cycles,
            findings=findings,
            raw_summary=data,
        )

    score = _parse_int(data.get("Score") or data.get("TestScore") or data.get("score"))
    region = str(data.get("SalesRegion") or data.get("RegionInfo") or "").strip()
    parts: list[ImportedPartRow] = []
    changed_parts: list[str] = []
    for raw_part in data.get("Parts", []):
        if isinstance(raw_part, dict):
            item = str(raw_part.get("Item") or raw_part.get("name") or "Component")
            status = str(raw_part.get("Status") or raw_part.get("status") or "")
            value = str(raw_part.get("Value") or raw_part.get("value") or "")
            flagged = _is_changed_status(status)
            parts.append(
                ImportedPartRow(item=item, value=value, status=status, flagged=flagged)
            )
            if flagged:
                changed_parts.append(item)

    findings = _finalize_3utools_findings(
        score=score, changed_parts=changed_parts, tool_label="3uTools"
    )
    return ImportedVerificationReport(
        filename=filename,
        source_format="3utools_json",
        overall_severity=worst_severity(f.severity for f in findings),
        serial_number=serial,
        imei=imei,
        region_code=region,
        verification_score=score,
        changed_parts=changed_parts,
        parts=parts,
        findings=findings,
        raw_summary=data,
    )


def import_external_file(filename: str, content: str) -> ImportedVerificationReport:
    """Parse an uploaded .ips, 3uTools (.txt/.html/.json), or iMazing (.csv/.json) file."""
    if len(content.encode("utf-8")) > MAX_IMPORT_BYTES:
        raise ValueError(f"Imported file '{filename}' exceeds 10 MB size limit")

    lowered = filename.lower().strip()
    if lowered.endswith((".ips", ".ips.synced", ".ips.ca.synced", ".panic")):
        raw_log = RawCrashLog(filename=filename, content=content, source="import")
        if is_analytics_battery_content(filename, content):
            analytics = analyze_analytics_battery_logs([raw_log])
            latest = analytics.latest
            return ImportedVerificationReport(
                filename=filename,
                source_format="analytics_ips",
                overall_severity=analytics.overall_severity,
                battery_health_pct=latest.max_capacity_pct if latest else None,
                cycle_count=latest.cycle_count if latest else None,
                crash_logs=[raw_log],
                findings=analytics.findings,
            )
        panic_assessment = analyze_crash_logs([raw_log])
        return ImportedVerificationReport(
            filename=filename,
            source_format="ips",
            overall_severity=panic_assessment.overall_severity,
            crash_logs=[raw_log],
            findings=panic_assessment.findings,
        )

    if lowered.endswith((".html", ".htm")):
        return _import_3utools_html(filename, content)

    if lowered.endswith(".csv"):
        return _import_imazing_csv(filename, content)

    if lowered.endswith(".json"):
        return _import_json_report(filename, content)

    return _import_3utools_txt(filename, content)


def correlate_import_with_snapshot(
    imported: ImportedVerificationReport,
    snapshot: DeviceSnapshot,
) -> list[Finding]:
    """Verify imported report Serial/IMEI matches the active USB or demo device."""
    findings: list[Finding] = []
    dev_serial = snapshot.identity.serial_number.strip().upper()
    dev_imei = snapshot.identity.imei.strip()
    imp_serial = imported.serial_number.strip().upper()
    imp_imei = imported.imei.strip()

    mismatches: list[str] = []
    if imp_serial and dev_serial and imp_serial != dev_serial:
        mismatches.append(f"Serial mismatch (import={imp_serial}, device={dev_serial})")
    if imp_imei and dev_imei and imp_imei != dev_imei:
        mismatches.append(f"IMEI mismatch (import={imp_imei}, device={dev_imei})")

    if mismatches:
        findings.append(
            Finding(
                code="IMPORT_DEVICE_MISMATCH",
                module="M5",
                severity=Severity.HARD_STOP,
                title="Imported report does not match connected device identity",
                detail="; ".join(mismatches),
                evidence={
                    "imported_serial": imp_serial,
                    "device_serial": dev_serial,
                    "imported_imei": imp_imei,
                    "device_imei": dev_imei,
                },
            )
        )
    elif imp_serial or imp_imei:
        findings.append(
            Finding(
                code="IMPORT_DEVICE_MATCHED",
                module="M5",
                severity=Severity.PASS,
                title="Imported report identity matches connected device",
                detail=(
                    f"Verified Serial ({imp_serial or 'N/A'}) and IMEI "
                    f"({imp_imei or 'N/A'}) match the scanned iPhone."
                ),
            )
        )
    return findings
