import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from iphone_inspector.analyzers.panic import (
    CRASH_LOG_PULL_ERASE,
    CRASH_LOG_PULL_MATCH_PATTERN,
    analyze_crash_logs,
    build_safe_crash_pull_kwargs,
    load_panic_signatures,
    parse_ips_log,
)
from iphone_inspector.core.mock_provider import MockDeviceProvider
from iphone_inspector.core.models import RawCrashLog, Severity

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def test_load_panic_signatures_schema_and_count() -> None:
    schema_version, signatures = load_panic_signatures()
    assert schema_version == "1.1"
    assert len(signatures) >= 25
    ids = [sig.id for sig in signatures]
    assert len(ids) == len(set(ids))
    for sig in signatures:
        assert len(sig.patterns) >= 1
        assert sig.source_ref.strip() != ""


@pytest.mark.parametrize(
    ("filename", "expected_sig_id"),
    [
        (
            "panic-full-2026-12-18-100001-thermal-prs0.ips",
            "thermal_missing_sensor_prs0",
        ),
        (
            "panic-full-2026-12-17-100002-thermal-tg0b.ips",
            "thermal_missing_sensor_tg0b",
        ),
        (
            "panic-full-2026-12-16-100003-smc.ips",
            "smc_panic_power_rail",
        ),
        (
            "panic-full-2026-12-15-100004-aop.ips",
            "aop_panic_sensor_hub",
        ),
        (
            "panic-full-2026-12-14-100005-ans2-nand.ips",
            "ans2_nand_storage",
        ),
        (
            "panic-full-2026-12-13-100006-sep.ips",
            "sep_secure_enclave",
        ),
        (
            "panic-full-2026-12-12-100007-i2c.ips",
            "i2c_bus_timeout",
        ),
        (
            "panic-full-2026-12-11-100008-wlan.ips",
            "wlan_bluetooth_baseband",
        ),
        (
            "panic-full-2026-12-10-100009-audio-flex.ips",
            "audio_earpiece_prox_flex",
        ),
        (
            "panic-full-2026-12-18-110001-camera-isp.ips",
            "camera_isp_panic",
        ),
        (
            "panic-full-2026-12-18-110002-nfc-stockholm.ips",
            "nfc_stockholm_fault",
        ),
        (
            "panic-full-2026-12-18-110003-pmu.ips",
            "pmu_power_management",
        ),
        (
            "panic-full-2026-12-18-110004-pearl-faceid.ips",
            "faceid_pearl_truedepth",
        ),
        (
            "panic-full-2026-12-18-110005-sio.ips",
            "sio_coprocessor_panic",
        ),
        (
            "panic-full-2026-12-18-110006-iboot.ips",
            "iboot_boot_panic",
        ),
    ],
)
def test_panic_fixture_classification(filename: str, expected_sig_id: str) -> None:
    content = (FIXTURES_DIR / filename).read_text(encoding="utf-8")
    raw_log = RawCrashLog(filename=filename, content=content, source="import")
    parsed = parse_ips_log(raw_log)
    assert parsed.log_type == "panic_full"
    assert parsed.timestamp is not None
    assert parsed.product in {"iPhone17,1", "iPhone16,1"}
    assert parsed.os_version != ""
    assert parsed.panic_string != ""
    matched_ids = [match.id for match in parsed.matched_signatures]
    assert expected_sig_id in matched_ids


def test_jetsam_fixture_is_benign_clean() -> None:
    filename = "JetsamEvent-2026-12-18-090000.ips"
    content = (FIXTURES_DIR / filename).read_text(encoding="utf-8")
    raw_log = RawCrashLog(filename=filename, content=content, source="import")
    parsed = parse_ips_log(raw_log)
    assert parsed.log_type == "jetsam"

    assessment = analyze_crash_logs(
        [raw_log],
        reference_time=datetime(2026, 12, 20, 12, 0, tzinfo=UTC),
    )
    assert assessment.verdict_label == "CLEAN"
    assert assessment.overall_severity == Severity.PASS
    assert assessment.panic_full_total == 0
    assert assessment.jetsam_count == 1


def test_panic_window_counts_and_verdict_thresholds() -> None:
    ref = datetime(2026, 12, 20, 12, 0, tzinfo=UTC)

    clean = analyze_crash_logs([], reference_time=ref)
    assert clean.verdict_label == "CLEAN"
    assert clean.overall_severity == Severity.PASS

    one_panic = RawCrashLog(
        filename="panic-full-2026-12-15-100000.ips",
        content='{"bug_type":"210"}\n{"panicString":"panic: SMC PANIC test"}',
        timestamp=ref - timedelta(days=5),
        source="import",
    )
    investigate = analyze_crash_logs([one_panic], reference_time=ref)
    assert investigate.verdict_label == "INVESTIGATE"
    assert investigate.panic_7d_count == 1
    assert investigate.panic_30d_count == 1
    assert investigate.panic_90d_count == 1
    assert investigate.overall_severity in {Severity.CAUTION, Severity.AVOID, Severity.HARD_STOP}

    three_panics = [
        one_panic,
        RawCrashLog(
            filename="panic-full-2026-11-30-100000.ips",
            content='{"bug_type":"210"}\n{"panicString":"panic: i2c0 timeout"}',
            timestamp=ref - timedelta(days=20),
            source="import",
        ),
        RawCrashLog(
            filename="panic-full-2026-10-21-100000.ips",
            content='{"bug_type":"210"}\n{"panicString":"panic: AOP PANIC timeout"}',
            timestamp=ref - timedelta(days=60),
            source="import",
        ),
    ]
    hard_stop = analyze_crash_logs(three_panics, reference_time=ref)
    assert hard_stop.verdict_label == "HARD_STOP"
    assert hard_stop.overall_severity == Severity.HARD_STOP
    assert hard_stop.panic_7d_count == 1
    assert hard_stop.panic_30d_count == 2
    assert hard_stop.panic_90d_count == 3


def test_malformed_or_plain_text_panic_graceful() -> None:
    raw = RawCrashLog(
        filename="panic-full-raw-text.panic",
        content="not valid json\npanic(cpu 0): userspace watchdog timeout thermalmonitord",
        source="import",
    )
    parsed = parse_ips_log(raw)
    assert parsed.log_type == "panic_full"
    assert "thermalmonitord" in parsed.panic_string


def test_read_only_erase_false_invariant(tmp_path: Path) -> None:
    assert CRASH_LOG_PULL_ERASE is False
    kwargs = build_safe_crash_pull_kwargs(tmp_path)
    assert kwargs["erase"] is False
    assert kwargs["out"] == str(tmp_path)

    pattern = re.compile(CRASH_LOG_PULL_MATCH_PATTERN)
    assert pattern.search("panic-full-2026-12-18-100001.ips")
    assert pattern.search("ResetCounter-2026-12-18-100001.ips.synced")
    assert pattern.search("JetsamEvent-2026-12-18-090000.ips")
    assert pattern.search("panic-full-legacy.panic")


async def test_mock_provider_panic_integration() -> None:
    provider = MockDeviceProvider()

    clean_snap = await provider.collect_snapshot("clean_au_a3293")
    clean_res = analyze_crash_logs(clean_snap.crash_logs)
    assert clean_res.verdict_label == "CLEAN"
    assert clean_res.overall_severity == Severity.PASS

    boosted_snap = await provider.collect_snapshot("boosted_battery_panic")
    boosted_res = analyze_crash_logs(boosted_snap.crash_logs)
    assert boosted_res.verdict_label == "HARD_STOP"
    assert boosted_res.overall_severity == Severity.HARD_STOP
    assert boosted_res.panic_full_total == 2
    assert len(boosted_res.parsed_logs) == 2
