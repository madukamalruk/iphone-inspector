"""Diagnostic analyzers for M1-M5 inspection modules."""

from iphone_inspector.analyzers.battery import (
    BATTERY_PRESETS,
    DEFAULT_NOMINAL_VOLTAGE_V,
    BatteryAssessment,
    BatteryPreset,
    WhCheckResult,
    analyze_battery,
    detect_frozen_telemetry,
    evaluate_wh_check,
    normalize_battery_payload,
)
from iphone_inspector.analyzers.region import (
    CHECK_COVERAGE_URL,
    TRCSL_SMS_NUMBER,
    build_check_coverage_url,
    build_trcsl_sms,
    evaluate_region_and_identity,
    extract_region_code,
    normalize_a_number,
)

__all__ = [
    "BATTERY_PRESETS",
    "BatteryAssessment",
    "BatteryPreset",
    "CHECK_COVERAGE_URL",
    "DEFAULT_NOMINAL_VOLTAGE_V",
    "TRCSL_SMS_NUMBER",
    "WhCheckResult",
    "analyze_battery",
    "build_check_coverage_url",
    "build_trcsl_sms",
    "detect_frozen_telemetry",
    "evaluate_region_and_identity",
    "evaluate_wh_check",
    "extract_region_code",
    "normalize_a_number",
    "normalize_battery_payload",
]
