"""Module 2: Deep battery forensics, boost plausibility, and USB-C Wh comparator."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from iphone_inspector.core.models import (
    Finding,
    RawBatteryTelemetry,
    Severity,
    sanitize_plist_for_json,
    worst_severity,
)

DEFAULT_NOMINAL_VOLTAGE_V = 3.86
WH_EFFICIENCY_LOW = 1.10
WH_EFFICIENCY_MID = 1.15
WH_EFFICIENCY_HIGH = 1.20


@dataclass(frozen=True, slots=True)
class BatteryPreset:
    """Factory battery specification preset for a target iPhone model."""

    product_type: str
    marketing_name: str
    design_capacity_mah: int
    nominal_voltage_v: float = DEFAULT_NOMINAL_VOLTAGE_V


BATTERY_PRESETS: dict[str, BatteryPreset] = {
    # iPhone 16 family
    "iPhone17,1": BatteryPreset("iPhone17,1", "iPhone 16 Pro", 3582),
    "iPhone17,2": BatteryPreset("iPhone17,2", "iPhone 16 Pro Max", 4685),
    "iPhone17,3": BatteryPreset("iPhone17,3", "iPhone 16", 3561),
    "iPhone17,4": BatteryPreset("iPhone17,4", "iPhone 16 Plus", 4674),
    "iPhone17,5": BatteryPreset("iPhone17,5", "iPhone 16e", 4005),
    # iPhone 15 family
    "iPhone16,1": BatteryPreset("iPhone16,1", "iPhone 15 Pro", 3274),
    "iPhone16,2": BatteryPreset("iPhone16,2", "iPhone 15 Pro Max", 4422),
    "iPhone15,4": BatteryPreset("iPhone15,4", "iPhone 15", 3349),
    "iPhone15,5": BatteryPreset("iPhone15,5", "iPhone 15 Plus", 4383),
    # iPhone 14 family
    "iPhone15,2": BatteryPreset("iPhone15,2", "iPhone 14 Pro", 3200),
    "iPhone15,3": BatteryPreset("iPhone15,3", "iPhone 14 Pro Max", 4323),
    "iPhone14,7": BatteryPreset("iPhone14,7", "iPhone 14", 3279),
    "iPhone14,8": BatteryPreset("iPhone14,8", "iPhone 14 Plus", 4325),
    # iPhone 13 family
    "iPhone14,2": BatteryPreset("iPhone14,2", "iPhone 13 Pro", 3095),
    "iPhone14,3": BatteryPreset("iPhone14,3", "iPhone 13 Pro Max", 4352),
    "iPhone14,4": BatteryPreset("iPhone14,4", "iPhone 13 mini", 2406),
    "iPhone14,5": BatteryPreset("iPhone14,5", "iPhone 13", 3227),
    # iPhone 12 family
    "iPhone13,1": BatteryPreset("iPhone13,1", "iPhone 12 mini", 2227),
    "iPhone13,2": BatteryPreset("iPhone13,2", "iPhone 12", 2815),
    "iPhone13,3": BatteryPreset("iPhone13,3", "iPhone 12 Pro", 2815),
    "iPhone13,4": BatteryPreset("iPhone13,4", "iPhone 12 Pro Max", 3687),
}


class BatteryAssessment(BaseModel):
    """Module 2 diagnostic summary of raw AppleSmartBattery telemetry."""

    overall_severity: Severity
    design_capacity_mah: int | None = None
    nominal_charge_capacity_mah: int | None = None
    apple_raw_max_capacity_mah: int | None = None
    nominal_ratio_pct: float | None = None
    raw_ratio_pct: float | None = None
    effective_real_health_pct: float | None = None
    settings_health_pct: float | None = None
    settings_health_source: Literal["manual", "analytics", "none"] = "none"
    settings_gap_pct: float | None = None
    cycle_count: int | None = None
    voltage_mv: int | None = None
    instant_amperage_ma: int | None = None
    power_w: float | None = None
    temperature_c: float | None = None
    state_of_charge_pct: int | None = None
    manufacture_date: date | None = None
    cell_disconnect_count: int | None = None
    total_operating_hours: float | None = None
    lifetime_max_temp_c: float | None = None
    lifetime_min_temp_c: float | None = None
    lifetime_max_voltage_mv: int | None = None
    lifetime_min_voltage_mv: int | None = None
    adapter_watts: float | None = None
    gas_gauge_firmware: str = ""
    battery_serial: str = ""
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
    gauge_reset_count: int | None = None
    charger_description: str = ""
    charger_voltage_mv: int | None = None
    charger_current_ma: int | None = None
    is_wireless_charging: bool | None = None
    slow_charging_reason: int | None = None
    not_charging_reason: int | None = None
    time_charging_thermally_limited_s: int | None = None
    findings: list[Finding] = Field(default_factory=list)


class WhCheckResult(BaseModel):
    """USB-C Power Meter watt-hour plausibility comparison result."""

    product_type: str | None = None
    design_capacity_mah: int
    nominal_voltage_v: float
    start_soc_pct: float
    end_soc_pct: float
    claimed_health_pct: float
    expected_min_wh: float
    expected_mid_wh: float
    expected_max_wh: float
    measured_wh: float | None = None
    estimated_health_min_pct: float | None = None
    estimated_health_mid_pct: float | None = None
    estimated_health_max_pct: float | None = None
    health_delta_pct: float | None = None
    finding: Finding | None = None


def _collect_candidate_dicts(raw: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    candidates: list[Mapping[str, Any]] = [raw]
    for nested_key in ("BatteryData", "GasGauge", "IOPMPowerSource", "AppleSmartBattery"):
        nested = raw.get(nested_key)
        if isinstance(nested, Mapping):
            candidates.append(nested)
            if nested_key == "BatteryData":
                lifetime = nested.get("LifetimeData")
                if isinstance(lifetime, Mapping):
                    candidates.append(lifetime)
    return candidates


def _lookup_value(candidates: Sequence[Mapping[str, Any]], *keys: str) -> Any:
    for mapping in candidates:
        for key in keys:
            if key in mapping and mapping[key] is not None:
                return mapping[key]
    return None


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


def _to_bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, int):
        return bool(value)
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "yes", "1"}:
            return True
        if lowered in {"false", "no", "0"}:
            return False
    return None


def _decode_signed_amperage(value: Any) -> int | None:
    raw_int = _to_int(value)
    if raw_int is None:
        return None
    if raw_int >= 2**63:
        raw_int -= 2**64
    elif raw_int > 2**31 - 1 and raw_int < 2**32:
        raw_int -= 2**32
    return raw_int


def _decode_voltage_mv(value: Any) -> int | None:
    raw_int = _to_int(value)
    if raw_int is None:
        return None
    if 0 < raw_int < 20:
        return raw_int * 1000
    return raw_int


def _decode_temperature_c(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        numeric = float(value)
    elif isinstance(value, str):
        try:
            numeric = float(value.strip())
        except ValueError:
            return None
    else:
        return None

    if 25000 <= numeric <= 36000:
        return round(numeric / 100.0 - 273.15, 2)
    if abs(numeric) >= 600:
        return round(numeric / 100.0, 2)
    if abs(numeric) > 100:
        return round(numeric / 10.0, 2)
    return round(numeric, 2)


def _decode_lifetime_temperature_c(value: Any) -> float | None:
    """Decode LifetimeData temperature register, discarding uncalibrated glitch spikes."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        numeric = float(value)
    elif isinstance(value, str):
        try:
            numeric = float(value.strip())
        except ValueError:
            return None
    else:
        return None

    if 25000 <= numeric <= 36000:
        temp_c = round(numeric / 100.0 - 273.15, 2)
    elif 1000 <= abs(numeric) <= 9999:
        temp_c = round(numeric / 100.0, 2)
    elif 100 < abs(numeric) < 1000:
        temp_c = round(numeric / 10.0, 2)
    else:
        temp_c = round(numeric, 2)

    if temp_c < -40.0 or temp_c > 80.0:
        return None
    return temp_c


def _decode_manufacture_date(value: Any) -> date | None:
    max_year = date.today().year + 1
    if isinstance(value, (bytes, bytearray)):
        value = value.replace(b"\x00", b"").decode("utf-8", errors="ignore").strip()
    if isinstance(value, datetime):
        return value.date() if 2007 <= value.year <= max_year else None
    if isinstance(value, date):
        return value if 2007 <= value.year <= max_year else None
    if isinstance(value, int) and not isinstance(value, bool) and value > 0:
        text_val = str(value)
        if len(text_val) == 8 and text_val.startswith(("19", "20")):
            try:
                parsed = datetime.strptime(text_val, "%Y%m%d").date()
                return parsed if 2007 <= parsed.year <= max_year else None
            except ValueError:
                return None
        if value <= 0xFFFF:
            # Smart Battery Data Specification 16-bit packed date:
            # bits 15..9 = year - 1980, bits 8..5 = month (1..12), bits 4..0 = day (1..31)
            year = ((value >> 9) & 0x7F) + 1980
            month = (value >> 5) & 0x0F
            day = value & 0x1F
            if 2007 <= year <= max_year:
                try:
                    return date(year, month, day)
                except ValueError:
                    return None
            return None
        raw_bytes = value.to_bytes((value.bit_length() + 7) // 8, "big")
        if len(raw_bytes) == 6 and all(0x30 <= b <= 0x39 for b in raw_bytes):
            reversed_ascii = raw_bytes.decode("ascii")[::-1]
            year = 1992 + int(reversed_ascii[0:2])
            month = int(reversed_ascii[2:4])
            day = int(reversed_ascii[4:6])
            if 2007 <= year <= max_year:
                try:
                    return date(year, month, day)
                except ValueError:
                    return None
        return None
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return None
        for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y%m%d"):
            try:
                parsed = datetime.strptime(text[:10], fmt).date()
                return parsed if 2007 <= parsed.year <= max_year else None
            except ValueError:
                continue
        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00")).date()
            return parsed if 2007 <= parsed.year <= max_year else None
        except ValueError:
            return None
    return None


def normalize_battery_payload(
    raw: Mapping[str, Any],
    *,
    captured_at: datetime | None = None,
) -> RawBatteryTelemetry:
    """Normalize flat or nested AppleSmartBattery/IOPMPowerSource dictionaries."""
    candidates = _collect_candidate_dicts(raw)

    design_capacity = _to_int(_lookup_value(candidates, "DesignCapacity", "design_capacity_mah"))
    nominal_capacity = _to_int(
        _lookup_value(candidates, "NominalChargeCapacity", "nominal_charge_capacity_mah")
    )

    raw_max_candidate = _to_int(
        _lookup_value(candidates, "AppleRawMaxCapacity", "apple_raw_max_capacity_mah")
    )
    if raw_max_candidate is None:
        fallback_max = _to_int(_lookup_value(candidates, "MaxCapacity"))
        # MaxCapacity <= 100 on iOS represents percentage, not mAh.
        if fallback_max is not None and fallback_max > 200:
            raw_max_candidate = fallback_max

    raw_current = _to_int(
        _lookup_value(
            candidates, "AppleRawCurrentCapacity", "apple_raw_current_capacity_mah"
        )
    )
    cycle_count = _to_int(_lookup_value(candidates, "CycleCount", "cycle_count"))
    voltage_mv = _decode_voltage_mv(_lookup_value(candidates, "Voltage", "voltage_mv"))
    amperage_ma = _decode_signed_amperage(
        _lookup_value(candidates, "InstantAmperage", "Amperage", "instant_amperage_ma")
    )
    temperature_c = _decode_temperature_c(
        _lookup_value(candidates, "Temperature", "temperature_c")
    )

    soc = _to_int(
        _lookup_value(candidates, "CurrentCapacity", "StateOfCharge", "state_of_charge_pct")
    )
    if soc is not None and not (0 <= soc <= 100):
        soc = None

    is_charging = _to_bool(_lookup_value(candidates, "IsCharging", "is_charging"))
    external_connected = _to_bool(
        _lookup_value(candidates, "ExternalConnected", "external_connected")
    )
    serial_val = _lookup_value(candidates, "Serial", "BatterySerialNumber", "serial")
    serial = str(serial_val).strip() if serial_val is not None else ""
    manufacture_date = _decode_manufacture_date(
        _lookup_value(candidates, "ManufactureDate", "manufacture_date")
    )

    cell_disconnect_count = _to_int(
        _lookup_value(candidates, "BatteryCellDisconnectCount", "cell_disconnect_count")
    )
    raw_op_time = _to_int(
        _lookup_value(candidates, "TotalOperatingTime", "total_operating_hours")
    )
    total_operating_hours: float | None = None
    if raw_op_time is not None and raw_op_time >= 0:
        # LifetimeData TotalOperatingTime is reported in hours (occasionally minutes if huge).
        total_operating_hours = float(raw_op_time)

    lifetime_max_temp_c = _decode_lifetime_temperature_c(
        _lookup_value(candidates, "MaximumTemperature", "lifetime_max_temp_c")
    )
    lifetime_min_temp_c = _decode_lifetime_temperature_c(
        _lookup_value(candidates, "MinimumTemperature", "lifetime_min_temp_c")
    )
    lifetime_avg_temp_c = _decode_lifetime_temperature_c(
        _lookup_value(candidates, "AverageTemperature", "lifetime_avg_temp_c")
    )
    if (
        lifetime_min_temp_c is not None
        and lifetime_max_temp_c is not None
        and lifetime_max_temp_c < lifetime_min_temp_c
    ):
        if lifetime_avg_temp_c is not None:
            if lifetime_min_temp_c > lifetime_avg_temp_c:
                lifetime_min_temp_c = None
            if lifetime_max_temp_c < lifetime_avg_temp_c:
                lifetime_max_temp_c = None
        else:
            lifetime_min_temp_c = None
            lifetime_max_temp_c = None

    lifetime_max_voltage_mv = _decode_voltage_mv(
        _lookup_value(candidates, "MaximumPackVoltage", "lifetime_max_voltage_mv")
    )
    lifetime_min_voltage_mv = _decode_voltage_mv(
        _lookup_value(candidates, "MinimumPackVoltage", "lifetime_min_voltage_mv")
    )
    lifetime_max_charge_current_ma = _decode_signed_amperage(
        _lookup_value(candidates, "MaximumChargeCurrent", "lifetime_max_charge_current_ma")
    )
    lifetime_max_discharge_current_ma = _decode_signed_amperage(
        _lookup_value(
            candidates, "MaximumDischargeCurrent", "lifetime_max_discharge_current_ma"
        )
    )
    lifetime_max_fcc_mah = _to_int(
        _lookup_value(candidates, "MaximumFCC", "lifetime_max_fcc_mah")
    )
    lifetime_min_fcc_mah = _to_int(
        _lookup_value(candidates, "MinimumFCC", "lifetime_min_fcc_mah")
    )
    lifetime_max_qmax_mah = _to_int(
        _lookup_value(candidates, "MaximumQmax", "lifetime_max_qmax_mah")
    )
    lifetime_min_qmax_mah = _to_int(
        _lookup_value(candidates, "MinimumQmax", "lifetime_min_qmax_mah")
    )

    weighted_ra_raw = _lookup_value(
        candidates, "WeightedRa", "ChemicalWeightedRa", "weighted_ra"
    )
    if isinstance(weighted_ra_raw, (list, tuple)) and weighted_ra_raw:
        weighted_ra = _to_int(weighted_ra_raw[0])
    else:
        weighted_ra = _to_int(weighted_ra_raw)

    battery_health_metric = _to_int(
        _lookup_value(candidates, "BatteryHealthMetric", "battery_health_metric")
    )
    daily_max_soc = _to_int(_lookup_value(candidates, "DailyMaxSoc", "daily_max_soc"))
    daily_min_soc = _to_int(_lookup_value(candidates, "DailyMinSoc", "daily_min_soc"))
    gauge_reset_count = _to_int(
        _lookup_value(candidates, "GaugeResetCounter", "ResetCnt", "gauge_reset_count")
    )

    adapter_watts: float | None = None
    charger_description = ""
    adapter_voltage_mv: int | None = None
    is_wireless_charging: bool | None = _to_bool(raw.get("is_wireless_charging"))
    adapter_details = raw.get("AdapterDetails")
    if isinstance(adapter_details, Mapping):
        watts_raw = adapter_details.get("Watts")
        if isinstance(watts_raw, (int, float)) and not isinstance(watts_raw, bool):
            adapter_watts = round(float(watts_raw), 1)
        desc_raw = adapter_details.get("Description")
        if desc_raw is not None:
            charger_description = str(desc_raw).strip()
        adapter_voltage_mv = _decode_voltage_mv(adapter_details.get("AdapterVoltage"))
        if is_wireless_charging is None:
            is_wireless_charging = _to_bool(adapter_details.get("IsWireless"))
    if adapter_watts is None and isinstance(raw.get("adapter_watts"), (int, float)):
        adapter_watts = round(float(raw["adapter_watts"]), 1)
    if not charger_description and isinstance(raw.get("charger_description"), str):
        charger_description = raw["charger_description"].strip()

    charger_data = raw.get("ChargerData")
    charger_candidates: list[Mapping[str, Any]] = [raw]
    if isinstance(charger_data, Mapping):
        charger_candidates.insert(0, charger_data)
    charger_voltage_mv = (
        _decode_voltage_mv(
            _lookup_value(charger_candidates, "ChargingVoltage", "charger_voltage_mv")
        )
        or adapter_voltage_mv
    )
    charger_current_ma = _decode_signed_amperage(
        _lookup_value(charger_candidates, "ChargingCurrent", "charger_current_ma")
    )
    slow_charging_reason = _to_int(
        _lookup_value(charger_candidates, "SlowChargingReason", "slow_charging_reason")
    )
    not_charging_reason = _to_int(
        _lookup_value(charger_candidates, "NotChargingReason", "not_charging_reason")
    )
    time_charging_thermally_limited_s = _to_int(
        _lookup_value(
            charger_candidates,
            "TimeChargingThermallyLimited",
            "time_charging_thermally_limited_s",
        )
    )

    gg_fw_val = _lookup_value(candidates, "GasGaugeFirmwareVersion", "gas_gauge_firmware")
    gas_gauge_firmware = str(gg_fw_val).strip() if gg_fw_val is not None else ""

    sanitized_raw = sanitize_plist_for_json(raw)
    return RawBatteryTelemetry(
        design_capacity_mah=design_capacity,
        nominal_charge_capacity_mah=nominal_capacity,
        apple_raw_max_capacity_mah=raw_max_candidate,
        apple_raw_current_capacity_mah=raw_current,
        cycle_count=cycle_count,
        voltage_mv=voltage_mv,
        instant_amperage_ma=amperage_ma,
        temperature_c=temperature_c,
        state_of_charge_pct=soc,
        is_charging=is_charging,
        external_connected=external_connected,
        serial=serial,
        manufacture_date=manufacture_date,
        cell_disconnect_count=cell_disconnect_count,
        total_operating_hours=total_operating_hours,
        lifetime_max_temp_c=lifetime_max_temp_c,
        lifetime_min_temp_c=lifetime_min_temp_c,
        lifetime_max_voltage_mv=lifetime_max_voltage_mv,
        lifetime_min_voltage_mv=lifetime_min_voltage_mv,
        adapter_watts=adapter_watts,
        gas_gauge_firmware=gas_gauge_firmware,
        lifetime_avg_temp_c=lifetime_avg_temp_c,
        lifetime_max_charge_current_ma=lifetime_max_charge_current_ma,
        lifetime_max_discharge_current_ma=lifetime_max_discharge_current_ma,
        lifetime_max_fcc_mah=lifetime_max_fcc_mah,
        lifetime_min_fcc_mah=lifetime_min_fcc_mah,
        lifetime_max_qmax_mah=lifetime_max_qmax_mah,
        lifetime_min_qmax_mah=lifetime_min_qmax_mah,
        weighted_ra=weighted_ra,
        battery_health_metric=battery_health_metric,
        daily_max_soc=daily_max_soc,
        daily_min_soc=daily_min_soc,
        gauge_reset_count=gauge_reset_count,
        charger_description=charger_description,
        charger_voltage_mv=charger_voltage_mv,
        charger_current_ma=charger_current_ma,
        is_wireless_charging=is_wireless_charging,
        slow_charging_reason=slow_charging_reason,
        not_charging_reason=not_charging_reason,
        time_charging_thermally_limited_s=time_charging_thermally_limited_s,
        raw_source=sanitized_raw if isinstance(sanitized_raw, dict) else {},
        captured_at=captured_at or datetime.now(UTC),
    )


def analyze_battery(
    telemetry: RawBatteryTelemetry,
    *,
    product_type: str = "",
    settings_health_pct: float | None = None,
    analytics_max_capacity_pct: float | None = None,
    first_use_date: date | None = None,
    documented_replacement: bool = False,
    reference_date: date | None = None,
) -> BatteryAssessment:
    """Run Module 2 capacity ratio, Settings-gap, and boost plausibility checks."""
    findings: list[Finding] = []
    design = telemetry.design_capacity_mah
    nominal = telemetry.nominal_charge_capacity_mah
    raw_max = telemetry.apple_raw_max_capacity_mah

    effective_settings_pct: float | None = settings_health_pct
    settings_health_source: Literal["manual", "analytics", "none"] = "none"
    if settings_health_pct is not None:
        settings_health_source = "manual"
    elif analytics_max_capacity_pct is not None:
        effective_settings_pct = analytics_max_capacity_pct
        settings_health_source = "analytics"

    nominal_ratio_pct: float | None = None
    raw_ratio_pct: float | None = None
    if design is not None and design > 0:
        if nominal is not None and nominal > 0:
            nominal_ratio_pct = round((nominal / design) * 100.0, 1)
        if raw_max is not None and raw_max > 0:
            raw_ratio_pct = round((raw_max / design) * 100.0, 1)

    available_ratios = [r for r in (nominal_ratio_pct, raw_ratio_pct) if r is not None]
    effective_real_health = round(min(available_ratios), 1) if available_ratios else None

    settings_gap_pct: float | None = None
    if effective_settings_pct is not None and effective_real_health is not None:
        settings_gap_pct = round(effective_settings_pct - effective_real_health, 1)

    power_w: float | None = None
    if telemetry.voltage_mv is not None and telemetry.instant_amperage_ma is not None:
        power_w = round(
            (telemetry.voltage_mv / 1000.0) * (telemetry.instant_amperage_ma / 1000.0),
            2,
        )

    if effective_real_health is None:
        findings.append(
            Finding(
                code="BATTERY_CAPACITY_UNAVAILABLE",
                module="M2",
                severity=Severity.CAUTION,
                title="Raw battery capacity fields unavailable",
                detail=(
                    "DesignCapacity or raw capacity keys were missing from battery telemetry. "
                    "Cross-check with 3uTools / iMazing and a USB-C Wh charge test."
                ),
            )
        )
    elif effective_real_health < 78.0:
        findings.append(
            Finding(
                code="BATTERY_CRITICAL_DEGRADATION",
                module="M2",
                severity=Severity.AVOID,
                title=f"Severely degraded battery ({effective_real_health:.1f}% real capacity)",
                detail=(
                    "Raw capacity is below 78% of factory design capacity. Expect rapid "
                    "drain or service replacement cost immediately after purchase."
                ),
                evidence={"effective_real_health_pct": effective_real_health},
            )
        )
    elif effective_real_health < 85.0:
        findings.append(
            Finding(
                code="BATTERY_MODERATE_DEGRADATION",
                module="M2",
                severity=Severity.CAUTION,
                title=f"Aged battery capacity ({effective_real_health:.1f}% real capacity)",
                detail=(
                    "Raw battery health sits in the 78–85% range; factor battery replacement "
                    "into price negotiation."
                ),
                evidence={"effective_real_health_pct": effective_real_health},
            )
        )
    else:
        findings.append(
            Finding(
                code="BATTERY_CAPACITY_HEALTHY",
                module="M2",
                severity=Severity.PASS,
                title=f"Raw battery capacity healthy ({effective_real_health:.1f}%)",
                detail=(
                    "Nominal and raw AppleSmartBattery capacity ratios are >= 85% of "
                    "factory design capacity."
                ),
                evidence={"effective_real_health_pct": effective_real_health},
            )
        )

    if settings_gap_pct is not None and effective_settings_pct is not None:
        source_label = (
            "iOS Analytics"
            if settings_health_source == "analytics"
            else "iOS Settings"
        )
        if settings_gap_pct >= 10.0:
            findings.append(
                Finding(
                    code="BATTERY_SETTINGS_GAP_BOOST",
                    module="M2",
                    severity=Severity.AVOID,
                    title=(
                        f"Battery boost suspected: {source_label} shows "
                        f"{effective_settings_pct:.0f}% vs {effective_real_health:.1f}% raw "
                        f"({settings_gap_pct:+.1f} pp)"
                    ),
                    detail=(
                        f"{source_label} Maximum Capacity exceeds raw AppleSmartBattery "
                        "capacity by >= 10 percentage points — classic BMS boost symptom."
                    ),
                    evidence={
                        "settings_health_pct": effective_settings_pct,
                        "settings_health_source": settings_health_source,
                        "effective_real_health_pct": effective_real_health,
                        "gap_pct": settings_gap_pct,
                    },
                )
            )
        elif settings_gap_pct >= 5.0:
            findings.append(
                Finding(
                    code="BATTERY_SETTINGS_GAP_MINOR",
                    module="M2",
                    severity=Severity.CAUTION,
                    title=(
                        f"{source_label} vs raw battery gap ({settings_gap_pct:+.1f} pp) — "
                        "verify with timed charge test"
                    ),
                    detail=(
                        f"Minor divergence between {source_label} percentage and raw capacity "
                        "ratios; confirm real capacity with a 10-minute USB charge test."
                    ),
                    evidence={
                        "gap_pct": settings_gap_pct,
                        "settings_health_source": settings_health_source,
                    },
                )
            )

    cycles = telemetry.cycle_count
    if cycles is not None:
        high_health_claim = (
            effective_real_health is not None and effective_real_health >= 98.0
        ) or (effective_settings_pct is not None and effective_settings_pct >= 99.0)
        if high_health_claim and cycles > 400:
            findings.append(
                Finding(
                    code="BATTERY_IMPLAUSIBLE_HIGH_HEALTH_CYCLES",
                    module="M2",
                    severity=Severity.AVOID,
                    title=(
                        f"Implausible health at {cycles} cycles — BMS boost suspected"
                    ),
                    detail=(
                        f"Reported health >= 98–99% at {cycles} charge cycles contradicts "
                        "normal Li-ion aging curves and strongly indicates BMS reset/boosting."
                    ),
                    evidence={
                        "cycle_count": cycles,
                        "effective_real_health_pct": effective_real_health,
                        "settings_health_pct": effective_settings_pct,
                    },
                )
            )

        if first_use_date is not None and not documented_replacement:
            today = reference_date or date.today()
            age_days = (today - first_use_date).days
            very_high_health = (
                (effective_real_health is not None and effective_real_health >= 99.0)
                or (effective_settings_pct is not None and effective_settings_pct >= 99.0)
            )
            if age_days >= 540 and cycles < 20 and very_high_health:
                findings.append(
                    Finding(
                        code="BATTERY_SUSPICIOUS_LOW_CYCLES_OLD_DEVICE",
                        module="M2",
                        severity=Severity.CAUTION,
                        title=(
                            f"Only {cycles} cycles on a {age_days}-day-old device "
                            "without documented battery replacement"
                        ),
                        detail=(
                            "Near-zero cycle count paired with 99–100% health on an older "
                            "iPhone requires Apple Parts & Service History proof of an "
                            "authorized Genuine battery replacement."
                        ),
                        evidence={"cycle_count": cycles, "device_age_days": age_days},
                    )
                )

    if (
        telemetry.manufacture_date is not None
        and first_use_date is not None
        and telemetry.manufacture_date > first_use_date
    ):
        findings.append(
            Finding(
                code="BATTERY_MFG_AFTER_FIRST_USE",
                module="M2",
                severity=Severity.AVOID,
                title=(
                    f"Battery manufacture date ({telemetry.manufacture_date.isoformat()}) "
                    f"is newer than first use ({first_use_date.isoformat()})"
                ),
                detail=(
                    "A battery manufactured after the iPhone's first activation date "
                    "indicates an undocumented replacement or reprogrammed BMS date."
                ),
                evidence={
                    "manufacture_date": telemetry.manufacture_date.isoformat(),
                    "first_use_date": first_use_date.isoformat(),
                },
            )
        )

    if (
        nominal_ratio_pct is not None
        and raw_ratio_pct is not None
        and abs(nominal_ratio_pct - raw_ratio_pct) >= 12.0
    ):
        findings.append(
            Finding(
                code="BATTERY_NOMINAL_RAW_DIVERGENCE",
                module="M2",
                severity=Severity.CAUTION,
                title=(
                    f"Nominal ({nominal_ratio_pct:.1f}%) vs RawMax ({raw_ratio_pct:.1f}%) "
                    "capacity divergence"
                ),
                detail=(
                    "Large gap between NominalChargeCapacity and AppleRawMaxCapacity "
                    "suggests uncalibrated gas gauge or recent BMS tampering."
                ),
                evidence={
                    "nominal_ratio_pct": nominal_ratio_pct,
                    "raw_ratio_pct": raw_ratio_pct,
                },
            )
        )

    if telemetry.temperature_c is not None and (
        telemetry.temperature_c > 42.0 or telemetry.temperature_c < 0.0
    ):
        findings.append(
            Finding(
                code="BATTERY_TEMPERATURE_ANOMALY",
                module="M2",
                severity=Severity.CAUTION,
                title=f"Abnormal battery temperature ({telemetry.temperature_c:.1f} °C)",
                detail=(
                    "Battery thermistor reading is outside safe operating bounds (0–42 °C), "
                    "indicating thermal stress or faulty thermistor/flex."
                ),
                evidence={"temperature_c": telemetry.temperature_c},
            )
        )

    if (
        telemetry.cell_disconnect_count is not None
        and telemetry.cell_disconnect_count >= 1
        and not documented_replacement
    ):
        findings.append(
            Finding(
                code="BATTERY_CELL_DISCONNECT_DETECTED",
                module="M2",
                severity=Severity.CAUTION,
                title=(
                    f"Battery cell disconnect recorded ({telemetry.cell_disconnect_count} time(s))"
                ),
                detail=(
                    "BatteryCellDisconnectCount >= 1 indicates the battery FPC was previously "
                    "disconnected or the device was opened. Inspect Parts & Service History and "
                    "pentalobe screws."
                ),
                evidence={"cell_disconnect_count": telemetry.cell_disconnect_count},
            )
        )

    if (
        telemetry.total_operating_hours is not None
        and telemetry.total_operating_hours >= 2000.0
        and cycles is not None
        and cycles < 25
        and not documented_replacement
    ):
        findings.append(
            Finding(
                code="BATTERY_OPERATING_HOURS_CYCLE_MISMATCH",
                module="M2",
                severity=Severity.AVOID,
                title=(
                    f"High operating hours ({int(telemetry.total_operating_hours)} h) "
                    f"vs only {cycles} cycle(s)"
                ),
                detail=(
                    "Battery LifetimeData shows thousands of operating hours while CycleCount "
                    "is near zero without an Apple replacement receipt — strong BMS reset."
                ),
                evidence={
                    "total_operating_hours": telemetry.total_operating_hours,
                    "cycle_count": cycles,
                },
            )
        )

    preset = BATTERY_PRESETS.get(product_type.strip())
    if preset is not None and design is not None and design > 0:
        diff_ratio = abs(design - preset.design_capacity_mah) / preset.design_capacity_mah
        if diff_ratio > 0.05:
            findings.append(
                Finding(
                    code="BATTERY_DESIGN_CAPACITY_MISMATCH",
                    module="M2",
                    severity=Severity.CAUTION,
                    title=(
                        f"DesignCapacity ({design} mAh) differs from {preset.marketing_name} "
                        f"spec ({preset.design_capacity_mah} mAh)"
                    ),
                    detail=(
                        "Reported DesignCapacity diverges > 5% from Apple factory pack capacity "
                        "— inspect for non-OEM aftermarket battery cell or logic-board swap."
                    ),
                    evidence={
                        "reported_design_mah": design,
                        "expected_design_mah": preset.design_capacity_mah,
                        "product_type": product_type,
                    },
                )
            )

    if telemetry.weighted_ra is not None and telemetry.weighted_ra >= 400:
        findings.append(
            Finding(
                code="BATTERY_HIGH_INTERNAL_RESISTANCE",
                module="M2",
                severity=Severity.CAUTION,
                title=f"Elevated cell internal resistance (WeightedRa: {telemetry.weighted_ra})",
                detail=(
                    "Battery gas-gauge WeightedRa impedance is >= 400, typical of aged cells "
                    "prone to voltage sag under peak load or cold weather."
                ),
                evidence={"weighted_ra": telemetry.weighted_ra},
            )
        )

    if telemetry.gauge_reset_count is not None and telemetry.gauge_reset_count > 0:
        findings.append(
            Finding(
                code="BATTERY_GAUGE_RESETS_RECORDED",
                module="M2",
                severity=Severity.INFO,
                title=f"Gas gauge reset counter = {telemetry.gauge_reset_count}",
                detail=(
                    "AppleSmartBattery recorded gas-gauge reset event(s). Correlate with cell "
                    "disconnects and Settings vs Raw health gap."
                ),
                evidence={"gauge_reset_count": telemetry.gauge_reset_count},
            )
        )

    return BatteryAssessment(
        overall_severity=worst_severity(f.severity for f in findings),
        design_capacity_mah=design,
        nominal_charge_capacity_mah=nominal,
        apple_raw_max_capacity_mah=raw_max,
        nominal_ratio_pct=nominal_ratio_pct,
        raw_ratio_pct=raw_ratio_pct,
        effective_real_health_pct=effective_real_health,
        settings_health_pct=effective_settings_pct,
        settings_health_source=settings_health_source,
        settings_gap_pct=settings_gap_pct,
        cycle_count=cycles,
        voltage_mv=telemetry.voltage_mv,
        instant_amperage_ma=telemetry.instant_amperage_ma,
        power_w=power_w,
        temperature_c=telemetry.temperature_c,
        state_of_charge_pct=telemetry.state_of_charge_pct,
        manufacture_date=telemetry.manufacture_date,
        cell_disconnect_count=telemetry.cell_disconnect_count,
        total_operating_hours=telemetry.total_operating_hours,
        lifetime_max_temp_c=telemetry.lifetime_max_temp_c,
        lifetime_min_temp_c=telemetry.lifetime_min_temp_c,
        lifetime_max_voltage_mv=telemetry.lifetime_max_voltage_mv,
        lifetime_min_voltage_mv=telemetry.lifetime_min_voltage_mv,
        adapter_watts=telemetry.adapter_watts,
        gas_gauge_firmware=telemetry.gas_gauge_firmware,
        battery_serial=telemetry.serial,
        lifetime_avg_temp_c=telemetry.lifetime_avg_temp_c,
        lifetime_max_charge_current_ma=telemetry.lifetime_max_charge_current_ma,
        lifetime_max_discharge_current_ma=telemetry.lifetime_max_discharge_current_ma,
        lifetime_max_fcc_mah=telemetry.lifetime_max_fcc_mah,
        lifetime_min_fcc_mah=telemetry.lifetime_min_fcc_mah,
        lifetime_max_qmax_mah=telemetry.lifetime_max_qmax_mah,
        lifetime_min_qmax_mah=telemetry.lifetime_min_qmax_mah,
        weighted_ra=telemetry.weighted_ra,
        battery_health_metric=telemetry.battery_health_metric,
        daily_max_soc=telemetry.daily_max_soc,
        daily_min_soc=telemetry.daily_min_soc,
        gauge_reset_count=telemetry.gauge_reset_count,
        charger_description=telemetry.charger_description,
        charger_voltage_mv=telemetry.charger_voltage_mv,
        charger_current_ma=telemetry.charger_current_ma,
        is_wireless_charging=telemetry.is_wireless_charging,
        slow_charging_reason=telemetry.slow_charging_reason,
        not_charging_reason=telemetry.not_charging_reason,
        time_charging_thermally_limited_s=telemetry.time_charging_thermally_limited_s,
        findings=findings,
    )


def detect_frozen_telemetry(
    samples: Sequence[RawBatteryTelemetry],
    *,
    min_samples: int = 5,
) -> Finding | None:
    """Detect frozen voltage/amperage/temperature telemetry during live charging."""
    if len(samples) < min_samples:
        return None
    window = samples[-min_samples:]
    if not any(sample.is_charging for sample in window):
        return None
    signatures = {
        (sample.voltage_mv, sample.instant_amperage_ma, sample.temperature_c)
        for sample in window
    }
    if len(signatures) == 1:
        return Finding(
            code="BATTERY_TELEMETRY_FROZEN",
            module="M2",
            severity=Severity.CAUTION,
            title=f"Charging telemetry remained completely static across {min_samples} polls",
            detail=(
                "Voltage, current, and temperature did not change while charging. "
                "Verify charging IC/USB-C cable stability and live current draw."
            ),
            evidence={"sample_count": min_samples},
        )
    return None


def evaluate_wh_check(
    *,
    claimed_health_pct: float,
    measured_wh: float | None = None,
    product_type: str | None = None,
    design_capacity_mah: int | None = None,
    start_soc_pct: float = 20.0,
    end_soc_pct: float = 80.0,
    nominal_voltage_v: float = DEFAULT_NOMINAL_VOLTAGE_V,
) -> WhCheckResult:
    """Compare USB-C Power Meter watt-hours against expected 20% -> 80% battery intake."""
    if claimed_health_pct <= 0 or claimed_health_pct > 120:
        raise ValueError("claimed_health_pct must be between 0 and 120")
    if start_soc_pct < 0 or end_soc_pct > 100 or end_soc_pct <= start_soc_pct:
        raise ValueError("end_soc_pct must be greater than start_soc_pct within 0..100")
    if nominal_voltage_v <= 0:
        raise ValueError("nominal_voltage_v must be positive")
    if measured_wh is not None and measured_wh <= 0:
        raise ValueError("measured_wh must be positive")

    resolved_capacity = design_capacity_mah
    if resolved_capacity is None and product_type is not None:
        preset = BATTERY_PRESETS.get(product_type)
        if preset is not None:
            resolved_capacity = preset.design_capacity_mah

    if resolved_capacity is None or resolved_capacity <= 0:
        raise ValueError(
            "Valid design_capacity_mah or known product_type preset is required"
        )

    design_ah = resolved_capacity / 1000.0
    delta_soc = (end_soc_pct - start_soc_pct) / 100.0
    claimed_ratio = claimed_health_pct / 100.0

    full_100_base_wh = design_ah * nominal_voltage_v * delta_soc
    claimed_base_wh = full_100_base_wh * claimed_ratio

    expected_min_wh = round(claimed_base_wh * WH_EFFICIENCY_LOW, 2)
    expected_mid_wh = round(claimed_base_wh * WH_EFFICIENCY_MID, 2)
    expected_max_wh = round(claimed_base_wh * WH_EFFICIENCY_HIGH, 2)

    est_min_pct: float | None = None
    est_mid_pct: float | None = None
    est_max_pct: float | None = None
    health_delta_pct: float | None = None
    finding: Finding | None = None

    if measured_wh is not None:
        est_min_pct = round(
            (measured_wh / (full_100_base_wh * WH_EFFICIENCY_HIGH)) * 100.0, 1
        )
        est_mid_pct = round(
            (measured_wh / (full_100_base_wh * WH_EFFICIENCY_MID)) * 100.0, 1
        )
        est_max_pct = round(
            (measured_wh / (full_100_base_wh * WH_EFFICIENCY_LOW)) * 100.0, 1
        )
        health_delta_pct = round(claimed_health_pct - est_mid_pct, 1)

        if (
            measured_wh >= expected_min_wh * 0.96
            and measured_wh <= expected_max_wh * 1.08
        ):
            finding = Finding(
                code="WH_CONSISTENT",
                module="M2",
                severity=Severity.PASS,
                title=(
                    f"Measured {measured_wh:.2f} Wh matches claimed "
                    f"{claimed_health_pct:.0f}% health"
                ),
                detail=(
                    f"USB-C intake falls inside expected {expected_min_wh:.2f}–"
                    f"{expected_max_wh:.2f} Wh window (estimated real health ~{est_mid_pct:.1f}%)."
                ),
                evidence={
                    "measured_wh": measured_wh,
                    "expected_min_wh": expected_min_wh,
                    "expected_max_wh": expected_max_wh,
                    "estimated_health_mid_pct": est_mid_pct,
                },
            )
        elif health_delta_pct >= 10.0:
            finding = Finding(
                code="WH_BOOST_SUSPECTED",
                module="M2",
                severity=Severity.AVOID,
                title=(
                    f"Measured {measured_wh:.2f} Wh implies ~{est_mid_pct:.1f}% real health "
                    f"vs {claimed_health_pct:.0f}% claimed"
                ),
                detail=(
                    f"Measured energy is {health_delta_pct:.1f} percentage points below the "
                    f"claimed {claimed_health_pct:.0f}% capacity ({expected_min_wh:.2f}–"
                    f"{expected_max_wh:.2f} Wh expected). Strong indicator of BMS boosting."
                ),
                evidence={
                    "measured_wh": measured_wh,
                    "estimated_health_mid_pct": est_mid_pct,
                    "health_delta_pct": health_delta_pct,
                },
            )
        elif measured_wh < expected_min_wh:
            finding = Finding(
                code="WH_BELOW_EXPECTED",
                module="M2",
                severity=Severity.CAUTION,
                title=(
                    f"Measured {measured_wh:.2f} Wh is slightly below expected "
                    f"{expected_min_wh:.2f}–{expected_max_wh:.2f} Wh"
                ),
                detail=(
                    f"Estimated real battery health is ~{est_mid_pct:.1f}%. Repeat a clean "
                    "charge pass with screen off before finalizing."
                ),
                evidence={
                    "measured_wh": measured_wh,
                    "estimated_health_mid_pct": est_mid_pct,
                },
            )
        else:
            finding = Finding(
                code="WH_ABOVE_EXPECTED",
                module="M2",
                severity=Severity.INFO,
                title=(
                    f"Measured {measured_wh:.2f} Wh exceeds upper window "
                    f"({expected_max_wh:.2f} Wh)"
                ),
                detail=(
                    "Higher intake than expected typically occurs when screen-on usage, "
                    "cellular radio, or wireless heat losses occurred during charging."
                ),
                evidence={"measured_wh": measured_wh, "expected_max_wh": expected_max_wh},
            )

    return WhCheckResult(
        product_type=product_type,
        design_capacity_mah=resolved_capacity,
        nominal_voltage_v=nominal_voltage_v,
        start_soc_pct=start_soc_pct,
        end_soc_pct=end_soc_pct,
        claimed_health_pct=claimed_health_pct,
        expected_min_wh=expected_min_wh,
        expected_mid_wh=expected_mid_wh,
        expected_max_wh=expected_max_wh,
        measured_wh=measured_wh,
        estimated_health_min_pct=est_min_pct,
        estimated_health_mid_pct=est_mid_pct,
        estimated_health_max_pct=est_max_pct,
        health_delta_pct=health_delta_pct,
        finding=finding,
    )
