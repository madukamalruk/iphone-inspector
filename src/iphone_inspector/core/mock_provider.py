"""Offline read-only mock device provider with realistic inspection scenarios."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Literal

from iphone_inspector.core.models import (
    ConfigurationProfile,
    DeviceIdentity,
    DeviceSnapshot,
    MockScenarioInfo,
    RawBatteryTelemetry,
    RawCrashLog,
)


@dataclass(frozen=True, slots=True)
class _MockScenario:
    info: MockScenarioInfo
    identity: DeviceIdentity
    battery: RawBatteryTelemetry
    crash_logs: tuple[RawCrashLog, ...]
    analytics_logs: tuple[RawCrashLog, ...]
    profiles: tuple[ConfigurationProfile, ...]


def _build_analytics_ips_content(
    *,
    log_date_str: str,
    max_cap_pct: int,
    nominal_mah: int,
    max_fcc_mah: int,
    raw_max_mah: int,
    design_mah: int,
    cycle_count: int,
    avg_temp_c: float = 28.5,
    max_temp_c: float = 36.2,
    min_temp_c: float = 21.0,
) -> str:
    header = {"timestamp": f"{log_date_str} 00:10:00 +0000", "bug_type": "298"}
    entry = {
        "message": {
            "last_value_MaximumCapacityPercent": max_cap_pct,
            "last_value_NominalChargeCapacity": nominal_mah,
            "last_value_MaximumFCC": max_fcc_mah,
            "last_value_AppleRawMaxCapacity": raw_max_mah,
            "last_value_DesignCapacity": design_mah,
            "last_value_CycleCount": cycle_count,
            "last_value_AverageTemperature": avg_temp_c,
            "last_value_MaximumTemperature": max_temp_c,
            "last_value_MinimumTemperature": min_temp_c,
            "last_value_DailyMaxSoc": 92,
            "last_value_DailyMinSoc": 24,
        },
        "name": "com.apple.power.battery",
    }
    return f"{json.dumps(header)}\n{json.dumps(entry)}\n"


def _build_ips_content(
    *,
    incident_id: str,
    timestamp_iso: str,
    product: str,
    os_version: str,
    panic_string: str,
) -> str:
    header = {
        "bug_type": "210",
        "timestamp": timestamp_iso,
        "incident_id": incident_id,
        "os_version": f"iPhone OS {os_version}",
        "name": "panic-full",
    }
    body = {
        "product": product,
        "build": os_version,
        "panicString": panic_string,
    }
    return f"{json.dumps(header)}\n{json.dumps(body, indent=2)}\n"


def _build_scenarios() -> dict[str, _MockScenario]:
    now = datetime.now(UTC).replace(microsecond=0)
    recent_1 = (now - timedelta(days=3)).isoformat()
    recent_2 = (now - timedelta(days=11)).isoformat()
    older_1 = (now - timedelta(days=6)).isoformat()
    day_1 = (now - timedelta(days=2)).strftime("%Y-%m-%d")
    day_2 = (now - timedelta(days=1)).strftime("%Y-%m-%d")

    clean_au = _MockScenario(
        info=MockScenarioInfo(
            id="clean_au_a3293",
            label="Clean AU A3293 (iPhone 16 Pro)",
            summary=(
                "Australian X/A A3293 unit with nano-SIM + eSIM, consistent 94% battery "
                "health at 118 cycles, zero panic logs, and zero management profiles."
            ),
            expected_verdict="BUY",
        ),
        identity=DeviceIdentity(
            udid="00008140-001A111100000001",
            device_name="Mock Clean AU 16 Pro",
            product_type="iPhone17,1",
            marketing_name="iPhone 16 Pro",
            model_number="MYNL3X/A",
            regulatory_model_number="A3293",
            region_info="X/A",
            serial_number="MOCKAU16PRO01",
            imei="350000000000019",
            imei2="350000000000027",
            total_disk_capacity_bytes=256 * 1024**3,
            device_color="Desert Titanium",
            product_version="18.3.1",
            build_version="22D72",
            activation_state="Activated",
            is_supervised=False,
            wifi_address="02:00:00:00:01:01",
            bluetooth_address="02:00:00:00:01:02",
            sim_status="kCTSIMSupportSIMStatusReady",
            carrier_lock_hint="Unlocked / No Carrier Restriction Flag",
            first_use_date=date(2024, 11, 15),
        ),
        battery=RawBatteryTelemetry(
            design_capacity_mah=3582,
            nominal_charge_capacity_mah=3367,
            apple_raw_max_capacity_mah=3380,
            apple_raw_current_capacity_mah=2163,
            cycle_count=118,
            voltage_mv=4180,
            instant_amperage_ma=1450,
            temperature_c=29.4,
            state_of_charge_pct=64,
            is_charging=True,
            external_connected=True,
            serial="F8Y44120001MOCKAU",
            manufacture_date=date(2024, 10, 12),
            cell_disconnect_count=0,
            total_operating_hours=1420.0,
            lifetime_max_temp_c=39.4,
            lifetime_min_temp_c=16.2,
            lifetime_max_voltage_mv=4495,
            lifetime_min_voltage_mv=3180,
            adapter_watts=20.0,
            gas_gauge_firmware="0x0b10",
            raw_source={
                "DesignCapacity": 3582,
                "NominalChargeCapacity": 3367,
                "AppleRawMaxCapacity": 3380,
                "AppleRawCurrentCapacity": 2163,
                "CycleCount": 118,
                "Voltage": 4180,
                "InstantAmperage": 1450,
                "Temperature": 2940,
                "BatteryCellDisconnectCount": 0,
            },
            captured_at=now,
        ),
        crash_logs=(),
        analytics_logs=(
            RawCrashLog(
                filename=f"Analytics-{day_1}-000501.ips.ca.synced",
                timestamp=now - timedelta(days=2),
                source="mock",
                content=_build_analytics_ips_content(
                    log_date_str=day_1,
                    max_cap_pct=94,
                    nominal_mah=3372,
                    max_fcc_mah=3385,
                    raw_max_mah=3382,
                    design_mah=3582,
                    cycle_count=117,
                ),
            ),
            RawCrashLog(
                filename=f"Analytics-{day_2}-000501.ips.ca.synced",
                timestamp=now - timedelta(days=1),
                source="mock",
                content=_build_analytics_ips_content(
                    log_date_str=day_2,
                    max_cap_pct=94,
                    nominal_mah=3367,
                    max_fcc_mah=3380,
                    raw_max_mah=3380,
                    design_mah=3582,
                    cycle_count=118,
                ),
            ),
        ),
        profiles=(),
    )

    boosted_panic = _MockScenario(
        info=MockScenarioInfo(
            id="boosted_battery_panic",
            label="Boosted Battery + Panic (iPhone 16 Pro)",
            summary=(
                "SG ZA/A A3293 unit with heavily degraded raw battery (~78% real vs 99% "
                "Settings claim), BMS manufacture date anomaly, and 2 recent kernel panics."
            ),
            expected_verdict="WALK_AWAY",
        ),
        identity=DeviceIdentity(
            udid="00008140-001B222200000002",
            device_name="Mock Boosted 16 Pro",
            product_type="iPhone17,1",
            marketing_name="iPhone 16 Pro",
            model_number="MYNL3ZA/A",
            regulatory_model_number="A3293",
            region_info="ZA/A",
            serial_number="MOCKSG16PRO02",
            imei="350000000000035",
            imei2="350000000000043",
            total_disk_capacity_bytes=256 * 1024**3,
            device_color="Black Titanium",
            product_version="18.2.1",
            build_version="22C161",
            activation_state="Activated",
            is_supervised=False,
            wifi_address="02:00:00:00:02:01",
            bluetooth_address="02:00:00:00:02:02",
            sim_status="kCTSIMSupportSIMStatusReady",
            carrier_lock_hint="Unlocked / No Carrier Restriction Flag",
            first_use_date=date(2024, 10, 5),
        ),
        battery=RawBatteryTelemetry(
            design_capacity_mah=3582,
            nominal_charge_capacity_mah=2790,
            apple_raw_max_capacity_mah=2810,
            apple_raw_current_capacity_mah=1264,
            cycle_count=540,
            voltage_mv=3890,
            instant_amperage_ma=620,
            temperature_c=33.8,
            state_of_charge_pct=45,
            is_charging=True,
            external_connected=True,
            serial="F8Y45080002MOCKSG",
            manufacture_date=date(2025, 2, 20),
            cell_disconnect_count=3,
            total_operating_hours=4180.0,
            lifetime_max_temp_c=45.8,
            lifetime_min_temp_c=14.1,
            lifetime_max_voltage_mv=4512,
            lifetime_min_voltage_mv=2990,
            adapter_watts=18.0,
            gas_gauge_firmware="0x0b04",
            raw_source={
                "DesignCapacity": 3582,
                "NominalChargeCapacity": 2790,
                "AppleRawMaxCapacity": 2810,
                "AppleRawCurrentCapacity": 1264,
                "CycleCount": 540,
                "Voltage": 3890,
                "InstantAmperage": 620,
                "Temperature": 3380,
                "BatteryCellDisconnectCount": 3,
            },
            captured_at=now,
        ),
        crash_logs=(
            RawCrashLog(
                filename="panic-full-mock-thermal-01.ips",
                timestamp=now - timedelta(days=3),
                source="mock",
                content=_build_ips_content(
                    incident_id="MOCK-INCIDENT-THERMAL-01",
                    timestamp_iso=recent_1,
                    product="iPhone17,1",
                    os_version="18.2.1 (22C161)",
                    panic_string=(
                        "panic(cpu 0 caller 0xfffffff01a2b3c4d): userspace watchdog timeout: "
                        "no successful checkins from thermalmonitord; Missing sensor(s): "
                        "Prs0 mic1"
                    ),
                ),
            ),
            RawCrashLog(
                filename="panic-full-mock-smc-02.ips",
                timestamp=now - timedelta(days=11),
                source="mock",
                content=_build_ips_content(
                    incident_id="MOCK-INCIDENT-SMC-02",
                    timestamp_iso=recent_2,
                    product="iPhone17,1",
                    os_version="18.2.1 (22C161)",
                    panic_string=(
                        "panic(cpu 2 caller 0xfffffff01e5f6a7b): SMC PANIC - ASSERT: "
                        "i2c0 power rail timeout during charging telemetry poll"
                    ),
                ),
            ),
        ),
        analytics_logs=(
            RawCrashLog(
                filename=f"Analytics-{day_1}-000501.ips.ca.synced",
                timestamp=now - timedelta(days=2),
                source="mock",
                content=_build_analytics_ips_content(
                    log_date_str=day_1,
                    max_cap_pct=79,
                    nominal_mah=2815,
                    max_fcc_mah=2820,
                    raw_max_mah=2822,
                    design_mah=3582,
                    cycle_count=580,
                    avg_temp_c=32.4,
                    max_temp_c=44.0,
                ),
            ),
            RawCrashLog(
                filename=f"Analytics-{day_2}-000501.ips.ca.synced",
                timestamp=now - timedelta(days=1),
                source="mock",
                content=_build_analytics_ips_content(
                    log_date_str=day_2,
                    max_cap_pct=99,
                    nominal_mah=2790,
                    max_fcc_mah=2800,
                    raw_max_mah=2810,
                    design_mah=3582,
                    cycle_count=540,
                    avg_temp_c=33.1,
                    max_temp_c=45.2,
                ),
            ),
        ),
        profiles=(),
    )

    cut_sim_scam = _MockScenario(
        info=MockScenarioInfo(
            id="cut_sim_us_a3083_scam",
            label="Cut-SIM US A3083 Scam + MDM",
            summary=(
                "US LL/A A3083 unit (eSIM-only model at risk of CNC SIM-cut frame mod), "
                "active MDM supervision, carrier lock flag, untrusted root CA, and panic."
            ),
            expected_verdict="WALK_AWAY",
        ),
        identity=DeviceIdentity(
            udid="00008140-001C333300000003",
            device_name="Mock US A3083 Scam",
            product_type="iPhone17,1",
            marketing_name="iPhone 16 Pro",
            model_number="MYN83LL/A",
            regulatory_model_number="A3083",
            region_info="LL/A",
            serial_number="MOCKUS16PRO03",
            imei="350000000000050",
            imei2="350000000000068",
            total_disk_capacity_bytes=128 * 1024**3,
            device_color="Natural Titanium",
            product_version="18.1.1",
            build_version="22B91",
            activation_state="Activated",
            is_supervised=True,
            wifi_address="02:00:00:00:03:01",
            bluetooth_address="02:00:00:00:03:02",
            sim_status="kCTSIMSupportSIMStatusNotInserted",
            carrier_lock_hint="US Carrier Lock Indicator Present",
            first_use_date=date(2024, 9, 25),
        ),
        battery=RawBatteryTelemetry(
            design_capacity_mah=3582,
            nominal_charge_capacity_mah=3546,
            apple_raw_max_capacity_mah=3560,
            apple_raw_current_capacity_mah=2492,
            cycle_count=435,
            voltage_mv=4020,
            instant_amperage_ma=980,
            temperature_c=31.1,
            state_of_charge_pct=70,
            is_charging=True,
            external_connected=True,
            serial="F8Y44390003MOCKUS",
            manufacture_date=date(2024, 9, 1),
            cell_disconnect_count=2,
            total_operating_hours=3150.0,
            lifetime_max_temp_c=42.1,
            lifetime_min_temp_c=15.0,
            lifetime_max_voltage_mv=4498,
            lifetime_min_voltage_mv=3110,
            adapter_watts=20.0,
            gas_gauge_firmware="0x0b08",
            raw_source={
                "DesignCapacity": 3582,
                "NominalChargeCapacity": 3546,
                "AppleRawMaxCapacity": 3560,
                "AppleRawCurrentCapacity": 2492,
                "CycleCount": 435,
                "Voltage": 4020,
                "InstantAmperage": 980,
                "Temperature": 3110,
                "BatteryCellDisconnectCount": 2,
            },
            captured_at=now,
        ),
        crash_logs=(
            RawCrashLog(
                filename="panic-full-mock-aop-03.ips",
                timestamp=now - timedelta(days=6),
                source="mock",
                content=_build_ips_content(
                    incident_id="MOCK-INCIDENT-AOP-03",
                    timestamp_iso=older_1,
                    product="iPhone17,1",
                    os_version="18.1.1 (22B91)",
                    panic_string=(
                        "panic(cpu 1 caller 0xfffffff011223344): AOP PANIC - "
                        "sensor hub communication timeout on SPI bus"
                    ),
                ),
            ),
        ),
        analytics_logs=(
            RawCrashLog(
                filename=f"Analytics-{day_2}-000501.ips.ca.synced",
                timestamp=now - timedelta(days=1),
                source="mock",
                content=_build_analytics_ips_content(
                    log_date_str=day_2,
                    max_cap_pct=99,
                    nominal_mah=3546,
                    max_fcc_mah=3560,
                    raw_max_mah=3560,
                    design_mah=3582,
                    cycle_count=435,
                ),
            ),
        ),
        profiles=(
            ConfigurationProfile(
                identifier="com.mock.corp.mdm.enrollment",
                display_name="Enterprise Device Management",
                organization="Mock Fleet Corp",
                description="Enforces remote device management and custom root trust.",
                payload_types=[
                    "com.apple.mdm",
                    "com.apple.security.root",
                ],
                is_mdm=True,
                is_managed=True,
                has_root_ca=True,
                has_vpn_or_dns=False,
                raw_payload={"PayloadIdentifier": "com.mock.corp.mdm.enrollment"},
            ),
        ),
    )

    ideal_sg_256 = _MockScenario(
        info=MockScenarioInfo(
            id="ideal_sg_a3293_256",
            label="Mint Ideal: iPhone 16 Pro 256GB · A3293 (ZA/A SG)",
            summary=(
                "Mint Singapore ZA/A A3293 256GB unit (Tier 1 Best): 97% real battery at "
                "62 cycles, 0 disconnects, 0 panics, and clean daily Analytics logs."
            ),
            expected_verdict="BUY",
        ),
        identity=DeviceIdentity(
            udid="00008140-001D444400000004",
            device_name="Mock Mint SG 16 Pro",
            product_type="iPhone17,1",
            marketing_name="iPhone 16 Pro",
            model_number="MYNM3ZA/A",
            regulatory_model_number="A3293",
            region_info="ZA/A",
            serial_number="MOCKSG16MINT4",
            imei="350000000000076",
            imei2="350000000000084",
            total_disk_capacity_bytes=256 * 1024**3,
            device_color="Natural Titanium",
            product_version="18.3.1",
            build_version="22D72",
            activation_state="Activated",
            is_supervised=False,
            wifi_address="02:00:00:00:04:01",
            bluetooth_address="02:00:00:00:04:02",
            sim_status="kCTSIMSupportSIMStatusReady",
            carrier_lock_hint="Unlocked / No Carrier Restriction Flag",
            first_use_date=date(2025, 1, 10),
        ),
        battery=RawBatteryTelemetry(
            design_capacity_mah=3582,
            nominal_charge_capacity_mah=3475,
            apple_raw_max_capacity_mah=3482,
            apple_raw_current_capacity_mah=2507,
            cycle_count=62,
            voltage_mv=4210,
            instant_amperage_ma=1520,
            temperature_c=28.2,
            state_of_charge_pct=72,
            is_charging=True,
            external_connected=True,
            serial="F8Y50210004MOCKSG",
            manufacture_date=date(2024, 12, 18),
            cell_disconnect_count=0,
            total_operating_hours=780.0,
            lifetime_max_temp_c=37.6,
            lifetime_min_temp_c=18.5,
            lifetime_max_voltage_mv=4492,
            lifetime_min_voltage_mv=3240,
            adapter_watts=27.0,
            gas_gauge_firmware="0x0b10",
            raw_source={
                "DesignCapacity": 3582,
                "NominalChargeCapacity": 3475,
                "AppleRawMaxCapacity": 3482,
                "CycleCount": 62,
                "BatteryCellDisconnectCount": 0,
            },
            captured_at=now,
        ),
        crash_logs=(),
        analytics_logs=(
            RawCrashLog(
                filename=f"Analytics-{day_1}-000501.ips.ca.synced",
                timestamp=now - timedelta(days=2),
                source="mock",
                content=_build_analytics_ips_content(
                    log_date_str=day_1,
                    max_cap_pct=97,
                    nominal_mah=3478,
                    max_fcc_mah=3486,
                    raw_max_mah=3484,
                    design_mah=3582,
                    cycle_count=61,
                ),
            ),
            RawCrashLog(
                filename=f"Analytics-{day_2}-000501.ips.ca.synced",
                timestamp=now - timedelta(days=1),
                source="mock",
                content=_build_analytics_ips_content(
                    log_date_str=day_2,
                    max_cap_pct=97,
                    nominal_mah=3475,
                    max_fcc_mah=3482,
                    raw_max_mah=3482,
                    design_mah=3582,
                    cycle_count=62,
                ),
            ),
        ),
        profiles=(),
    )

    acceptable_kr_256 = _MockScenario(
        info=MockScenarioInfo(
            id="acceptable_kr_a3293_256",
            label="Tier 2 Acceptable: iPhone 16 Pro 256GB · A3293 (KH/A Korea)",
            summary=(
                "South Korea KH/A A3293 256GB unit (Tier 2 Acceptable): nano-SIM + eSIM, "
                "shutter mutes in Silent Mode with SL SIM, 91% real battery at 185 cycles."
            ),
            expected_verdict="BUY",
        ),
        identity=DeviceIdentity(
            udid="00008140-001E555500000005",
            device_name="Mock Korea 16 Pro",
            product_type="iPhone17,1",
            marketing_name="iPhone 16 Pro",
            model_number="MYNJ3KH/A",
            regulatory_model_number="A3293",
            region_info="KH/A",
            serial_number="MOCKKR16PRO05",
            imei="350000000000092",
            imei2="350000000000100",
            total_disk_capacity_bytes=256 * 1024**3,
            device_color="Black Titanium",
            product_version="18.3.1",
            build_version="22D72",
            activation_state="Activated",
            is_supervised=False,
            wifi_address="02:00:00:00:05:01",
            bluetooth_address="02:00:00:00:05:02",
            sim_status="kCTSIMSupportSIMStatusReady",
            carrier_lock_hint="Unlocked / No Carrier Restriction Flag",
            first_use_date=date(2024, 11, 2),
        ),
        battery=RawBatteryTelemetry(
            design_capacity_mah=3582,
            nominal_charge_capacity_mah=3260,
            apple_raw_max_capacity_mah=3270,
            apple_raw_current_capacity_mah=1896,
            cycle_count=185,
            voltage_mv=4110,
            instant_amperage_ma=1380,
            temperature_c=29.8,
            state_of_charge_pct=58,
            is_charging=True,
            external_connected=True,
            serial="F8Y44200005MOCKKR",
            manufacture_date=date(2024, 10, 5),
            cell_disconnect_count=0,
            total_operating_hours=1890.0,
            lifetime_max_temp_c=40.1,
            lifetime_min_temp_c=15.8,
            lifetime_max_voltage_mv=4495,
            lifetime_min_voltage_mv=3165,
            adapter_watts=20.0,
            gas_gauge_firmware="0x0b10",
            raw_source={
                "DesignCapacity": 3582,
                "NominalChargeCapacity": 3260,
                "AppleRawMaxCapacity": 3270,
                "CycleCount": 185,
                "BatteryCellDisconnectCount": 0,
            },
            captured_at=now,
        ),
        crash_logs=(),
        analytics_logs=(
            RawCrashLog(
                filename=f"Analytics-{day_2}-000501.ips.ca.synced",
                timestamp=now - timedelta(days=1),
                source="mock",
                content=_build_analytics_ips_content(
                    log_date_str=day_2,
                    max_cap_pct=91,
                    nominal_mah=3260,
                    max_fcc_mah=3272,
                    raw_max_mah=3270,
                    design_mah=3582,
                    cycle_count=185,
                ),
            ),
        ),
        profiles=(),
    )

    avoid_uae_256 = _MockScenario(
        info=MockScenarioInfo(
            id="avoid_uae_ae_a3292_256",
            label="Avoid Region: UAE AE/A A3292 (iPhone 16 Pro 256GB)",
            summary=(
                "Healthy battery (93%, 140 cycles) and zero panics, but AE/A UAE unit carries "
                "Middle East FaceTime restriction risk — flagged AVOID automatically."
            ),
            expected_verdict="NEGOTIATE",
        ),
        identity=DeviceIdentity(
            udid="00008140-001F666600000006",
            device_name="Mock UAE AE 16 Pro",
            product_type="iPhone17,1",
            marketing_name="iPhone 16 Pro",
            model_number="MYNF3AE/A",
            regulatory_model_number="A3292",
            region_info="AE/A",
            serial_number="MOCKAE16PRO06",
            imei="350000000000118",
            imei2="350000000000126",
            total_disk_capacity_bytes=256 * 1024**3,
            device_color="Desert Titanium",
            product_version="18.3.1",
            build_version="22D72",
            activation_state="Activated",
            is_supervised=False,
            wifi_address="02:00:00:00:06:01",
            bluetooth_address="02:00:00:00:06:02",
            sim_status="kCTSIMSupportSIMStatusReady",
            carrier_lock_hint="Unlocked / No Carrier Restriction Flag",
            first_use_date=date(2024, 11, 20),
        ),
        battery=RawBatteryTelemetry(
            design_capacity_mah=3582,
            nominal_charge_capacity_mah=3331,
            apple_raw_max_capacity_mah=3340,
            apple_raw_current_capacity_mah=2004,
            cycle_count=140,
            voltage_mv=4140,
            instant_amperage_ma=1400,
            temperature_c=29.0,
            state_of_charge_pct=60,
            is_charging=True,
            external_connected=True,
            serial="F8Y44310006MOCKAE",
            manufacture_date=date(2024, 10, 21),
            cell_disconnect_count=0,
            total_operating_hours=1540.0,
            lifetime_max_temp_c=39.8,
            lifetime_min_temp_c=17.0,
            lifetime_max_voltage_mv=4494,
            lifetime_min_voltage_mv=3190,
            adapter_watts=20.0,
            gas_gauge_firmware="0x0b10",
            raw_source={
                "DesignCapacity": 3582,
                "NominalChargeCapacity": 3331,
                "AppleRawMaxCapacity": 3340,
                "CycleCount": 140,
                "BatteryCellDisconnectCount": 0,
            },
            captured_at=now,
        ),
        crash_logs=(),
        analytics_logs=(
            RawCrashLog(
                filename=f"Analytics-{day_2}-000501.ips.ca.synced",
                timestamp=now - timedelta(days=1),
                source="mock",
                content=_build_analytics_ips_content(
                    log_date_str=day_2,
                    max_cap_pct=93,
                    nominal_mah=3331,
                    max_fcc_mah=3340,
                    raw_max_mah=3340,
                    design_mah=3582,
                    cycle_count=140,
                ),
            ),
        ),
        profiles=(),
    )

    avoid_hk_256 = _MockScenario(
        info=MockScenarioInfo(
            id="avoid_hk_a3294_256",
            label="Avoid No-eSIM: HK ZP/A A3294 (iPhone 16 Pro 256GB)",
            summary=(
                "Hong Kong ZP/A A3294 dual physical SIM unit: clean 92% battery, but lacks eSIM "
                "hardware (missing IMEI2) — flagged WALK_AWAY automatically."
            ),
            expected_verdict="WALK_AWAY",
        ),
        identity=DeviceIdentity(
            udid="00008140-001F777700000007",
            device_name="Mock HK A3294 16 Pro",
            product_type="iPhone17,1",
            marketing_name="iPhone 16 Pro",
            model_number="MYNG3ZP/A",
            regulatory_model_number="A3294",
            region_info="ZP/A",
            serial_number="MOCKHK16PRO07",
            imei="350000000000134",
            imei2="",
            total_disk_capacity_bytes=256 * 1024**3,
            device_color="White Titanium",
            product_version="18.3.1",
            build_version="22D72",
            activation_state="Activated",
            is_supervised=False,
            wifi_address="02:00:00:00:07:01",
            bluetooth_address="02:00:00:00:07:02",
            sim_status="kCTSIMSupportSIMStatusReady",
            carrier_lock_hint="Unlocked / No Carrier Restriction Flag",
            first_use_date=date(2024, 11, 10),
        ),
        battery=RawBatteryTelemetry(
            design_capacity_mah=3582,
            nominal_charge_capacity_mah=3295,
            apple_raw_max_capacity_mah=3305,
            apple_raw_current_capacity_mah=1980,
            cycle_count=160,
            voltage_mv=4120,
            instant_amperage_ma=1300,
            temperature_c=29.2,
            state_of_charge_pct=60,
            is_charging=True,
            external_connected=True,
            serial="F8Y44350007MOCKHK",
            manufacture_date=date(2024, 10, 14),
            cell_disconnect_count=0,
            total_operating_hours=1680.0,
            lifetime_max_temp_c=40.4,
            lifetime_min_temp_c=16.5,
            lifetime_max_voltage_mv=4495,
            lifetime_min_voltage_mv=3180,
            adapter_watts=20.0,
            gas_gauge_firmware="0x0b10",
            raw_source={
                "DesignCapacity": 3582,
                "NominalChargeCapacity": 3295,
                "AppleRawMaxCapacity": 3305,
                "CycleCount": 160,
                "BatteryCellDisconnectCount": 0,
            },
            captured_at=now,
        ),
        crash_logs=(),
        analytics_logs=(
            RawCrashLog(
                filename=f"Analytics-{day_2}-000501.ips.ca.synced",
                timestamp=now - timedelta(days=1),
                source="mock",
                content=_build_analytics_ips_content(
                    log_date_str=day_2,
                    max_cap_pct=92,
                    nominal_mah=3295,
                    max_fcc_mah=3308,
                    raw_max_mah=3305,
                    design_mah=3582,
                    cycle_count=160,
                ),
            ),
        ),
        profiles=(),
    )

    return {
        clean_au.info.id: clean_au,
        ideal_sg_256.info.id: ideal_sg_256,
        acceptable_kr_256.info.id: acceptable_kr_256,
        avoid_uae_256.info.id: avoid_uae_256,
        avoid_hk_256.info.id: avoid_hk_256,
        boosted_panic.info.id: boosted_panic,
        cut_sim_scam.info.id: cut_sim_scam,
    }


class MockDeviceProvider:
    """Offline read-only device provider serving deterministic buyer scenarios."""

    def __init__(self, default_scenario: str = "clean_au_a3293") -> None:
        self._scenarios = _build_scenarios()
        if default_scenario not in self._scenarios:
            raise KeyError(f"Unknown default mock scenario: {default_scenario}")
        self._default_scenario = default_scenario

    @property
    def provider_name(self) -> str:
        return "MockDeviceProvider"

    @property
    def source_mode(self) -> Literal["usb", "demo", "import"]:
        return "demo"

    def list_scenarios(self) -> list[MockScenarioInfo]:
        """Return metadata for all built-in demo scenarios."""
        return [scenario.info for scenario in self._scenarios.values()]

    def _resolve(self, udid: str | None) -> _MockScenario:
        key = udid or self._default_scenario
        if key not in self._scenarios:
            raise KeyError(f"Unknown mock scenario ID: {key}")
        return self._scenarios[key]

    async def list_devices(self) -> list[str]:
        return list(self._scenarios.keys())

    async def get_identity(self, udid: str | None = None) -> DeviceIdentity:
        return self._resolve(udid).identity

    async def get_battery_telemetry(self, udid: str | None = None) -> RawBatteryTelemetry:
        return self._resolve(udid).battery

    async def pull_crash_logs(self, udid: str | None = None) -> list[RawCrashLog]:
        return list(self._resolve(udid).crash_logs)

    async def get_profiles(self, udid: str | None = None) -> list[ConfigurationProfile]:
        return list(self._resolve(udid).profiles)

    async def collect_snapshot(self, udid: str | None = None) -> DeviceSnapshot:
        scenario = self._resolve(udid)
        return DeviceSnapshot(
            source_mode=self.source_mode,
            scenario_id=scenario.info.id,
            captured_at=datetime.now(UTC),
            identity=scenario.identity,
            battery=scenario.battery,
            crash_logs=list(scenario.crash_logs),
            analytics_logs=list(scenario.analytics_logs),
            profiles=list(scenario.profiles),
            warnings=[],
        )
