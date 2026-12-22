"""Module 2 & 3: iOS Analytics-*.ips daily battery log parser and boost cross-checker."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime
from typing import Any

from pydantic import BaseModel, Field

from iphone_inspector.core.models import (
    AnalyticsBatterySnapshot,
    Finding,
    RawBatteryTelemetry,
    RawCrashLog,
    Severity,
    worst_severity,
)

_FILENAME_DATE_PATTERN = re.compile(r"(\d{4}-\d{2}-\d{2})")


class AnalyticsBatteryAssessment(BaseModel):
    """Cross-check summary derived from pulled or imported Analytics-*.ips battery logs."""

    overall_severity: Severity
    log_count: int = 0
    latest: AnalyticsBatterySnapshot | None = None
    history: list[AnalyticsBatterySnapshot] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)


def _to_int(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(round(value))
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        try:
            return int(float(text))
        except ValueError:
            return None
    return None


def _to_float(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        text = value.strip().rstrip("%")
        if not text:
            return None
        try:
            return float(text)
        except ValueError:
            return None
    return None


def _norm_temp(value: Any) -> float | None:
    num = _to_float(value)
    if num is None:
        return None
    if 25000 <= num <= 36000:
        temp_c = round(num / 100.0 - 273.15, 2)
    elif 1000 <= abs(num) <= 9999:
        temp_c = round(num / 100.0, 2)
    elif 100 < abs(num) < 1000:
        temp_c = round(num / 10.0, 2)
    else:
        temp_c = round(num, 2)
    if temp_c < -40.0 or temp_c > 80.0:
        return None
    return temp_c


def _parse_log_date(
    filename: str,
    fallback_dt: datetime | None,
    candidates: Sequence[Mapping[str, Any]],
) -> date | None:
    match = _FILENAME_DATE_PATTERN.search(filename)
    if match:
        try:
            return datetime.strptime(match.group(1), "%Y-%m-%d").date()
        except ValueError:
            pass
    for mapping in candidates:
        raw_ts = mapping.get("timestamp") or mapping.get("time") or mapping.get("date")
        if isinstance(raw_ts, str) and raw_ts.strip():
            text = raw_ts.strip()[:10]
            try:
                return datetime.strptime(text, "%Y-%m-%d").date()
            except ValueError:
                pass
    if fallback_dt is not None:
        return fallback_dt.date()
    return None


def _iter_json_objects(content: str) -> list[dict[str, Any]]:
    decoder = json.JSONDecoder()
    objs: list[dict[str, Any]] = []
    for line in content.splitlines():
        stripped = line.strip()
        if not stripped or not stripped.startswith("{"):
            continue
        idx = 0
        length = len(stripped)
        while idx < length:
            while idx < length and stripped[idx].isspace():
                idx += 1
            if idx >= length:
                break
            try:
                obj, next_idx = decoder.raw_decode(stripped, idx)
            except json.JSONDecodeError:
                break
            if isinstance(obj, dict):
                objs.append(obj)
            idx = next_idx
    if objs:
        return objs
    # Fallback for pretty-printed multi-line JSON objects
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
            objs.append(obj)
        idx = next_idx
    return objs


def is_analytics_battery_content(filename: str, content: str) -> bool:
    """Return True if a file appears to be an iOS Analytics daily battery summary log."""
    lowered_name = filename.lower().strip()
    if lowered_name.startswith("analytics-") and ".ips" in lowered_name:
        return True
    return any(
        marker in content
        for marker in (
            "last_value_MaximumCapacityPercent",
            "last_value_NominalChargeCapacity",
            "com.apple.power.battery",
        )
    )


def parse_analytics_battery_log(raw_log: RawCrashLog) -> AnalyticsBatterySnapshot | None:
    """Extract daily battery metrics from an iOS Analytics-*.ips(.ca.synced) log."""
    objs = _iter_json_objects(raw_log.content)
    if not objs:
        return None

    merged: dict[str, Any] = {}
    all_dicts: list[Mapping[str, Any]] = []
    thermal_events_count = 0
    unexpected_shutdowns_count = 0
    for obj in objs:
        all_dicts.append(obj)
        row_name = str(obj.get("name", "") or "").lower()
        msg = obj.get("message")
        msg_text = json.dumps(msg, default=str).lower() if isinstance(msg, Mapping) else ""
        if any(
            tok in row_name or tok in msg_text
            for tok in ("thermallylimited", "thermalpressure", "thermalmitigation")
        ):
            thermal_events_count += 1
        if any(
            tok in row_name or tok in msg_text
            for tok in ("unexpectedshutdown", "peakpower", "unplannedrestart")
        ):
            unexpected_shutdowns_count += 1

        target = msg if isinstance(msg, Mapping) else obj
        if any(
            key in target
            for key in (
                "last_value_MaximumCapacityPercent",
                "last_value_NominalChargeCapacity",
                "last_value_MaximumFCC",
                "last_value_CycleCount",
                "last_value_AppleRawMaxCapacity",
                "MaximumCapacityPercent",
            )
        ):
            for k, v in target.items():
                if v is not None:
                    merged[str(k)] = v

    if not merged:
        return None

    max_cap_pct = _to_float(
        merged.get("last_value_MaximumCapacityPercent")
        or merged.get("MaximumCapacityPercent")
    )
    nominal_mah = _to_int(
        merged.get("last_value_NominalChargeCapacity")
        or merged.get("NominalChargeCapacity")
    )
    max_fcc_mah = _to_int(
        merged.get("last_value_MaximumFCC") or merged.get("MaximumFCC")
    )
    min_fcc_mah = _to_int(
        merged.get("last_value_MinimumFCC") or merged.get("MinimumFCC")
    )
    max_qmax_mah = _to_int(
        merged.get("last_value_MaximumQmax") or merged.get("MaximumQmax")
    )
    min_qmax_mah = _to_int(
        merged.get("last_value_MinimumQmax") or merged.get("MinimumQmax")
    )
    weighted_ra = _to_int(
        merged.get("last_value_WeightedRa") or merged.get("WeightedRa")
    )
    raw_op_time = _to_float(
        merged.get("last_value_TotalOperatingTime") or merged.get("TotalOperatingTime")
    )
    total_operating_hours = (
        round(raw_op_time, 1) if raw_op_time is not None and raw_op_time >= 0 else None
    )
    min_pack_v = _to_int(
        merged.get("last_value_MinimumPackVoltage") or merged.get("MinimumPackVoltage")
    )
    max_pack_v = _to_int(
        merged.get("last_value_MaximumPackVoltage") or merged.get("MaximumPackVoltage")
    )
    raw_max_mah = _to_int(
        merged.get("last_value_AppleRawMaxCapacity")
        or merged.get("AppleRawMaxCapacity")
    )
    design_mah = _to_int(
        merged.get("last_value_DesignCapacity") or merged.get("DesignCapacity")
    )
    cycle_count = _to_int(
        merged.get("last_value_CycleCount") or merged.get("CycleCount")
    )
    avg_temp_c = _norm_temp(
        merged.get("last_value_AverageTemperature") or merged.get("AverageTemperature")
    )
    max_temp_c = _norm_temp(
        merged.get("last_value_MaximumTemperature") or merged.get("MaximumTemperature")
    )
    min_temp_c = _norm_temp(
        merged.get("last_value_MinimumTemperature") or merged.get("MinimumTemperature")
    )
    daily_max_soc = _to_int(
        merged.get("last_value_DailyMaxSoc") or merged.get("DailyMaxSoc")
    )
    daily_min_soc = _to_int(
        merged.get("last_value_DailyMinSoc") or merged.get("DailyMinSoc")
    )

    log_date = _parse_log_date(raw_log.filename, raw_log.timestamp, all_dicts)

    return AnalyticsBatterySnapshot(
        filename=raw_log.filename,
        log_date=log_date,
        max_capacity_pct=round(max_cap_pct, 1) if max_cap_pct is not None else None,
        nominal_charge_capacity_mah=nominal_mah,
        maximum_fcc_mah=max_fcc_mah,
        apple_raw_max_capacity_mah=raw_max_mah,
        design_capacity_mah=design_mah,
        cycle_count=cycle_count,
        avg_temp_c=avg_temp_c,
        max_temp_c=max_temp_c,
        min_temp_c=min_temp_c,
        daily_max_soc=daily_max_soc,
        daily_min_soc=daily_min_soc,
        minimum_fcc_mah=min_fcc_mah,
        maximum_qmax_mah=max_qmax_mah,
        minimum_qmax_mah=min_qmax_mah,
        weighted_ra=weighted_ra,
        total_operating_hours=total_operating_hours,
        min_pack_voltage_mv=min_pack_v,
        max_pack_voltage_mv=max_pack_v,
        thermal_events_count=thermal_events_count,
        unexpected_shutdowns_count=unexpected_shutdowns_count,
    )


def analyze_analytics_battery_logs(
    logs: Sequence[RawCrashLog],
    *,
    live_battery: RawBatteryTelemetry | None = None,
    documented_replacement: bool = False,
) -> AnalyticsBatteryAssessment:
    """Analyze pulled/imported Analytics battery logs and cross-check live telemetry."""
    snapshots: list[AnalyticsBatterySnapshot] = []
    for raw_log in logs:
        parsed = parse_analytics_battery_log(raw_log)
        if parsed is not None:
            snapshots.append(parsed)

    snapshots.sort(
        key=lambda item: (
            item.log_date or datetime.min.replace(tzinfo=UTC).date(),
            item.filename,
        )
    )

    if not snapshots:
        return AnalyticsBatteryAssessment(
            overall_severity=Severity.INFO,
            log_count=0,
            latest=None,
            history=[],
            findings=[
                Finding(
                    code="ANALYTICS_LOGS_UNAVAILABLE",
                    module="M2",
                    severity=Severity.INFO,
                    title="No daily iOS Analytics battery logs present",
                    detail=(
                        "Share iPhone Analytics may be disabled or the device was recently "
                        "erased. Check Settings -> Battery Health & Charging manually."
                    ),
                )
            ],
        )

    latest = snapshots[-1]
    findings: list[Finding] = []

    if len(snapshots) >= 2 and not documented_replacement:
        oldest = snapshots[0]
        if (
            oldest.cycle_count is not None
            and latest.cycle_count is not None
            and oldest.cycle_count - latest.cycle_count >= 10
        ):
            findings.append(
                Finding(
                    code="ANALYTICS_CYCLE_DROP_BOOST",
                    module="M2",
                    severity=Severity.AVOID,
                    title=(
                        f"Analytics cycle count dropped from {oldest.cycle_count} to "
                        f"{latest.cycle_count}"
                    ),
                    detail=(
                        "Daily Analytics logs show battery CycleCount decreasing over time "
                        "without an Apple replacement receipt — strong indicator of BMS reset."
                    ),
                    evidence={
                        "oldest_file": oldest.filename,
                        "oldest_cycles": oldest.cycle_count,
                        "latest_file": latest.filename,
                        "latest_cycles": latest.cycle_count,
                    },
                )
            )
        if (
            oldest.max_capacity_pct is not None
            and latest.max_capacity_pct is not None
            and latest.max_capacity_pct - oldest.max_capacity_pct >= 5.0
        ):
            findings.append(
                Finding(
                    code="ANALYTICS_HEALTH_JUMP_BOOST",
                    module="M2",
                    severity=Severity.AVOID,
                    title=(
                        f"Analytics battery health jumped from {oldest.max_capacity_pct:.1f}% "
                        f"to {latest.max_capacity_pct:.1f}%"
                    ),
                    detail=(
                        "Battery health cannot legitimately rise >= 5 pp across daily "
                        "Analytics logs without a documented replacement."
                    ),
                    evidence={
                        "oldest_pct": oldest.max_capacity_pct,
                        "latest_pct": latest.max_capacity_pct,
                    },
                )
            )

    if live_battery is not None:
        live_ratios: list[float] = []
        if live_battery.design_capacity_mah and live_battery.design_capacity_mah > 0:
            if live_battery.nominal_charge_capacity_mah:
                live_ratios.append(
                    (live_battery.nominal_charge_capacity_mah / live_battery.design_capacity_mah)
                    * 100.0
                )
            if live_battery.apple_raw_max_capacity_mah:
                live_ratios.append(
                    (live_battery.apple_raw_max_capacity_mah / live_battery.design_capacity_mah)
                    * 100.0
                )
        live_health = round(min(live_ratios), 1) if live_ratios else None

        if latest.max_capacity_pct is not None and live_health is not None:
            gap = round(latest.max_capacity_pct - live_health, 1)
            if gap >= 10.0:
                findings.append(
                    Finding(
                        code="ANALYTICS_VS_RAW_GAP_BOOST",
                        module="M2",
                        severity=Severity.AVOID,
                        title=(
                            f"Analytics ({latest.max_capacity_pct:.0f}%) exceeds live raw "
                            f"battery ({live_health:.1f}%) by {gap:+.1f} pp"
                        ),
                        detail=(
                            "Daily Analytics MaximumCapacityPercent diverges sharply from raw "
                            "AppleSmartBattery capacity — BMS boosting or miscalibration suspected."
                        ),
                        evidence={
                            "analytics_pct": latest.max_capacity_pct,
                            "live_raw_pct": live_health,
                            "gap_pct": gap,
                        },
                    )
                )
            elif gap >= 5.0:
                findings.append(
                    Finding(
                        code="ANALYTICS_VS_RAW_GAP_MINOR",
                        module="M2",
                        severity=Severity.CAUTION,
                        title=(
                            f"Minor Analytics ({latest.max_capacity_pct:.0f}%) vs raw "
                            f"({live_health:.1f}%) gap ({gap:+.1f} pp)"
                        ),
                        detail=(
                            "Run a 10-minute timed USB charge test and inspect "
                            "Parts & Service History."
                        ),
                        evidence={"gap_pct": gap},
                    )
                )

        if (
            not documented_replacement
            and latest.cycle_count is not None
            and live_battery.cycle_count is not None
            and latest.cycle_count - live_battery.cycle_count >= 15
        ):
            findings.append(
                Finding(
                    code="ANALYTICS_LIVE_CYCLE_RESET",
                    module="M2",
                    severity=Severity.AVOID,
                    title=(
                        f"Live CycleCount ({live_battery.cycle_count}) is lower than prior "
                        f"Analytics log ({latest.cycle_count})"
                    ),
                    detail=(
                        "Live battery telemetry reports fewer cycles than an earlier Analytics "
                        "log — clear evidence of a BMS cycle reset."
                    ),
                    evidence={
                        "analytics_cycles": latest.cycle_count,
                        "live_cycles": live_battery.cycle_count,
                    },
                )
            )

        if (
            not documented_replacement
            and latest.total_operating_hours is not None
            and live_battery.total_operating_hours is not None
            and latest.total_operating_hours - live_battery.total_operating_hours > 100.0
        ):
            findings.append(
                Finding(
                    code="ANALYTICS_OPERATING_TIME_RESET",
                    module="M2",
                    severity=Severity.AVOID,
                    title=(
                        f"Live Operating Hours ({int(live_battery.total_operating_hours)} h) "
                        f"dropped vs Analytics ({int(latest.total_operating_hours)} h)"
                    ),
                    detail=(
                        "Live gas-gauge TotalOperatingTime is > 100 hours lower than an earlier "
                        "Analytics log — strong indicator of BMS replacement or counter reset."
                    ),
                    evidence={
                        "analytics_hours": latest.total_operating_hours,
                        "live_hours": live_battery.total_operating_hours,
                    },
                )
            )

    if latest.unexpected_shutdowns_count > 0:
        findings.append(
            Finding(
                code="ANALYTICS_UNEXPECTED_SHUTDOWN",
                module="M2",
                severity=Severity.CAUTION,
                title=(
                    f"Analytics recorded {latest.unexpected_shutdowns_count} unexpected "
                    "shutdown / peak-power event(s)"
                ),
                detail=(
                    "Daily Analytics logs captured unexpected shutdown or peak-power "
                    "throttling entries; inspect battery impedance and kernel panics closely."
                ),
                evidence={"unexpected_shutdowns_count": latest.unexpected_shutdowns_count},
            )
        )

    if latest.weighted_ra is not None and latest.weighted_ra >= 400:
        findings.append(
            Finding(
                code="ANALYTICS_HIGH_IMPEDANCE",
                module="M2",
                severity=Severity.CAUTION,
                title=f"Analytics WeightedRa impedance elevated ({latest.weighted_ra})",
                detail=(
                    "iOS Analytics logged internal resistance >= 400; aged battery cells "
                    "can sag under peak load or cold weather."
                ),
                evidence={"weighted_ra": latest.weighted_ra},
            )
        )

    if not findings:
        findings.append(
            Finding(
                code="ANALYTICS_BATTERY_CONSISTENT",
                module="M2",
                severity=Severity.PASS,
                title=(
                    f"Analytics battery logs consistent across {len(snapshots)} day(s) "
                    f"({latest.max_capacity_pct if latest.max_capacity_pct is not None else 'N/A'}"
                    f"% @ {latest.cycle_count if latest.cycle_count is not None else 'N/A'} cycles)"
                ),
                detail=(
                    "Pulled daily Analytics-*.ips battery telemetry matches live "
                    "AppleSmartBattery readings with no cycle resets or health jumps."
                ),
                evidence={
                    "log_count": len(snapshots),
                    "latest_file": latest.filename,
                },
            )
        )

    return AnalyticsBatteryAssessment(
        overall_severity=worst_severity(f.severity for f in findings),
        log_count=len(snapshots),
        latest=latest,
        history=snapshots,
        findings=findings,
    )
