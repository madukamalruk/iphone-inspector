import json
from pathlib import Path

import pytest

from iphone_inspector.analyzers.importers import (
    correlate_import_with_snapshot,
    import_external_file,
)
from iphone_inspector.core.mock_provider import MockDeviceProvider
from iphone_inspector.core.models import Severity

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def test_import_ips_file() -> None:
    ips_path = FIXTURES_DIR / "panic-full-2026-12-18-100001-thermal-prs0.ips"
    content = ips_path.read_text(encoding="utf-8")
    report = import_external_file(ips_path.name, content)
    assert report.source_format == "ips"
    assert len(report.crash_logs) == 1
    assert any("PANIC" in f.code for f in report.findings)


def test_import_3utools_txt_clean_and_changed_parts() -> None:
    clean_txt = "\n".join(
        [
            "3uTools Verification Report",
            "Device Model: iPhone 16 Pro (A3293)",
            "Sales Region: X/A",
            "Serial Number: MOCKAU16PRO01",
            "IMEI: 350000000000019",
            "Test Score: 98",
            "Battery Serial Number: F8Y44120001MOCKAU | Normal",
            "Screen Serial Number: G9912345678MOCK | Normal",
        ]
    )
    clean_report = import_external_file("3utools_report.txt", clean_txt)
    assert clean_report.source_format == "3utools_txt"
    assert clean_report.serial_number == "MOCKAU16PRO01"
    assert clean_report.imei == "350000000000019"
    assert clean_report.verification_score == 98
    assert clean_report.changed_parts == []
    assert clean_report.overall_severity == Severity.PASS

    flagged_txt = "\n".join(
        [
            "3uTools Verification Report",
            "Device Model: iPhone 16 Pro (A3293)",
            "Serial Number: MOCKSG16PRO02",
            "Test Score: 82",
            "Battery Serial Number: F8Y45080002MOCKSG | May be changed",
        ]
    )
    flagged_report = import_external_file("3utools_flagged.txt", flagged_txt)
    assert flagged_report.overall_severity == Severity.AVOID
    assert "Battery Serial Number" in flagged_report.changed_parts
    assert any(f.code == "IMPORT_3UTOOLS_PARTS_CHANGED" for f in flagged_report.findings)


def test_import_3utools_html_and_json() -> None:
    html_report = """
    <html><body>
      <h1>3uTools Verification Report</h1>
      <table>
        <tr><th>Item</th><th>Read Value</th><th>Result</th></tr>
        <tr><td>Serial Number</td><td>MOCKAU16PRO01</td><td>Normal</td></tr>
        <tr><td>Test Score</td><td>76</td><td>Warning</td></tr>
        <tr><td>Screen Serial Number</td><td>UNKNOWN_PANEL</td><td>May be changed</td></tr>
      </table>
    </body></html>
    """
    parsed_html = import_external_file("verification.html", html_report)
    assert parsed_html.source_format == "3utools_html"
    assert parsed_html.serial_number == "MOCKAU16PRO01"
    assert parsed_html.verification_score == 76
    assert "Screen Serial Number" in parsed_html.changed_parts
    assert parsed_html.overall_severity == Severity.AVOID

    json_report = json.dumps(
        {
            "tool": "3uTools",
            "SerialNumber": "MOCKAU16PRO01",
            "SalesRegion": "X/A",
            "Score": 100,
            "Parts": [
                {"Item": "Battery", "Status": "Normal"},
                {"Item": "Rear Camera", "Status": "Normal"},
            ],
        }
    )
    parsed_json = import_external_file("3utools_export.json", json_report)
    assert parsed_json.source_format == "3utools_json"
    assert parsed_json.verification_score == 100
    assert parsed_json.overall_severity == Severity.PASS


def test_import_imazing_csv_and_json() -> None:
    imazing_csv = "\n".join(
        [
            (
                "Device Name,Serial Number,Battery Design Max Charge,"
                "Battery Effective Max Charge,Battery Health,Battery Charge Cycles"
            ),
            "Mock 16 Pro,MOCKSG16PRO02,3582,2790,77.9%,540",
        ]
    )
    csv_report = import_external_file("imazing_battery.csv", imazing_csv)
    assert csv_report.source_format == "imazing_csv"
    assert csv_report.serial_number == "MOCKSG16PRO02"
    assert csv_report.battery_health_pct == pytest.approx(77.9, abs=0.1)
    assert csv_report.cycle_count == 540
    assert csv_report.overall_severity == Severity.AVOID

    imazing_json = json.dumps(
        {
            "source": "iMazing",
            "SerialNumber": "MOCKAU16PRO01",
            "BatteryDesignMaxCharge": 3582,
            "BatteryEffectiveMaxCharge": 3367,
            "BatteryHealthPercent": 94.0,
            "BatteryChargeCycles": 118,
        }
    )
    json_report = import_external_file("imazing_battery.json", imazing_json)
    assert json_report.source_format == "imazing_json"
    assert json_report.battery_health_pct == pytest.approx(94.0, abs=0.1)
    assert json_report.cycle_count == 118
    assert json_report.overall_severity == Severity.PASS


async def test_correlate_import_with_snapshot_and_validation() -> None:
    provider = MockDeviceProvider()
    clean_snap = await provider.collect_snapshot("clean_au_a3293")

    matching = import_external_file(
        "3utools_match.txt",
        "3uTools Verification Report\nSerial Number: MOCKAU16PRO01\nTest Score: 98\n",
    )
    match_findings = correlate_import_with_snapshot(matching, clean_snap)
    assert any(f.severity == Severity.PASS for f in match_findings)

    mismatched = import_external_file(
        "3utools_fake.txt",
        (
            "3uTools Verification Report\n"
            "Serial Number: WRONG99999999\n"
            "IMEI: 359999999999999\n"
            "Test Score: 98\n"
        ),
    )
    mismatch_findings = correlate_import_with_snapshot(mismatched, clean_snap)
    assert any(
        f.code == "IMPORT_DEVICE_MISMATCH" and f.severity == Severity.HARD_STOP
        for f in mismatch_findings
    )

    with pytest.raises(ValueError):
        import_external_file("broken.json", "{not valid json")


def test_import_analytics_ips_daily_battery_log() -> None:
    ndjson = "\n".join(
        [
            json.dumps({"bug_type": "298", "os_version": "iPhone OS 18.3.1"}),
            json.dumps(
                {
                    "name": "com.apple.power.battery.daily",
                    "message": {
                        "last_value_MaximumCapacityPercent": 81,
                        "last_value_CycleCount": 420,
                        "last_value_NominalChargeCapacity": 2901,
                        "last_value_AppleRawMaxCapacity": 2890,
                        "last_value_DesignCapacity": 3582,
                    },
                }
            ),
        ]
    )
    report = import_external_file("Analytics-2026-12-18-000100.ips.ca.synced", ndjson)
    assert report.source_format == "analytics_ips"
    assert report.battery_health_pct == pytest.approx(81.0, abs=0.1)
    assert report.cycle_count == 420
    assert report.overall_severity == Severity.PASS

    with pytest.raises(ValueError):
        import_external_file("huge.txt", "A" * (10 * 1024 * 1024 + 10))
