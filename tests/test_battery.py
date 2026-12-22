from datetime import UTC, date, datetime, timedelta

import pytest

from iphone_inspector.analyzers.battery import (
    analyze_battery,
    detect_frozen_telemetry,
    evaluate_wh_check,
    normalize_battery_payload,
)
from iphone_inspector.core.mock_provider import MockDeviceProvider
from iphone_inspector.core.models import RawBatteryTelemetry, Severity


def _make_battery(
    *,
    design_capacity_mah: int = 3582,
    nominal_charge_capacity_mah: int | None = 3367,
    apple_raw_max_capacity_mah: int | None = 3380,
    apple_raw_current_capacity_mah: int | None = 2163,
    cycle_count: int | None = 118,
    voltage_mv: int | None = 4180,
    instant_amperage_ma: int | None = 1450,
    temperature_c: float | None = 29.4,
    state_of_charge_pct: int | None = 64,
    is_charging: bool | None = True,
    external_connected: bool | None = True,
    serial: str = "F8Y44120001MOCK",
    manufacture_date: date | None = date(2024, 10, 12),
    captured_at: datetime | None = None,
) -> RawBatteryTelemetry:
    return RawBatteryTelemetry(
        design_capacity_mah=design_capacity_mah,
        nominal_charge_capacity_mah=nominal_charge_capacity_mah,
        apple_raw_max_capacity_mah=apple_raw_max_capacity_mah,
        apple_raw_current_capacity_mah=apple_raw_current_capacity_mah,
        cycle_count=cycle_count,
        voltage_mv=voltage_mv,
        instant_amperage_ma=instant_amperage_ma,
        temperature_c=temperature_c,
        state_of_charge_pct=state_of_charge_pct,
        is_charging=is_charging,
        external_connected=external_connected,
        serial=serial,
        manufacture_date=manufacture_date,
        raw_source={},
        captured_at=captured_at or datetime.now(UTC),
    )


def test_normalize_flat_apple_smart_battery_payload() -> None:
    raw = {
        "DesignCapacity": 3582,
        "NominalChargeCapacity": 3367,
        "AppleRawMaxCapacity": 3380,
        "AppleRawCurrentCapacity": 2163,
        "CycleCount": 118,
        "Voltage": 4180,
        "InstantAmperage": 1450,
        "Temperature": 2940,
        "ManufactureDate": "2024-10-12",
        "Serial": "F8Y44120001MOCK",
        "IsCharging": True,
        "ExternalConnected": True,
        "CurrentCapacity": 64,
    }
    telemetry = normalize_battery_payload(raw)
    assert telemetry.design_capacity_mah == 3582
    assert telemetry.nominal_charge_capacity_mah == 3367
    assert telemetry.apple_raw_max_capacity_mah == 3380
    assert telemetry.apple_raw_current_capacity_mah == 2163
    assert telemetry.cycle_count == 118
    assert telemetry.voltage_mv == 4180
    assert telemetry.instant_amperage_ma == 1450
    assert telemetry.temperature_c == pytest.approx(29.4)
    assert telemetry.manufacture_date == date(2024, 10, 12)
    assert telemetry.serial == "F8Y44120001MOCK"
    assert telemetry.is_charging is True
    assert telemetry.external_connected is True
    assert telemetry.state_of_charge_pct == 64


def test_normalize_nested_battery_data_and_twos_complement() -> None:
    packed_mfg = ((2024 - 1980) << 9) | (10 << 5) | 12
    raw = {
        "CurrentCapacity": 55,
        "MaxCapacity": 100,
        "IsCharging": False,
        "ExternalConnected": False,
        "BatteryData": {
            "DesignCapacity": 3274,
            "NominalChargeCapacity": 2980,
            "AppleRawMaxCapacity": 3010,
            "CycleCount": 240,
            "Voltage": 3910,
            "InstantAmperage": (2**64) - 450,
            "Temperature": 312,
            "ManufactureDate": packed_mfg,
            "Serial": "F8Y43100009MOCK",
        },
    }
    telemetry = normalize_battery_payload(raw)
    assert telemetry.design_capacity_mah == 3274
    assert telemetry.nominal_charge_capacity_mah == 2980
    assert telemetry.apple_raw_max_capacity_mah == 3010
    assert telemetry.cycle_count == 240
    assert telemetry.voltage_mv == 3910
    assert telemetry.instant_amperage_ma == -450
    assert telemetry.temperature_c == pytest.approx(31.2)
    assert telemetry.manufacture_date == date(2024, 10, 12)
    assert telemetry.state_of_charge_pct == 55


def test_normalize_empty_payload_graceful() -> None:
    telemetry = normalize_battery_payload({})
    assert telemetry.design_capacity_mah is None
    assert telemetry.nominal_charge_capacity_mah is None
    assert telemetry.apple_raw_max_capacity_mah is None
    assert telemetry.cycle_count is None
    assert telemetry.voltage_mv is None
    assert telemetry.instant_amperage_ma is None
    assert telemetry.temperature_c is None
    assert telemetry.manufacture_date is None


def test_analyze_battery_healthy_clean() -> None:
    telemetry = _make_battery()
    assessment = analyze_battery(
        telemetry,
        settings_health_pct=94.0,
        first_use_date=date(2024, 11, 15),
        reference_date=date(2025, 6, 1),
    )
    assert assessment.overall_severity == Severity.PASS
    assert assessment.nominal_ratio_pct == pytest.approx(94.0, abs=0.1)
    assert assessment.raw_ratio_pct == pytest.approx(94.4, abs=0.1)
    assert assessment.settings_gap_pct == pytest.approx(0.0, abs=0.1)
    assert assessment.power_w == pytest.approx(6.06, abs=0.05)


def test_analyze_battery_settings_gap_boost_and_minor() -> None:
    degraded = _make_battery(
        design_capacity_mah=3582,
        nominal_charge_capacity_mah=2790,
        apple_raw_max_capacity_mah=2810,
        cycle_count=320,
    )
    boost_assessment = analyze_battery(degraded, settings_health_pct=99.0)
    assert boost_assessment.overall_severity == Severity.AVOID
    assert any(f.code == "BATTERY_SETTINGS_GAP_BOOST" for f in boost_assessment.findings)

    slightly_off = _make_battery(
        design_capacity_mah=3582,
        nominal_charge_capacity_mah=3152,  # 88.0%
        apple_raw_max_capacity_mah=3160,
        cycle_count=260,
    )
    minor_assessment = analyze_battery(slightly_off, settings_health_pct=95.0)
    assert minor_assessment.overall_severity == Severity.CAUTION
    assert any(f.code == "BATTERY_SETTINGS_GAP_MINOR" for f in minor_assessment.findings)


def test_analyze_battery_plausibility_rules() -> None:
    # Rule A: >=98% health with >400 cycles -> AVOID
    high_cycle_high_health = _make_battery(
        design_capacity_mah=3582,
        nominal_charge_capacity_mah=3546,
        apple_raw_max_capacity_mah=3560,
        cycle_count=435,
    )
    res_a = analyze_battery(high_cycle_high_health, settings_health_pct=99.0)
    assert res_a.overall_severity == Severity.AVOID
    assert any(
        f.code == "BATTERY_IMPLAUSIBLE_HIGH_HEALTH_CYCLES" for f in res_a.findings
    )

    # Rule B: >=99% health and <20 cycles on >=540-day-old device -> CAUTION unless documented
    old_low_cycles = _make_battery(
        design_capacity_mah=3582,
        nominal_charge_capacity_mah=3565,
        apple_raw_max_capacity_mah=3570,
        cycle_count=8,
        manufacture_date=date(2023, 1, 10),
    )
    res_b_flag = analyze_battery(
        old_low_cycles,
        settings_health_pct=100.0,
        first_use_date=date(2023, 2, 1),
        documented_replacement=False,
        reference_date=date(2025, 2, 1),
    )
    assert res_b_flag.overall_severity == Severity.CAUTION
    assert any(
        f.code == "BATTERY_SUSPICIOUS_LOW_CYCLES_OLD_DEVICE" for f in res_b_flag.findings
    )

    res_b_doc = analyze_battery(
        old_low_cycles,
        settings_health_pct=100.0,
        first_use_date=date(2023, 2, 1),
        documented_replacement=True,
        reference_date=date(2025, 2, 1),
    )
    assert not any(
        f.code == "BATTERY_SUSPICIOUS_LOW_CYCLES_OLD_DEVICE" for f in res_b_doc.findings
    )

    # Rule C: manufacture_date > first_use_date -> AVOID
    mfg_after_use = _make_battery(
        manufacture_date=date(2025, 2, 20),
        cycle_count=150,
    )
    res_c = analyze_battery(
        mfg_after_use,
        first_use_date=date(2024, 10, 5),
        reference_date=date(2025, 6, 1),
    )
    assert res_c.overall_severity == Severity.AVOID
    assert any(f.code == "BATTERY_MFG_AFTER_FIRST_USE" for f in res_c.findings)

    # Rule D: abs(nominal_ratio_pct - raw_ratio_pct) >= 12.0 -> CAUTION
    divergent = _make_battery(
        design_capacity_mah=3582,
        nominal_charge_capacity_mah=3367,  # 94.0%
        apple_raw_max_capacity_mah=2865,  # 80.0%
        cycle_count=200,
    )
    res_d = analyze_battery(divergent)
    assert any(f.code == "BATTERY_NOMINAL_RAW_DIVERGENCE" for f in res_d.findings)

    # Rule E: Thermal anomaly
    hot = _make_battery(temperature_c=44.5)
    res_e = analyze_battery(hot)
    assert any(f.code == "BATTERY_TEMPERATURE_ANOMALY" for f in res_e.findings)


def test_detect_frozen_telemetry() -> None:
    base_time = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    frozen_samples = [
        _make_battery(
            voltage_mv=4050,
            instant_amperage_ma=1200,
            temperature_c=30.0,
            is_charging=True,
            captured_at=base_time + timedelta(seconds=idx),
        )
        for idx in range(5)
    ]
    finding = detect_frozen_telemetry(frozen_samples)
    assert finding is not None
    assert finding.severity == Severity.CAUTION
    assert finding.code == "BATTERY_TELEMETRY_FROZEN"

    live_samples = list(frozen_samples)
    live_samples[-1] = _make_battery(
        voltage_mv=4065,
        instant_amperage_ma=1280,
        temperature_c=30.1,
        is_charging=True,
        captured_at=base_time + timedelta(seconds=4),
    )
    assert detect_frozen_telemetry(live_samples) is None


@pytest.mark.parametrize(
    ("claimed_health_pct", "expected_min", "expected_max"),
    [
        (100.0, 9.1, 9.9),
        (80.0, 7.3, 7.9),
        (70.0, 6.4, 7.0),
    ],
)
def test_wh_check_iphone_16_pro_reference_table(
    claimed_health_pct: float,
    expected_min: float,
    expected_max: float,
) -> None:
    result = evaluate_wh_check(
        claimed_health_pct=claimed_health_pct,
        product_type="iPhone17,1",
        start_soc_pct=20.0,
        end_soc_pct=80.0,
    )
    assert result.expected_min_wh == pytest.approx(expected_min, abs=0.2)
    assert result.expected_max_wh == pytest.approx(expected_max, abs=0.2)


def test_wh_check_iphone_15_pro_and_measured_verdicts() -> None:
    res_15 = evaluate_wh_check(
        claimed_health_pct=100.0,
        product_type="iPhone16,1",
        start_soc_pct=20.0,
        end_soc_pct=80.0,
    )
    assert res_15.expected_min_wh == pytest.approx(8.34, abs=0.1)
    assert res_15.expected_max_wh == pytest.approx(9.10, abs=0.1)

    consistent = evaluate_wh_check(
        claimed_health_pct=98.0,
        measured_wh=9.4,
        product_type="iPhone17,1",
    )
    assert consistent.finding is not None
    assert consistent.finding.severity == Severity.PASS
    assert consistent.finding.code == "WH_CONSISTENT"

    boosted = evaluate_wh_check(
        claimed_health_pct=100.0,
        measured_wh=6.8,
        product_type="iPhone17,1",
    )
    assert boosted.finding is not None
    assert boosted.finding.severity == Severity.AVOID
    assert boosted.finding.code == "WH_BOOST_SUSPECTED"
    assert boosted.estimated_health_mid_pct == pytest.approx(71.2, abs=1.5)

    with pytest.raises(ValueError):
        evaluate_wh_check(
            claimed_health_pct=100.0,
            product_type="iPhone17,1",
            start_soc_pct=80.0,
            end_soc_pct=20.0,
        )

    with pytest.raises(ValueError):
        evaluate_wh_check(
            claimed_health_pct=100.0,
            design_capacity_mah=0,
        )


async def test_mock_provider_battery_integration() -> None:
    provider = MockDeviceProvider()

    clean = await provider.collect_snapshot("clean_au_a3293")
    assert clean.battery is not None
    clean_res = analyze_battery(
        clean.battery,
        settings_health_pct=94.0,
        first_use_date=clean.identity.first_use_date,
    )
    assert clean_res.overall_severity == Severity.PASS

    boosted = await provider.collect_snapshot("boosted_battery_panic")
    assert boosted.battery is not None
    boosted_res = analyze_battery(
        boosted.battery,
        settings_health_pct=99.0,
        first_use_date=boosted.identity.first_use_date,
    )
    assert boosted_res.overall_severity == Severity.AVOID
    boosted_codes = {f.code for f in boosted_res.findings}
    assert "BATTERY_SETTINGS_GAP_BOOST" in boosted_codes
    assert "BATTERY_MFG_AFTER_FIRST_USE" in boosted_codes

    scam = await provider.collect_snapshot("cut_sim_us_a3083_scam")
    assert scam.battery is not None
    scam_res = analyze_battery(
        scam.battery,
        settings_health_pct=99.0,
        first_use_date=scam.identity.first_use_date,
    )
    assert scam_res.overall_severity == Severity.AVOID
    assert any(
        f.code == "BATTERY_IMPLAUSIBLE_HIGH_HEALTH_CYCLES" for f in scam_res.findings
    )


def test_iphone_12_13_14_presets_and_centikelvin_bytes_mfg() -> None:
    wh_13 = evaluate_wh_check(
        claimed_health_pct=100.0,
        product_type="iPhone14,5",
        start_soc_pct=20.0,
        end_soc_pct=80.0,
    )
    assert wh_13.design_capacity_mah == 3227
    assert wh_13.expected_min_wh == pytest.approx(8.22, abs=0.1)

    wh_12 = evaluate_wh_check(
        claimed_health_pct=100.0,
        product_type="iPhone13,2",
    )
    assert wh_12.design_capacity_mah == 2815

    raw = {
        "DesignCapacity": 3227,
        "NominalChargeCapacity": 2743,
        "Temperature": 29815,  # centi-Kelvin -> 25.0 C
        "ManufactureDate": b"20230514",
    }
    telemetry = normalize_battery_payload(raw)
    assert telemetry.temperature_c == pytest.approx(25.0, abs=0.1)
    assert telemetry.manufacture_date == date(2023, 5, 14)


def test_normalize_battery_sanitizes_binary_bytes_and_modern_mfg_date() -> None:
    from iphone_inspector.analyzers.battery import _decode_manufacture_date

    raw = {
        "DesignCapacity": 3208,
        "NominalChargeCapacity": 3134,
        "ManufacturerData": b"\xff\xfe\x80\x00\xab\xcd",
        "BatteryData": {
            "ManufactureDate": 61784013680697,
            "MfgData": b"GWL321435F9\xff\x00\x00",
            "RaTableRaw": [b"\x81\x82\xff\xfe"],
        },
        "ChargerData": {"ChargerStatus": b"\x00\xff\xfe"},
    }
    telemetry = normalize_battery_payload(raw)
    # Must serialize cleanly to JSON without PydanticSerializationError on binary bytes.
    dumped = telemetry.model_dump_json()
    assert "<bytes:" in dumped
    assert telemetry.manufacture_date is None
    assert _decode_manufacture_date(54083103764787) == date(2023, 4, 1)
    assert _decode_manufacture_date(61784013680697) is None


def test_lifetime_data_disconnect_operating_hours_and_analytics_fallback() -> None:
    raw = {
        "DesignCapacity": 3582,
        "NominalChargeCapacity": 2865,
        "AppleRawMaxCapacity": 2865,
        "CycleCount": 4,
        "BatteryCellDisconnectCount": 2,
        "AdapterDetails": {"Watts": 20},
        "BatteryData": {
            "GasGaugeFirmwareVersion": "GGv3.1",
            "LifetimeData": {
                "TotalOperatingTime": 5200,  # 5200 hours
                "MaximumTemperature": 41,
                "MinimumTemperature": 18,
                "MaximumPackVoltage": 4450,
                "MinimumPackVoltage": 3100,
            },
        },
    }
    telemetry = normalize_battery_payload(raw)
    assert telemetry.cell_disconnect_count == 2
    assert telemetry.total_operating_hours == pytest.approx(5200.0, abs=0.5)
    assert telemetry.adapter_watts == 20.0
    assert telemetry.gas_gauge_firmware == "GGv3.1"

    assessment = analyze_battery(
        telemetry,
        settings_health_pct=None,
        analytics_max_capacity_pct=96.0,
    )
    assert assessment.settings_health_source == "analytics"
    assert assessment.settings_health_pct == 96.0
    codes = {f.code for f in assessment.findings}
    assert "BATTERY_CELL_DISCONNECT_DETECTED" in codes
    assert "BATTERY_OPERATING_HOURS_CYCLE_MISMATCH" in codes
    assert "BATTERY_SETTINGS_GAP_BOOST" in codes

    wrong_design = RawBatteryTelemetry(
        design_capacity_mah=4685,  # Pro Max pack reported on iPhone17,1
        nominal_charge_capacity_mah=4450,
        apple_raw_max_capacity_mah=4450,
        captured_at=datetime.now(UTC),
    )
    mismatch_res = analyze_battery(wrong_design, product_type="iPhone17,1")
    assert any(
        f.code == "BATTERY_DESIGN_CAPACITY_MISMATCH" and f.severity == Severity.CAUTION
        for f in mismatch_res.findings
    )


def test_real_iphone13_lifetime_temp_glitch_and_rich_registers() -> None:
    raw = {
        "DesignCapacity": 3208,
        "NominalChargeCapacity": 3133,
        "AppleRawMaxCapacity": 3136,
        "AppleRawCurrentCapacity": 2602,
        "CurrentCapacity": 83,
        "CycleCount": 302,
        "Temperature": 3600,
        "Voltage": 4360,
        "InstantAmperage": 1233,
        "AdapterDetails": {"Watts": 15, "Description": "pd charger", "IsWireless": False},
        "ChargerData": {"ChargingCurrent": 1258, "ChargingVoltage": 4396, "SlowChargingReason": 0},
        "BatteryData": {
            "WeightedRa": [166],
            "BatteryHealthMetric": 184,
            "DailyMaxSoc": 77,
            "DailyMinSoc": 69,
            "GaugeResetCounter": 0,
            "LifetimeData": {
                "AverageTemperature": 28,
                "MinimumTemperature": 28,
                "MaximumTemperature": 930,  # uncalibrated register spike (93.0 C) -> discarded
                "TotalOperatingTime": 30463,
                "MaximumFCC": 3417,
                "MinimumFCC": 2262,
                "MaximumChargeCurrent": 4141,
                "MaximumDischargeCurrent": -5337,
            },
        },
    }
    telemetry = normalize_battery_payload(raw)
    assert telemetry.lifetime_min_temp_c == pytest.approx(28.0)
    assert telemetry.lifetime_max_temp_c is None
    assert telemetry.lifetime_avg_temp_c == pytest.approx(28.0)
    assert telemetry.total_operating_hours == pytest.approx(30463.0)
    assert telemetry.weighted_ra == 166
    assert telemetry.charger_description == "pd charger"
    assert telemetry.is_wireless_charging is False
    assert telemetry.lifetime_max_fcc_mah == 3417

    assessment = analyze_battery(telemetry, product_type="iPhone14,5")
    assert assessment.effective_real_health_pct == pytest.approx(97.7, abs=0.1)
    assert assessment.weighted_ra == 166
    assert assessment.charger_description == "pd charger"
