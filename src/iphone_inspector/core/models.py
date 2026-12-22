"""Core Pydantic v2 schemas for read-only iPhone inspection."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import date, datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, Field


def sanitize_plist_for_json(value: Any) -> Any:
    """Recursively convert Apple plist values (bytes, dates, sets) into JSON-safe types."""
    if isinstance(value, (bytes, bytearray, memoryview)):
        raw = bytes(value)
        preview = raw[:16].hex()
        return f"<bytes:{len(raw)}:{preview}>"
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Mapping):
        return {str(k): sanitize_plist_for_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [sanitize_plist_for_json(item) for item in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


class Severity(StrEnum):
    """Diagnostic severity levels ordered from lowest to highest risk."""

    PASS = "PASS"
    INFO = "INFO"
    CAUTION = "CAUTION"
    AVOID = "AVOID"
    HARD_STOP = "HARD_STOP"


SEVERITY_RANK: dict[Severity, int] = {
    Severity.PASS: 0,
    Severity.INFO: 1,
    Severity.CAUTION: 2,
    Severity.AVOID: 3,
    Severity.HARD_STOP: 4,
}


def worst_severity(severities: Iterable[Severity]) -> Severity:
    """Return the highest-risk severity across an iterable (defaults to PASS)."""
    items = list(severities)
    if not items:
        return Severity.PASS
    return max(items, key=lambda severity: SEVERITY_RANK[severity])


class Finding(BaseModel):
    """Structured diagnostic finding emitted by an inspection analyzer."""

    code: str
    module: str
    severity: Severity
    title: str
    detail: str
    evidence: dict[str, Any] = Field(default_factory=dict)


class DeviceIdentity(BaseModel):
    """Read-only hardware and lockdown identity properties of a target iPhone."""

    udid: str
    device_name: str = ""
    product_type: str = ""
    marketing_name: str = ""
    model_number: str = ""
    regulatory_model_number: str = ""
    region_info: str = ""
    serial_number: str = ""
    imei: str = ""
    imei2: str = ""
    total_disk_capacity_bytes: int | None = None
    device_color: str = ""
    enclosure_color: str = ""
    product_version: str = ""
    build_version: str = ""
    activation_state: str = ""
    is_supervised: bool = False
    wifi_address: str = ""
    bluetooth_address: str = ""
    radio_mac_missing: bool = False
    sim_status: str = ""
    carrier_lock_hint: str = ""
    first_use_date: date | None = None
    hardware_model: str = ""
    hardware_platform: str = ""
    cpu_architecture: str = ""
    baseband_version: str = ""
    firmware_version: str = ""
    time_zone: str = ""
    carrier_name: str = ""
    password_protected: bool | None = None
    brick_state: bool | None = None
    total_data_capacity_bytes: int | None = None
    total_data_available_bytes: int | None = None


class RawBatteryTelemetry(BaseModel):
    """Raw AppleSmartBattery / IOPMPowerSource telemetry snapshot."""

    design_capacity_mah: int | None = None
    nominal_charge_capacity_mah: int | None = None
    apple_raw_max_capacity_mah: int | None = None
    apple_raw_current_capacity_mah: int | None = None
    cycle_count: int | None = None
    voltage_mv: int | None = None
    instant_amperage_ma: int | None = None
    temperature_c: float | None = None
    state_of_charge_pct: int | None = None
    is_charging: bool | None = None
    external_connected: bool | None = None
    serial: str = ""
    manufacture_date: date | None = None
    cell_disconnect_count: int | None = None
    total_operating_hours: float | None = None
    lifetime_max_temp_c: float | None = None
    lifetime_min_temp_c: float | None = None
    lifetime_max_voltage_mv: int | None = None
    lifetime_min_voltage_mv: int | None = None
    adapter_watts: float | None = None
    gas_gauge_firmware: str = ""
    lifetime_avg_temp_c: float | None = None
    lifetime_max_charge_current_ma: int | None = None
    lifetime_max_discharge_current_ma: int | None = None
    lifetime_max_fcc_mah: int | None = None
    lifetime_min_fcc_mah: int | None = None
    lifetime_max_qmax_mah: int | None = None
    lifetime_min_qmax_mah: int | None = None
    weighted_ra: int | None = None
    battery_health_metric: int | None = None
    daily_max_soc: int | None = None
    daily_min_soc: int | None = None
    minimum_fcc_mah: int | None = None
    maximum_qmax_mah: int | None = None
    minimum_qmax_mah: int | None = None
    weighted_ra: int | None = None
    total_operating_hours: float | None = None
    min_pack_voltage_mv: int | None = None
    max_pack_voltage_mv: int | None = None
    thermal_events_count: int = 0
    unexpected_shutdowns_count: int = 0
    gauge_reset_count: int | None = None
    charger_description: str = ""
    charger_voltage_mv: int | None = None
    charger_current_ma: int | None = None
    is_wireless_charging: bool | None = None
    slow_charging_reason: int | None = None
    not_charging_reason: int | None = None
    time_charging_thermally_limited_s: int | None = None
    raw_source: dict[str, Any] = Field(default_factory=dict)
    captured_at: datetime


class AnalyticsBatterySnapshot(BaseModel):
    """Parsed daily battery summary from an iOS Analytics-*.ips log."""

    filename: str
    log_date: date | None = None
    max_capacity_pct: float | None = None
    nominal_charge_capacity_mah: int | None = None
    maximum_fcc_mah: int | None = None
    apple_raw_max_capacity_mah: int | None = None
    design_capacity_mah: int | None = None
    cycle_count: int | None = None
    avg_temp_c: float | None = None
    max_temp_c: float | None = None
    min_temp_c: float | None = None
    daily_max_soc: int | None = None
    daily_min_soc: int | None = None
    minimum_fcc_mah: int | None = None
    maximum_qmax_mah: int | None = None
    minimum_qmax_mah: int | None = None
    weighted_ra: int | None = None
    total_operating_hours: float | None = None
    min_pack_voltage_mv: int | None = None
    max_pack_voltage_mv: int | None = None
    thermal_events_count: int = 0
    unexpected_shutdowns_count: int = 0


class RawCrashLog(BaseModel):
    """Pulled or imported iOS crash/panic report artifact."""

    filename: str
    content: str
    timestamp: datetime | None = None
    source: Literal["usb", "mock", "import"] = "usb"


class ConfigurationProfile(BaseModel):
    """Read-only summary of an installed iOS configuration profile."""

    identifier: str
    display_name: str = ""
    organization: str = ""
    description: str = ""
    payload_types: list[str] = Field(default_factory=list)
    is_mdm: bool = False
    is_managed: bool = False
    has_root_ca: bool = False
    has_vpn_or_dns: bool = False
    raw_payload: dict[str, Any] = Field(default_factory=dict)


class RegionAssessment(BaseModel):
    """Module 1 evaluation of A-number, regional suffix, supervision, and cross-checks."""

    overall_severity: Severity
    product_family: str
    a_number: str
    a_number_source: Literal["lockdown", "inferred", "manual", "missing"] = "missing"
    a_number_region: str
    storage_tier_gb: int | None = None
    sim_hardware: str
    region_code: str
    region_name: str
    region_tier: Literal["TIER_1_BEST", "TIER_2_ACCEPTABLE", "CAUTION_VERIFY", "AVOID"] = (
        "CAUTION_VERIFY"
    )
    is_supervised: bool
    model_prefix_code: str = ""
    model_prefix_label: str = ""
    device_color_name: str = ""
    findings: list[Finding] = Field(default_factory=list)
    check_coverage_url: str
    trcsl_sms_number: str
    trcsl_sms_text: str
    cross_check_prompts: list[str] = Field(default_factory=list)


class MockScenarioInfo(BaseModel):
    """Descriptor for a built-in offline demonstration scenario."""

    id: str
    label: str
    summary: str
    expected_verdict: str


class DeviceSnapshot(BaseModel):
    """Complete read-only device snapshot gathered from USB, demo mock, or imports."""

    source_mode: Literal["usb", "demo", "import"]
    scenario_id: str | None = None
    captured_at: datetime
    identity: DeviceIdentity
    battery: RawBatteryTelemetry | None = None
    crash_logs: list[RawCrashLog] = Field(default_factory=list)
    analytics_logs: list[RawCrashLog] = Field(default_factory=list)
    profiles: list[ConfigurationProfile] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class ChargeTestSummary(BaseModel):
    """Structured summary of the persistent live USB Timed Charge Test."""

    status: str = "Not started"
    elapsed_sec: int = 0
    sample_count: int = 0
    start_soc_pct: int | None = None
    current_soc_pct: int | None = None
    edge_start_soc_pct: int | None = None
    edge_end_soc_pct: int | None = None
    edge_delta_soc_pct: int | None = None
    accumulated_mah: float = 0.0
    accumulated_wh: float = 0.0
    edge_accumulated_mah: float = 0.0
    raw_current_delta_mah: int | None = None
    projected_pack_mah: float | None = None
    projected_health_pct: float | None = None
    confidence: Literal["none", "low", "medium", "high"] = "none"
    cv_taper_warning: bool = False
    avg_power_w: float | None = None
    peak_temp_c: float | None = None
    interpretation: str = ""
