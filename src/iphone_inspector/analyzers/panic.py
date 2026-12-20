"""Module 3: Strictly read-only panic log pull configuration and hardware fault decoder."""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from importlib import resources
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from iphone_inspector.core.models import (
    Finding,
    RawCrashLog,
    Severity,
    worst_severity,
)

CRASH_LOG_PULL_ERASE: Literal[False] = False
CRASH_LOG_PULL_MATCH_PATTERN = (
    r"(?i)(panic-full|ResetCounter|JetsamEvent).*\.(ips|synced|panic)"
)

_FILENAME_TS_PATTERN = re.compile(r"(\d{4}-\d{2}-\d{2})-(\d{2})(\d{2})(\d{2})")
_APPLE_HEADER_TS_PATTERN = re.compile(
    r"^(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})(?:\.\d+)?\s+([+-]\d{4})$"
)


class PanicSignature(BaseModel):
    """Curated hardware panic signature rule loaded from panic_signatures.json."""

    id: str
    name: str
    subsystem: str
    severity: Severity
    patterns: list[str]
    probable_cause: str
    buyer_action: str
    source_ref: str


class ParsedCrashLog(BaseModel):
    """Decoded iOS crash/panic report summary."""

    filename: str
    log_type: Literal["panic_full", "reset_counter", "jetsam", "other"]
    timestamp: datetime | None = None
    bug_type: str = ""
    product: str = ""
    os_version: str = ""
    incident_id: str = ""
    panic_string: str = ""
    excerpt: str = ""
    matched_signatures: list[PanicSignature] = Field(default_factory=list)
    severity: Severity = Severity.INFO


class PanicAssessment(BaseModel):
    """Module 3 summary across all pulled or imported crash/panic logs."""

    overall_severity: Severity
    verdict_label: Literal["CLEAN", "INVESTIGATE", "HARD_STOP"]
    panic_full_total: int
    panic_7d_count: int
    panic_30d_count: int
    panic_90d_count: int
    reset_counter_count: int
    jetsam_count: int
    parsed_logs: list[ParsedCrashLog] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)


def build_safe_crash_pull_kwargs(output_dir: Path | str) -> dict[str, Any]:
    """Build CrashReportsManager.pull kwargs with erase=False hardcoded."""
    return {
        "out": str(output_dir),
        "erase": CRASH_LOG_PULL_ERASE,
        "match": CRASH_LOG_PULL_MATCH_PATTERN,
    }


@lru_cache(maxsize=4)
def _load_default_signatures_cached() -> tuple[str, tuple[PanicSignature, ...]]:
    resource = resources.files("iphone_inspector.signatures").joinpath(
        "panic_signatures.json"
    )
    payload = json.loads(resource.read_text(encoding="utf-8"))
    schema_version = str(payload.get("schema_version", "1.0"))
    signatures = tuple(
        PanicSignature.model_validate(item) for item in payload.get("signatures", [])
    )
    return schema_version, signatures


def load_panic_signatures(
    path: Path | None = None,
) -> tuple[str, list[PanicSignature]]:
    """Load curated hardware panic signatures from package resources or a custom path."""
    if path is None:
        schema_version, cached = _load_default_signatures_cached()
        return schema_version, list(cached)
    payload = json.loads(path.read_text(encoding="utf-8"))
    schema_version = str(payload.get("schema_version", "1.0"))
    signatures = [
        PanicSignature.model_validate(item) for item in payload.get("signatures", [])
    ]
    return schema_version, signatures


def _decode_ips_json_objects(content: str) -> list[dict[str, Any]]:
    decoder = json.JSONDecoder()
    objects: list[dict[str, Any]] = []
    idx = 0
    length = len(content)
    while idx < length:
        while idx < length and content[idx].isspace():
            idx += 1
        if idx >= length:
            break
        try:
            obj, next_idx = decoder.raw_decode(content, idx)
        except json.JSONDecodeError:
            break
        if isinstance(obj, dict):
            objects.append(obj)
        idx = next_idx
    return objects


def _parse_timestamp(raw_ts: Any, filename: str, fallback: datetime | None) -> datetime | None:
    if isinstance(raw_ts, str) and raw_ts.strip():
        text = raw_ts.strip()
        apple_match = _APPLE_HEADER_TS_PATTERN.match(text)
        if apple_match:
            dt_part, tz_part = apple_match.groups()
            try:
                parsed = datetime.strptime(f"{dt_part} {tz_part}", "%Y-%m-%d %H:%M:%S %z")
                return parsed.astimezone(UTC)
            except ValueError:
                pass
        try:
            iso = datetime.fromisoformat(text.replace("Z", "+00:00"))
            return iso.replace(tzinfo=UTC) if iso.tzinfo is None else iso.astimezone(UTC)
        except ValueError:
            pass

    fn_match = _FILENAME_TS_PATTERN.search(filename)
    if fn_match:
        date_str, hour, minute, second = fn_match.groups()
        try:
            return datetime.strptime(
                f"{date_str} {hour}:{minute}:{second}", "%Y-%m-%d %H:%M:%S"
            ).replace(tzinfo=UTC)
        except ValueError:
            pass

    if fallback is not None:
        return (
            fallback.replace(tzinfo=UTC)
            if fallback.tzinfo is None
            else fallback.astimezone(UTC)
        )
    return None


def _classify_log_type(
    filename: str,
    bug_type: str,
    header_name: str,
    panic_string: str,
) -> Literal["panic_full", "reset_counter", "jetsam", "other"]:
    lowered_name = filename.lower()
    lowered_header = header_name.lower()
    if "jetsam" in lowered_name or "jetsam" in lowered_header or bug_type == "298":
        return "jetsam"
    if "resetcounter" in lowered_name or "resetcounter" in lowered_header:
        return "reset_counter"
    if (
        "panic" in lowered_name
        or "panic" in lowered_header
        or bug_type == "210"
        or bool(panic_string)
    ):
        return "panic_full"
    return "other"


def _match_signatures(
    panic_text: str,
    signatures: Sequence[PanicSignature],
) -> list[PanicSignature]:
    if not panic_text.strip():
        return []
    matched: list[PanicSignature] = []
    for sig in signatures:
        if any(re.search(pattern, panic_text, re.IGNORECASE) for pattern in sig.patterns):
            matched.append(sig)

    has_specific_thermal = any(
        sig.id.startswith("thermal_missing_sensor_")
        and sig.id != "thermal_missing_sensor_generic"
        for sig in matched
    )
    if has_specific_thermal:
        matched = [sig for sig in matched if sig.id != "thermal_missing_sensor_generic"]
    if len(matched) > 1:
        non_watchdog = [sig for sig in matched if sig.id != "watchdogd_userspace_hang"]
        if non_watchdog:
            matched = non_watchdog
    return matched


def parse_ips_log(
    raw_log: RawCrashLog,
    signatures: Sequence[PanicSignature] | None = None,
) -> ParsedCrashLog:
    """Decode a two-JSON or plain-text .ips/.panic log and match fault signatures."""
    active_signatures = (
        list(signatures) if signatures is not None else load_panic_signatures()[1]
    )
    objects = _decode_ips_json_objects(raw_log.content)
    header: dict[str, Any] = objects[0] if objects else {}
    body: dict[str, Any] = objects[1] if len(objects) > 1 else header

    bug_type = str(header.get("bug_type", "") or "")
    header_name = str(header.get("name", "") or "")
    product = str(body.get("product") or header.get("product") or "")
    os_version = str(header.get("os_version") or body.get("build") or "")
    incident_id = str(header.get("incident_id") or body.get("incident") or "")

    panic_string_raw = body.get("panicString") or body.get("panicFlags") or ""
    panic_string = str(panic_string_raw).strip()
    if not panic_string and (
        "panic(" in raw_log.content.lower() or "panic-full" in raw_log.filename.lower()
    ):
        panic_string = raw_log.content.strip()

    log_type = _classify_log_type(raw_log.filename, bug_type, header_name, panic_string)
    timestamp = _parse_timestamp(
        header.get("timestamp") or body.get("date"),
        raw_log.filename,
        raw_log.timestamp,
    )

    matched: list[PanicSignature] = []
    if log_type in {"panic_full", "reset_counter"}:
        search_corpus = panic_string or raw_log.content
        matched = _match_signatures(search_corpus, active_signatures)

    if log_type == "jetsam":
        severity = Severity.INFO
    elif matched:
        severity = worst_severity(sig.severity for sig in matched)
    elif log_type == "panic_full":
        severity = Severity.AVOID
    elif log_type == "reset_counter":
        severity = Severity.CAUTION
    else:
        severity = Severity.INFO

    excerpt_source = panic_string or raw_log.content.strip()
    excerpt_lines = [line.strip() for line in excerpt_source.splitlines() if line.strip()]
    excerpt = "\n".join(excerpt_lines[:4])[:500]

    return ParsedCrashLog(
        filename=raw_log.filename,
        log_type=log_type,
        timestamp=timestamp,
        bug_type=bug_type,
        product=product,
        os_version=os_version,
        incident_id=incident_id,
        panic_string=panic_string,
        excerpt=excerpt,
        matched_signatures=matched,
        severity=severity,
    )


def analyze_crash_logs(
    logs: Sequence[RawCrashLog],
    *,
    reference_time: datetime | None = None,
    signatures: Sequence[PanicSignature] | None = None,
) -> PanicAssessment:
    """Aggregate crash/panic logs over 7/30/90-day windows into a buyer verdict."""
    now = reference_time or datetime.now(UTC)
    now = now.replace(tzinfo=UTC) if now.tzinfo is None else now.astimezone(UTC)

    active_signatures = (
        list(signatures) if signatures is not None else load_panic_signatures()[1]
    )
    parsed = [parse_ips_log(log, active_signatures) for log in logs]

    panic_logs = [item for item in parsed if item.log_type == "panic_full"]
    reset_logs = [item for item in parsed if item.log_type == "reset_counter"]
    jetsam_logs = [item for item in parsed if item.log_type == "jetsam"]

    cutoff_7d = now - timedelta(days=7)
    cutoff_30d = now - timedelta(days=30)
    cutoff_90d = now - timedelta(days=90)

    count_7d = sum(1 for item in panic_logs if item.timestamp and item.timestamp >= cutoff_7d)
    count_30d = sum(
        1 for item in panic_logs if item.timestamp and item.timestamp >= cutoff_30d
    )
    count_90d = sum(
        1 for item in panic_logs if item.timestamp and item.timestamp >= cutoff_90d
    )

    panic_total = len(panic_logs)
    findings: list[Finding] = []

    if panic_total == 0:
        verdict_label: Literal["CLEAN", "INVESTIGATE", "HARD_STOP"] = "CLEAN"
        findings.append(
            Finding(
                code="PANIC_LOGS_CLEAN",
                module="M3",
                severity=Severity.PASS,
                title="Zero kernel panic-full logs found",
                detail=(
                    "No panic-full kernel crash reports were present in Analytics Data "
                    f"(ResetCounter: {len(reset_logs)}, JetsamEvent: {len(jetsam_logs)})."
                ),
                evidence={
                    "reset_counter_count": len(reset_logs),
                    "jetsam_count": len(jetsam_logs),
                },
            )
        )
    elif panic_total == 1:
        sig = panic_logs[0].matched_signatures[0] if panic_logs[0].matched_signatures else None
        verdict_label = "INVESTIGATE"
        single_severity = sig.severity if sig is not None else Severity.CAUTION
        findings.append(
            Finding(
                code="PANIC_SINGLE_DETECTED",
                module="M3",
                severity=single_severity,
                title=(
                    "1 panic-full log detected"
                    + (f": {sig.name}" if sig is not None else " (unclassified)")
                ),
                detail=(
                    sig.probable_cause
                    if sig is not None
                    else "Inspect the raw panicString excerpt and check Settings -> Analytics Data."
                ),
                evidence={
                    "filename": panic_logs[0].filename,
                    "subsystem": sig.subsystem if sig is not None else "Unknown",
                },
            )
        )
    else:
        verdict_label = "HARD_STOP"
        subsystems = sorted(
            {
                sig.subsystem
                for item in panic_logs
                for sig in item.matched_signatures
            }
        )
        findings.append(
            Finding(
                code="PANIC_MULTIPLE_HARD_STOP",
                module="M3",
                severity=Severity.HARD_STOP,
                title=(
                    f"Multiple panic-full hardware crashes ({panic_total} total; "
                    f"{count_30d} in last 30d)"
                ),
                detail=(
                    "Two or more panic-full logs indicate recurring hardware instability "
                    f"(affected subsystems: {', '.join(subsystems) or 'Unclassified'})."
                ),
                evidence={
                    "panic_full_total": panic_total,
                    "panic_7d_count": count_7d,
                    "panic_30d_count": count_30d,
                    "panic_90d_count": count_90d,
                    "subsystems": subsystems,
                },
            )
        )

    for item in panic_logs:
        for sig in item.matched_signatures:
            findings.append(
                Finding(
                    code=f"PANIC_SIG_{sig.id.upper()}",
                    module="M3",
                    severity=sig.severity,
                    title=f"{sig.name} ({item.filename})",
                    detail=f"{sig.probable_cause} Action: {sig.buyer_action}",
                    evidence={
                        "signature_id": sig.id,
                        "subsystem": sig.subsystem,
                        "source_ref": sig.source_ref,
                    },
                )
            )

    if len(reset_logs) >= 2:
        findings.append(
            Finding(
                code="RESET_COUNTER_ELEVATED",
                module="M3",
                severity=Severity.CAUTION,
                title=f"{len(reset_logs)} ResetCounter events recorded",
                detail=(
                    "Repeated unexpected ResetCounter entries can indicate battery voltage "
                    "drops, watchdog resets, or hardware instability."
                ),
                evidence={"reset_counter_count": len(reset_logs)},
            )
        )

    return PanicAssessment(
        overall_severity=worst_severity(f.severity for f in findings),
        verdict_label=verdict_label,
        panic_full_total=panic_total,
        panic_7d_count=count_7d,
        panic_30d_count=count_30d,
        panic_90d_count=count_90d,
        reset_counter_count=len(reset_logs),
        jetsam_count=len(jetsam_logs),
        parsed_logs=parsed,
        findings=findings,
    )
