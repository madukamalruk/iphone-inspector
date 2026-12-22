"""Unit tests for iOS Analytics-*.ips battery telemetry forensics."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from iphone_inspector.analyzers.analytics_battery import (
    analyze_analytics_battery_logs,
    is_analytics_battery_content,
    parse_analytics_battery_log,
)
from iphone_inspector.core.models import RawBatteryTelemetry, RawCrashLog, Severity


def _make_analytics_ndjson(
    *,
    filename: str,
    max_cap_pct: int,
    cycle_count: int,
    nominal_mah: int,
    raw_max_mah: int,
    design_mah: int = 3582,
    avg_temp: int = 29,
    max_temp: int = 38,
    min_temp: int = 22,
) -> RawCrashLog:
    header = {"bug_type": "298", "os_version": "iPhone OS 18.3.1"}
    battery_row = {
        "name": "com.apple.power.battery.daily",
        "message": {
            "last_value_MaximumCapacityPercent": max_cap_pct,
            "last_value_CycleCount": cycle_count,
            "last_value_NominalChargeCapacity": nominal_mah,
            "last_value_AppleRawMaxCapacity": raw_max_mah,
            "last_value_DesignCapacity": design_mah,
            "last_value_AverageTemperature": avg_temp,
            "last_value_MaximumTemperature": max_temp,
            "last_value_MinimumTemperature": min_temp,
            "last_value_DailyMaxSoc": 96,
            "last_value_DailyMinSoc": 18,
        },
    }
    return RawCrashLog(
        filename=filename,
        content=f"{json.dumps(header)}\n{json.dumps(battery_row)}\n",
        source="usb",
    )


def test_parse_analytics_ndjson_log() -> None:
    log = _make_analytics_ndjson(
        filename="Analytics-2026-12-18-000100.ips.ca.synced",
        max_cap_pct=94,
        cycle_count=117,
        nominal_mah=3367,
        raw_max_mah=3358,
    )
    assert is_analytics_battery_content(log.filename, log.content) is True
    snap = parse_analytics_battery_log(log)
    assert snap is not None
    assert str(snap.log_date) == "2026-12-18"
    assert snap.max_capacity_pct == 94.0
    assert snap.cycle_count == 117
    assert snap.nominal_charge_capacity_mah == 3367
    assert snap.apple_raw_max_capacity_mah == 3358


def test_analytics_consistent_across_multiple_days() -> None:
    logs = [
        _make_analytics_ndjson(
            filename="Analytics-2026-12-17.ips",
            max_cap_pct=94,
            cycle_count=115,
            nominal_mah=3367,
            raw_max_mah=3358,
        ),
        _make_analytics_ndjson(
            filename="Analytics-2026-12-19.ips",
            max_cap_pct=94,
            cycle_count=118,
            nominal_mah=3365,
            raw_max_mah=3355,
        ),
    ]
    live = RawBatteryTelemetry(
        design_capacity_mah=3582,
        nominal_charge_capacity_mah=3365,
        apple_raw_max_capacity_mah=3355,
        cycle_count=118,
        captured_at=datetime.now(UTC),
    )
    res = analyze_analytics_battery_logs(logs, live_battery=live)
    assert res.log_count == 2
    assert res.overall_severity == Severity.PASS
    assert any(f.code == "ANALYTICS_BATTERY_CONSISTENT" for f in res.findings)


def test_analytics_detects_multiday_cycle_drop_and_health_jump() -> None:
    logs = [
        _make_analytics_ndjson(
            filename="Analytics-2026-12-15.ips",
            max_cap_pct=79,
            cycle_count=510,
            nominal_mah=2810,
            raw_max_mah=2790,
        ),
        _make_analytics_ndjson(
            filename="Analytics-2026-12-18.ips",
            max_cap_pct=99,
            cycle_count=2,
            nominal_mah=3540,
            raw_max_mah=2795,
        ),
    ]
    live = RawBatteryTelemetry(
        design_capacity_mah=3582,
        nominal_charge_capacity_mah=2795,
        apple_raw_max_capacity_mah=2790,
        cycle_count=3,
        captured_at=datetime.now(UTC),
    )
    res = analyze_analytics_battery_logs(logs, live_battery=live)
    assert res.overall_severity == Severity.AVOID
    codes = {f.code for f in res.findings}
    assert "ANALYTICS_CYCLE_DROP_BOOST" in codes
    assert "ANALYTICS_HEALTH_JUMP_BOOST" in codes
    assert "ANALYTICS_VS_RAW_GAP_BOOST" in codes


def test_analytics_detects_live_cycle_reset_against_prior_log() -> None:
    logs = [
        _make_analytics_ndjson(
            filename="Analytics-2026-12-16.ips",
            max_cap_pct=84,
            cycle_count=380,
            nominal_mah=3010,
            raw_max_mah=3000,
        ),
    ]
    live = RawBatteryTelemetry(
        design_capacity_mah=3582,
        nominal_charge_capacity_mah=3010,
        apple_raw_max_capacity_mah=3000,
        cycle_count=5,
        captured_at=datetime.now(UTC),
    )
    res = analyze_analytics_battery_logs(logs, live_battery=live)
    assert res.overall_severity == Severity.AVOID
    assert any(f.code == "ANALYTICS_LIVE_CYCLE_RESET" for f in res.findings)


def test_analytics_empty_logs_returns_info() -> None:
    res = analyze_analytics_battery_logs([])
    assert res.log_count == 0
    assert res.overall_severity == Severity.INFO
    assert any(f.code == "ANALYTICS_LOGS_UNAVAILABLE" for f in res.findings)


def test_analytics_extended_fcc_qmax_impedance_op_time_and_shutdown_events() -> None:
    header = {"bug_type": "298", "os_version": "iPhone OS 18.4"}
    battery_row = {
        "name": "com.apple.power.battery.daily",
        "message": {
            "last_value_MaximumCapacityPercent": 89,
            "last_value_CycleCount": 420,
            "last_value_NominalChargeCapacity": 3190,
            "last_value_AppleRawMaxCapacity": 3180,
            "last_value_DesignCapacity": 3582,
            "last_value_MinimumFCC": 2900,
            "last_value_MaximumFCC": 3560,
            "last_value_MinimumQmax": 3020,
            "last_value_MaximumQmax": 3610,
            "last_value_WeightedRa": 430,
            "last_value_TotalOperatingTime": 6800,
            "last_value_MinimumPackVoltage": 3050,
            "last_value_MaximumPackVoltage": 4470,
            "last_value_AverageTemperature": 30,
            "last_value_MaximumTemperature": 44,
            "last_value_MinimumTemperature": 21,
        },
    }
    shutdown_row = {
        "name": "com.apple.power.unexpectedShutdown",
        "message": {"reason": "peakPowerMitigation"},
    }
    thermal_row = {
        "name": "com.apple.thermal.thermallyLimited",
        "message": {"level": 2},
    }
    log = RawCrashLog(
        filename="Analytics-2026-12-20.ips",
        content="\n".join(
            json.dumps(item) for item in (header, battery_row, shutdown_row, thermal_row)
        ),
        source="usb",
    )
    snap = parse_analytics_battery_log(log)
    assert snap is not None
    assert snap.minimum_fcc_mah == 2900
    assert snap.maximum_qmax_mah == 3610
    assert snap.minimum_qmax_mah == 3020
    assert snap.weighted_ra == 430
    assert snap.total_operating_hours == 6800.0
    assert snap.min_pack_voltage_mv == 3050
    assert snap.max_pack_voltage_mv == 4470
    assert snap.unexpected_shutdowns_count == 1
    assert snap.thermal_events_count == 1

    # Simulate a BMS reset where live operating hours dropped far below Analytics hours
    live = RawBatteryTelemetry(
        design_capacity_mah=3582,
        nominal_charge_capacity_mah=3190,
        apple_raw_max_capacity_mah=3180,
        cycle_count=421,
        total_operating_hours=120.0,
        captured_at=datetime.now(UTC),
    )
    res = analyze_analytics_battery_logs([log], live_battery=live)
    codes = {f.code for f in res.findings}
    assert "ANALYTICS_OPERATING_TIME_RESET" in codes
    assert "ANALYTICS_UNEXPECTED_SHUTDOWN" in codes
    assert "ANALYTICS_HIGH_IMPEDANCE" in codes
