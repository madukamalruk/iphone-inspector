import inspect
from datetime import date

import pytest

from iphone_inspector.analyzers.region import (
    build_trcsl_sms,
    decode_device_color,
    decode_model_prefix,
    evaluate_region_and_identity,
    extract_region_code,
)
from iphone_inspector.core.mock_provider import MockDeviceProvider
from iphone_inspector.core.models import DeviceIdentity, Severity
from iphone_inspector.core.provider import (
    ReadOnlyDeviceProvider,
    assert_read_only_provider,
)


def _make_identity(
    *,
    product_type: str = "iPhone17,1",
    marketing_name: str = "iPhone 16 Pro",
    model_number: str = "MYNL3X/A",
    regulatory_model_number: str = "A3293",
    region_info: str = "X/A",
    imei: str = "350000000000019",
    is_supervised: bool = False,
    carrier_lock_hint: str = "Unlocked / No Carrier Restriction Flag",
    activation_state: str = "Activated",
    total_disk_capacity_bytes: int | None = 256 * 1024**3,
) -> DeviceIdentity:
    return DeviceIdentity(
        udid="00008140-0000000000000001",
        device_name="Test iPhone",
        product_type=product_type,
        marketing_name=marketing_name,
        model_number=model_number,
        regulatory_model_number=regulatory_model_number,
        region_info=region_info,
        serial_number="MOCKAU16PRO01",
        imei=imei,
        imei2="350000000000027",
        total_disk_capacity_bytes=total_disk_capacity_bytes,
        device_color="Desert Titanium",
        product_version="18.3.1",
        build_version="22D72",
        activation_state=activation_state,
        is_supervised=is_supervised,
        wifi_address="02:00:00:00:00:01",
        bluetooth_address="02:00:00:00:00:02",
        sim_status="kCTSIMSupportSIMStatusReady",
        carrier_lock_hint=carrier_lock_hint,
        first_use_date=date(2024, 11, 15),
    )


def test_read_only_provider_invariant() -> None:
    assert_read_only_provider(ReadOnlyDeviceProvider)
    assert_read_only_provider(MockDeviceProvider)
    provider = MockDeviceProvider()
    assert isinstance(provider, ReadOnlyDeviceProvider)
    sig = inspect.signature(provider.pull_crash_logs)
    assert "erase" not in sig.parameters


async def test_mock_provider_scenarios() -> None:
    provider = MockDeviceProvider()
    scenarios = provider.list_scenarios()
    scenario_ids = [item.id for item in scenarios]
    assert scenario_ids == [
        "clean_au_a3293",
        "ideal_sg_a3293_256",
        "acceptable_kr_a3293_256",
        "avoid_uae_ae_a3292_256",
        "avoid_hk_a3294_256",
        "boosted_battery_panic",
        "cut_sim_us_a3083_scam",
    ]

    clean_snapshot = await provider.collect_snapshot("clean_au_a3293")
    clean_region = evaluate_region_and_identity(clean_snapshot.identity)
    assert clean_region.overall_severity == Severity.PASS
    assert clean_snapshot.battery is not None
    assert len(clean_snapshot.crash_logs) == 0
    assert len(clean_snapshot.profiles) == 0

    boosted_snapshot = await provider.collect_snapshot("boosted_battery_panic")
    boosted_region = evaluate_region_and_identity(boosted_snapshot.identity)
    assert boosted_region.overall_severity == Severity.PASS
    assert boosted_snapshot.battery is not None
    assert boosted_snapshot.battery.cycle_count is not None
    assert boosted_snapshot.battery.cycle_count >= 400
    assert len(boosted_snapshot.crash_logs) == 2

    scam_snapshot = await provider.collect_snapshot("cut_sim_us_a3083_scam")
    scam_region = evaluate_region_and_identity(scam_snapshot.identity)
    assert scam_region.overall_severity == Severity.HARD_STOP
    finding_codes = {f.code for f in scam_region.findings}
    assert "MDM_SUPERVISED" in finding_codes
    assert any(f.severity == Severity.AVOID for f in scam_region.findings)
    assert len(scam_snapshot.profiles) >= 1
    assert any(p.is_mdm for p in scam_snapshot.profiles)

    with pytest.raises(KeyError):
        await provider.collect_snapshot("non_existent_scenario")


@pytest.mark.parametrize(
    ("a_number", "region_info", "model_number", "expected_severity"),
    [
        ("A3293", "X/A", "MYNL3X/A", Severity.PASS),
        ("A3292", "C/A", "MYN93C/A", Severity.PASS),
        ("A3294", "ZP/A", "MYNG3ZP/A", Severity.AVOID),
        ("A3083", "LL/A", "MYN83LL/A", Severity.AVOID),
    ],
)
def test_iphone_16_pro_a_numbers(
    a_number: str,
    region_info: str,
    model_number: str,
    expected_severity: Severity,
) -> None:
    identity = _make_identity(
        product_type="iPhone17,1",
        marketing_name="iPhone 16 Pro",
        regulatory_model_number=a_number,
        region_info=region_info,
        model_number=model_number,
    )
    assessment = evaluate_region_and_identity(identity)
    assert assessment.a_number == a_number
    assert assessment.overall_severity == expected_severity


@pytest.mark.parametrize(
    ("a_number", "region_info", "model_number", "expected_severity"),
    [
        ("A3102", "X/A", "MTUV3X/A", Severity.PASS),
        ("A3101", "C/A", "MTUX3C/A", Severity.PASS),
        ("A3104", "CH/A", "MTUZ3CH/A", Severity.AVOID),
        ("A2848", "LL/A", "MTUW3LL/A", Severity.AVOID),
    ],
)
def test_iphone_15_pro_a_numbers(
    a_number: str,
    region_info: str,
    model_number: str,
    expected_severity: Severity,
) -> None:
    identity = _make_identity(
        product_type="iPhone16,1",
        marketing_name="iPhone 15 Pro",
        regulatory_model_number=a_number,
        region_info=region_info,
        model_number=model_number,
    )
    assessment = evaluate_region_and_identity(identity)
    assert assessment.a_number == a_number
    assert assessment.overall_severity == expected_severity


@pytest.mark.parametrize(
    ("region_info", "a_number", "model_number", "expected_severity"),
    [
        ("LL/A", "A3293", "MYN83LL/A", Severity.AVOID),
        ("CH/A", "A3293", "MYNG3CH/A", Severity.AVOID),
        ("ZP/A", "A3294", "MYNG3ZP/A", Severity.AVOID),
        ("ZP/A", "A3293", "MYNL3ZP/A", Severity.INFO),
        ("ZP/A", "", "MYNG3ZP/A", Severity.CAUTION),
        ("X/A", "A3293", "MYNL3X/A", Severity.PASS),
        ("AE/A", "A3292", "MYN93AE/A", Severity.AVOID),
        ("AA/A", "A3292", "MYN93AA/A", Severity.AVOID),
        ("AH/A", "A3292", "MYN93AH/A", Severity.AVOID),
        ("AB/A", "A3292", "MYN93AB/A", Severity.AVOID),
        ("KH/A", "A3293", "MYNL3KH/A", Severity.INFO),
        ("J/A", "A3292", "MYNN3J/A", Severity.INFO),
    ],
)
def test_region_suffix_rules(
    region_info: str,
    a_number: str,
    model_number: str,
    expected_severity: Severity,
) -> None:
    identity = _make_identity(
        regulatory_model_number=a_number,
        region_info=region_info,
        model_number=model_number,
    )
    assessment = evaluate_region_and_identity(identity)
    assert assessment.region_code == region_info
    assert assessment.overall_severity == expected_severity


@pytest.mark.parametrize(
    ("model_number", "expected_suffix"),
    [
        ("MYNL3X/A", "X/A"),
        ("MYN83LL/A", "LL/A"),
        ("MYNN3J/A", "J/A"),
    ],
)
def test_extract_region_code_from_model_number(model_number: str, expected_suffix: str) -> None:
    assert extract_region_code("", model_number) == expected_suffix


def test_supervised_device_triggers_hard_stop() -> None:
    identity = _make_identity(
        regulatory_model_number="A3293",
        region_info="X/A",
        model_number="MYNL3X/A",
        is_supervised=True,
    )
    assessment = evaluate_region_and_identity(identity)
    assert assessment.overall_severity == Severity.HARD_STOP
    assert any(f.code == "MDM_SUPERVISED" for f in assessment.findings)


def test_cross_check_helpers() -> None:
    identity = _make_identity(imei="350000000000019")
    assessment = evaluate_region_and_identity(identity)
    assert assessment.check_coverage_url == "https://checkcoverage.apple.com/"
    assert assessment.trcsl_sms_number == "1909"
    assert assessment.trcsl_sms_text == "IMEI 350000000000019"
    assert build_trcsl_sms("350000000000019") == "IMEI 350000000000019"
    assert build_trcsl_sms("35-000000-000001-9") == "IMEI 350000000000019"
    assert build_trcsl_sms("12345") == ""
    assert len(assessment.cross_check_prompts) >= 1


def test_zaa_and_bare_region_and_prefix_and_color_and_manual_anumber() -> None:
    # Bug #6: ZA/A requires A-number verification just like ZP/A
    za_verified = evaluate_region_and_identity(
        _make_identity(
            regulatory_model_number="A3293",
            region_info="ZA/A",
            model_number="MYNL3ZA/A",
        )
    )
    assert za_verified.overall_severity == Severity.PASS

    za_scam = evaluate_region_and_identity(
        _make_identity(
            regulatory_model_number="A3294",
            region_info="ZA/A",
            model_number="MYNG3ZA/A",
        )
    )
    assert za_scam.overall_severity == Severity.AVOID

    za_unknown = evaluate_region_and_identity(
        _make_identity(regulatory_model_number="", region_info="ZA/A", model_number="MYNL3ZA/A")
    )
    assert za_unknown.overall_severity == Severity.CAUTION

    # Bare RegionInfo normalization
    assert extract_region_code("LL", "MYN83LL/A") == "LL/A"
    assert extract_region_code("ZA", "") == "ZA/A"

    # Manual A-number override clears A_NUMBER_MISSING
    overridden = evaluate_region_and_identity(
        _make_identity(regulatory_model_number="", region_info="ZA/A", model_number="MYNL3ZA/A"),
        manual_a_number="a3293",
    )
    assert overridden.a_number == "A3293"
    assert overridden.overall_severity == Severity.PASS

    # Model prefix decoder (v1.1 #1)
    assert decode_model_prefix("MYNL3X/A")[:2] == ("M", "Brand New Retail Unit")
    f_prefix = evaluate_region_and_identity(_make_identity(model_number="FYNL3X/A"))
    assert f_prefix.model_prefix_code == "F"
    assert any(f.code == "MODEL_PREFIX_REFURBISHED" for f in f_prefix.findings)
    demo_prefix = evaluate_region_and_identity(_make_identity(model_number="3YNL3X/A"))
    assert demo_prefix.overall_severity == Severity.AVOID
    assert any(f.code == "MODEL_PREFIX_DEMO_UNIT" for f in demo_prefix.findings)

    # Device color + iPhone 12/13/14 mapping (v1.1 #3)
    assert decode_device_color("iPhone17,1", "4") == "Desert Titanium"
    assert decode_device_color("iPhone14,5", "#1d1d1f") == "Black / Space Black"
    iphone13 = evaluate_region_and_identity(
        _make_identity(
            product_type="iPhone14,5",
            marketing_name="",
            regulatory_model_number="A2633",
            region_info="X/A",
            model_number="MLPG3X/A",
        )
    )
    assert iphone13.product_family == "iPhone 13"

    iphone13_us = evaluate_region_and_identity(
        _make_identity(
            product_type="iPhone14,5",
            marketing_name="iPhone 13",
            regulatory_model_number="A2482",
            region_info="LL/A",
            model_number="MLA43",
        )
    )
    assert iphone13_us.overall_severity == Severity.INFO
    assert any(f.code == "REGION_US_LLA_LEGACY_SIM" for f in iphone13_us.findings)

    iphone16_us = evaluate_region_and_identity(
        _make_identity(
            product_type="iPhone17,1",
            marketing_name="iPhone 16 Pro",
            regulatory_model_number="A3083",
            region_info="LL/A",
            model_number="MYN83LL/A",
        )
    )
    assert iphone16_us.overall_severity == Severity.AVOID


def test_auto_anumber_inference_and_storage_tier_checks() -> None:
    inferred_16pro = evaluate_region_and_identity(
        _make_identity(
            product_type="iPhone17,1",
            regulatory_model_number="",
            region_info="X/A",
            model_number="MYNL3X/A",
            total_disk_capacity_bytes=256 * 1024**3,
        )
    )
    assert inferred_16pro.a_number == "A3293"
    assert inferred_16pro.a_number_source == "inferred"
    assert inferred_16pro.storage_tier_gb == 256
    assert inferred_16pro.overall_severity == Severity.PASS

    inferred_13 = evaluate_region_and_identity(
        _make_identity(
            product_type="iPhone14,5",
            marketing_name="iPhone 13",
            regulatory_model_number="",
            region_info="LL/A",
            model_number="MLMT3LL/A",
            total_disk_capacity_bytes=128 * 1000**3,
        )
    )
    assert inferred_13.a_number == "A2482"
    assert inferred_13.a_number_source == "inferred"
    assert inferred_13.storage_tier_gb == 128

    for guarded in ("ZP/A", "ZA/A"):
        guarded_res = evaluate_region_and_identity(
            _make_identity(
                product_type="iPhone17,1",
                regulatory_model_number="",
                region_info=guarded,
                model_number=f"MYNG3{guarded}",
            )
        )
        assert guarded_res.a_number == ""
        assert guarded_res.a_number_source == "missing"

    weird_nand = evaluate_region_and_identity(
        _make_identity(
            product_type="iPhone17,1",
            regulatory_model_number="A3293",
            region_info="X/A",
            total_disk_capacity_bytes=180 * 1000**3,
        )
    )
    assert weird_nand.storage_tier_gb == 180
    assert any(f.code == "STORAGE_CAPACITY_UNUSUAL" for f in weird_nand.findings)


def test_complete_region_matrix_hardware_mac_imei2_and_target_profile() -> None:
    for region in ("MY/A", "TH/A", "DN/A", "HN/A", "C/A"):
        res = evaluate_region_and_identity(
            _make_identity(
                product_type="iPhone17,1",
                regulatory_model_number="",
                region_info=region,
                model_number=f"MYNL3{region}",
            )
        )
        assert res.region_tier == "TIER_1_BEST"
        assert res.overall_severity == Severity.PASS

    for region in ("KH/A", "J/A", "E/A"):
        res = evaluate_region_and_identity(
            _make_identity(
                product_type="iPhone17,1",
                regulatory_model_number="",
                region_info=region,
                model_number=f"MYNL3{region}",
            )
        )
        assert res.region_tier == "TIER_2_ACCEPTABLE"
        assert res.overall_severity == Severity.INFO

    ru = evaluate_region_and_identity(
        _make_identity(
            product_type="iPhone17,1",
            regulatory_model_number="A3293",
            region_info="RU/A",
            model_number="MYNL3RU/A",
        )
    )
    assert ru.region_tier == "AVOID"
    assert ru.overall_severity == Severity.AVOID

    tu = evaluate_region_and_identity(
        _make_identity(
            product_type="iPhone17,1",
            regulatory_model_number="A3293",
            region_info="TU/A",
            model_number="MYNL3TU/A",
        )
    )
    assert tu.region_tier == "CAUTION_VERIFY"
    assert tu.overall_severity == Severity.CAUTION

    mac_missing = evaluate_region_and_identity(
        DeviceIdentity(
            udid="00008140-MACMISS",
            product_type="iPhone17,1",
            regulatory_model_number="A3293",
            region_info="X/A",
            model_number="MYNL3X/A",
            imei="350000000000019",
            imei2="",
            wifi_address="",
            bluetooth_address="02:00:00:00:00:02",
            radio_mac_missing=True,
        )
    )
    codes = {f.code for f in mac_missing.findings}
    assert "WIFI_BT_MAC_MISSING" in codes
    assert "IMEI2_MISSING_ESIM_RISK" in codes
    assert mac_missing.overall_severity == Severity.AVOID

    target_ok = evaluate_region_and_identity(
        _make_identity(total_disk_capacity_bytes=256 * 1024**3),
        target_profile="iphone16pro_256",
    )
    assert any(f.code == "TARGET_SPEC_MATCH" for f in target_ok.findings)

    target_128 = evaluate_region_and_identity(
        _make_identity(total_disk_capacity_bytes=128 * 1024**3),
        target_profile="iphone16pro_256",
    )
    assert any(
        f.code == "TARGET_STORAGE_MISMATCH" and f.severity == Severity.AVOID
        for f in target_128.findings
    )

    target_wrong_model = evaluate_region_and_identity(
        _make_identity(
            product_type="iPhone17,2",
            marketing_name="iPhone 16 Pro Max",
            regulatory_model_number="A3296",
        ),
        target_profile="iphone16pro_256",
    )
    assert any(
        f.code == "TARGET_MODEL_MISMATCH" and f.severity == Severity.CAUTION
        for f in target_wrong_model.findings
    )
