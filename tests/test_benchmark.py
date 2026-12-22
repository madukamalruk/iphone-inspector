from datetime import UTC, datetime

import pytest

from iphone_inspector.analyzers.battery import analyze_battery
from iphone_inspector.analyzers.benchmark import evaluate_optimum_benchmark
from iphone_inspector.analyzers.panic import analyze_crash_logs
from iphone_inspector.analyzers.region import evaluate_region_and_identity
from iphone_inspector.analyzers.security import analyze_security
from iphone_inspector.core.models import (
    DeviceIdentity,
    DeviceSnapshot,
    RawBatteryTelemetry,
)


def _eval_sample(
    *,
    region_info: str = "X/A",
    a_number: str = "A3293",
    storage_bytes: int = 256_000_000_000,
    design_mah: int = 3582,
    nominal_mah: int = 3190,  # ~89.1% (realistic 2-yr health)
    cycles: int = 340,
    weighted_ra: int | None = 180,
    max_temp_c: float | None = 42.0,
    live_temp_c: float | None = 31.0,
    disconnects: int | None = 0,
    supervised: bool = False,
):
    ident = DeviceIdentity(
        udid="TEST-UDID-BENCH",
        product_type="iPhone17,1",
        marketing_name="iPhone 16 Pro",
        model_number=f"MYNL3{region_info}",
        region_info=region_info,
        regulatory_model_number=a_number,
        serial_number="BENCHSERIAL01",
        imei="350000000000123",
        imei2="350000000000124",
        total_disk_capacity_bytes=storage_bytes,
        wifi_address="aa:bb:cc:dd:ee:01",
        bluetooth_address="aa:bb:cc:dd:ee:02",
        is_supervised=supervised,
    )
    battery_raw = RawBatteryTelemetry(
        design_capacity_mah=design_mah,
        nominal_charge_capacity_mah=nominal_mah,
        apple_raw_max_capacity_mah=nominal_mah,
        cycle_count=cycles,
        voltage_mv=4100,
        instant_amperage_ma=800,
        temperature_c=live_temp_c,
        state_of_charge_pct=65,
        cell_disconnect_count=disconnects,
        lifetime_max_temp_c=max_temp_c,
        weighted_ra=weighted_ra,
        captured_at=datetime.now(UTC),
    )
    snap = DeviceSnapshot(
        source_mode="usb",
        captured_at=datetime.now(UTC),
        identity=ident,
        battery=battery_raw,
    )
    region = evaluate_region_and_identity(ident, target_profile="iphone16pro_256")
    battery = analyze_battery(battery_raw, product_type="iPhone17,1", settings_health_pct=90.0)
    panic = analyze_crash_logs([])
    security = analyze_security([], is_supervised=supervised)
    return evaluate_optimum_benchmark(
        snapshot=snap,
        region=region,
        battery=battery,
        panic=panic,
        security=security,
        target_profile="iphone16pro_256",
    )


@pytest.mark.parametrize(
    ("region_code", "a_num"),
    [
        ("X/A", "A3293"),
        ("J/A", "A3292"),
        ("KH/A", "A3293"),
        ("ZA/A", "A3293"),
        ("B/A", "A3293"),
    ],
)
def test_approved_regions_score_optimum_green(region_code: str, a_num: str) -> None:
    res = _eval_sample(region_info=region_code, a_number=a_num)
    region_metric = next(m for m in res.metrics if m.id == "region")
    assert region_metric.status == "OPTIMUM"
    assert res.relative_verdict in {"MEETS_OPTIMUM", "ABOVE_OPTIMUM"}
    assert res.fit_pct >= 95


def test_realistic_two_year_used_device_meets_optimum() -> None:
    # 89% health, 340 cycles, Ra 180, 42 C max -> should clearly meet optimum (not demand 100%)
    res = _eval_sample(nominal_mah=3188, cycles=340, weighted_ra=180)
    assert res.relative_verdict == "MEETS_OPTIMUM"
    assert res.fit_pct == 100

    # Above optimum when health >= 93% and clean wear
    fresh_res = _eval_sample(nominal_mah=3367, cycles=120, weighted_ra=150)
    assert fresh_res.relative_verdict == "ABOVE_OPTIMUM"


def test_avoid_or_high_wear_and_unknown_register_handling() -> None:
    # Unknown optional WeightedRa & max_temp must not penalize fit_pct
    partial = _eval_sample(weighted_ra=None, max_temp_c=None)
    assert partial.fit_pct == 100
    assert next(m for m in partial.metrics if m.id == "internal_resistance").status == "UNKNOWN"

    # LL/A avoid region + high wear
    bad = _eval_sample(
        region_info="LL/A",
        a_number="A3083",
        nominal_mah=2800,
        cycles=700,
        disconnects=1,
    )
    assert bad.relative_verdict == "AVOID"
    assert bad.fit_pct < 80
