import json
from datetime import UTC, datetime
from pathlib import Path

from fastapi.testclient import TestClient

from iphone_inspector.api.app import create_app
from iphone_inspector.core.models import (
    ConfigurationProfile,
    DeviceIdentity,
    DeviceSnapshot,
    RawBatteryTelemetry,
    RawCrashLog,
)

TEST_TOKEN = "test-launch-token-123"


def _headers(token: str = TEST_TOKEN) -> dict[str, str]:
    return {"X-Inspector-Token": token}


def test_api_enforces_token_on_all_routes(tmp_path: Path) -> None:
    app = create_app(token=TEST_TOKEN, reports_dir=tmp_path)
    client = TestClient(app)

    routes: list[tuple[str, str, dict[str, object] | None]] = [
        ("GET", "/api/health", None),
        ("GET", "/api/scenarios", None),
        ("POST", "/api/scan", {"mode": "demo", "scenario_id": "clean_au_a3293"}),
        (
            "GET",
            "/api/telemetry/stream?mode=demo&scenario_id=clean_au_a3293&interval_s=0.05&max_events=1",
            None,
        ),
        (
            "POST",
            "/api/battery/wh-check",
            {"claimed_health_pct": 95.0, "product_type": "iPhone17,1"},
        ),
        ("POST", "/api/import", {"filename": "note.txt", "content": "Test Score: 98"}),
        ("POST", "/api/checklist/score", {"manual_statuses": {}}),
        ("POST", "/api/region/a-number", {"a_number": "A3293"}),
        ("POST", "/api/report/export", {"notes": "test"}),
        ("POST", "/api/report/export-json", {"notes": "test"}),
        ("POST", "/api/report/export-whole", {"notes": "test"}),
        ("POST", "/api/report/open", {"saved_path": "report.html", "action": "open"}),
        ("GET", "/api/history", None),
        ("POST", "/api/history/1-000000/load", None),
        ("DELETE", "/api/history", None),
        ("GET", "/api/credits", None),
    ]

    for method, path, payload in routes:
        res_missing = client.request(method, path, json=payload)
        assert res_missing.status_code == 401, f"Missing token allowed on {method} {path}"

        res_wrong = client.request(
            method, path, json=payload, headers=_headers("wrong-token")
        )
        assert res_wrong.status_code == 401, f"Wrong token allowed on {method} {path}"


def test_api_happy_paths_and_report_export(tmp_path: Path) -> None:
    app = create_app(token=TEST_TOKEN, reports_dir=tmp_path)
    client = TestClient(app)

    # 1. Health & security headers & Windows Apple USB service pre-flight
    health = client.get("/api/health", headers=_headers())
    assert health.status_code == 200
    assert health.json()["read_only"] is True
    assert "usb_service" in health.json()
    assert health.headers.get("cache-control") == "no-store"
    assert health.headers.get("x-content-type-options") == "nosniff"

    # 2. Scenarios
    scenarios = client.get("/api/scenarios", headers=_headers())
    assert scenarios.status_code == 200
    scenario_ids = [s["id"] for s in scenarios.json()["scenarios"]]
    assert scenario_ids == [
        "clean_au_a3293",
        "ideal_sg_a3293_256",
        "acceptable_kr_a3293_256",
        "avoid_uae_ae_a3292_256",
        "avoid_hk_a3294_256",
        "boosted_battery_panic",
        "cut_sim_us_a3083_scam",
    ]
    assert "iPhone17,1" in scenarios.json()["battery_presets"]

    # 3. Scan clean scenario, scam scenario, unknown scenario, and missing USB
    scan_clean = client.post(
        "/api/scan",
        headers=_headers(),
        json={"mode": "demo", "scenario_id": "clean_au_a3293", "settings_health_pct": 94.0},
    )
    assert scan_clean.status_code == 200
    assert scan_clean.json()["buyer_score"]["verdict"] == "BUY"

    scan_scam = client.post(
        "/api/scan",
        headers=_headers(),
        json={
            "mode": "demo",
            "scenario_id": "cut_sim_us_a3083_scam",
            "settings_health_pct": 99.0,
        },
    )
    assert scan_scam.status_code == 200
    assert scan_scam.json()["buyer_score"]["verdict"] == "WALK_AWAY"

    scan_missing = client.post(
        "/api/scan",
        headers=_headers(),
        json={"mode": "demo", "scenario_id": "unknown_id"},
    )
    assert scan_missing.status_code == 404

    scan_usb = client.post(
        "/api/scan",
        headers=_headers(),
        json={"mode": "usb"},
    )
    assert scan_usb.status_code == 503

    # Re-scan clean for subsequent stateful checks
    client.post(
        "/api/scan",
        headers=_headers(),
        json={"mode": "demo", "scenario_id": "clean_au_a3293", "settings_health_pct": 94.0},
    )

    # 4. SSE 1 Hz stream (header + query param token)
    sse_url = (
        "/api/telemetry/stream?mode=demo&scenario_id=clean_au_a3293"
        "&interval_s=0.05&max_events=3"
    )
    with client.stream("GET", sse_url, headers=_headers()) as stream_res:
        assert stream_res.status_code == 200
        assert stream_res.headers["content-type"].startswith("text/event-stream")
        data_lines = [
            line for line in stream_res.iter_lines() if line.startswith("data:")
        ]
        assert len(data_lines) == 3
        first_event = json.loads(data_lines[0].removeprefix("data:").strip())
        assert "voltage_mv" in first_event
        assert "apple_raw_current_capacity_mah" in first_event
        assert "frozen_warning" in first_event

    with client.stream(
        "GET", f"{sse_url}&token={TEST_TOKEN}"
    ) as stream_query_res:
        assert stream_query_res.status_code == 200

    # 5. Battery Wh check updates buyer_score
    wh_boost = client.post(
        "/api/battery/wh-check",
        headers=_headers(),
        json={
            "claimed_health_pct": 100.0,
            "measured_wh": 6.8,
            "product_type": "iPhone17,1",
        },
    )
    assert wh_boost.status_code == 200
    assert wh_boost.json()["wh_check"]["finding"]["code"] == "WH_BOOST_SUSPECTED"
    assert wh_boost.json()["buyer_score"]["verdict"] == "NEGOTIATE"

    wh_bad = client.post(
        "/api/battery/wh-check",
        headers=_headers(),
        json={
            "claimed_health_pct": 100.0,
            "product_type": "iPhone17,1",
            "start_soc_pct": 80.0,
            "end_soc_pct": 20.0,
        },
    )
    assert wh_bad.status_code == 400

    # 6. Import + correlation
    imp = client.post(
        "/api/import",
        headers=_headers(),
        json={
            "filename": "3utools_fake.txt",
            "content": (
                "3uTools Verification Report\n"
                "Serial Number: WRONG99999999\n"
                "Test Score: 98\n"
            ),
        },
    )
    assert imp.status_code == 200
    assert any(
        f["code"] == "IMPORT_DEVICE_MISMATCH" for f in imp.json()["correlation_findings"]
    )

    # 7. Checklist score update
    score_res = client.post(
        "/api/checklist/score",
        headers=_headers(),
        json={"manual_statuses": {"live_erase_activation": "FAIL"}},
    )
    assert score_res.status_code == 200
    assert score_res.json()["verdict"] == "WALK_AWAY"

    # 8. Report export & confined report open security
    export_res = client.post(
        "/api/report/export",
        headers=_headers(),
        json={"notes": "Shop check completed."},
    )
    assert export_res.status_code == 200
    export_body = export_res.json()
    assert export_body["filename"].endswith(".html")
    saved = Path(export_body["saved_path"])
    assert saved.exists()
    assert saved.resolve().is_relative_to(tmp_path.resolve())
    assert "<!DOCTYPE html>" in export_body["html"]

    # 8a. Full AI-ready JSON export & confined open check
    json_res = client.post(
        "/api/report/export-json",
        headers=_headers(),
        json={
            "notes": "AI audit bundle.",
            "charge_test": {
                "status": "Stopped",
                "elapsed_sec": 420,
                "sample_count": 420,
                "start_soc_pct": 73,
                "current_soc_pct": 79,
                "edge_start_soc_pct": 74,
                "edge_end_soc_pct": 79,
                "edge_delta_soc_pct": 5,
                "accumulated_mah": 165.0,
                "accumulated_wh": 0.712,
                "edge_accumulated_mah": 148.0,
                "projected_pack_mah": 2960,
                "projected_health_pct": 92.3,
                "confidence": "medium",
            },
        },
    )
    assert json_res.status_code == 200
    json_body = json_res.json()
    assert json_body["filename"].endswith(".json")
    saved_json = Path(json_body["saved_path"])
    assert saved_json.exists()
    assert saved_json.resolve().is_relative_to(tmp_path.resolve())
    parsed_audit = json.loads(json_body["json_text"])
    assert parsed_audit["schema_version"] == "1.5"
    assert parsed_audit["charge_test"]["edge_delta_soc_pct"] == 5
    assert "benchmark" in parsed_audit
    assert parsed_audit["benchmark"]["metrics"]
    assert "buyer_score" in parsed_audit
    assert "session_comparison" in parsed_audit

    open_json_res = client.post(
        "/api/report/open",
        headers=_headers(),
        json={"saved_path": str(saved_json), "action": "reveal"},
    )
    assert open_json_res.status_code == 200

    # 8a2. Unified Whole Session Export (HTML + AI JSON)
    whole_res = client.post(
        "/api/report/export-whole",
        headers=_headers(),
        json={"notes": "Whole batch final audit.", "save_to_disk": True},
    )
    assert whole_res.status_code == 200
    whole_body = whole_res.json()
    assert whole_body["html_filename"].startswith("whole-inspection-")
    assert whole_body["json_filename"].startswith("whole-inspection-")
    whole_html_path = Path(whole_body["html_saved_path"])
    whole_json_path = Path(whole_body["json_saved_path"])
    assert whole_html_path.exists()
    assert whole_json_path.exists()
    assert "Whole Session AI Cross-Audit Report" in whole_body["html"]
    whole_parsed = json.loads(whole_body["json_text"])
    assert "ai_audit_prompt" in whole_parsed
    assert len(whole_parsed["session_comparison"]) >= 1

    traversal_res = client.post(
        "/api/report/open",
        headers=_headers(),
        json={"saved_path": str(tmp_path.parent / "evil.html"), "action": "open"},
    )
    assert traversal_res.status_code == 403

    bad_ext_file = tmp_path / "not_html.txt"
    bad_ext_file.write_text("x", encoding="utf-8")
    non_html_res = client.post(
        "/api/report/open",
        headers=_headers(),
        json={"saved_path": str(bad_ext_file), "action": "open"},
    )
    assert non_html_res.status_code == 403

    missing_html_res = client.post(
        "/api/report/open",
        headers=_headers(),
        json={"saved_path": str(tmp_path / "missing.html"), "action": "open"},
    )
    assert missing_html_res.status_code == 404

    # 8b. Manual A-number confirmation (including validation) & checklist reset
    bad_a_res = client.post(
        "/api/region/a-number",
        headers=_headers(),
        json={"a_number": "3293"},
    )
    assert bad_a_res.status_code == 400

    confirm_res = client.post(
        "/api/region/a-number",
        headers=_headers(),
        json={"a_number": "A3292"},
    )
    assert confirm_res.status_code == 200
    assert confirm_res.json()["region"]["a_number"] == "A3292"

    switch_res = client.post(
        "/api/scan",
        headers=_headers(),
        json={"mode": "demo", "scenario_id": "boosted_battery_panic", "settings_health_pct": 99.0},
    )
    assert switch_res.status_code == 200
    assert switch_res.json()["buyer_score"]["pending_count"] == 9

    # 9. Credits
    credits_res = client.get("/api/credits", headers=_headers())
    assert credits_res.status_code == 200
    names = {item["name"] for item in credits_res.json()["libraries"]}
    assert "pymobiledevice3" in names
    assert "clean_room_notice" in credits_res.json()


def test_api_sse_emits_frozen_telemetry_warning_over_persistent_usb_stream(
    tmp_path: Path,
) -> None:
    class _StaticUsbProvider:
        provider_name = "StaticUsb"
        source_mode = "usb"

        async def list_devices(self) -> list[str]:
            return ["USB-STATIC"]

        async def get_identity(self, udid: str | None = None) -> DeviceIdentity:
            return DeviceIdentity(udid="USB-STATIC")

        async def get_battery_telemetry(
            self, udid: str | None = None
        ) -> RawBatteryTelemetry:
            return RawBatteryTelemetry(
                voltage_mv=4050,
                instant_amperage_ma=1200,
                temperature_c=30.0,
                is_charging=True,
                captured_at=datetime.now(UTC),
            )

        async def stream_battery_telemetry(
            self,
            udid: str | None = None,
            *,
            interval_s: float = 1.0,
            max_events: int | None = None,
        ):
            for _ in range(max_events or 20):
                yield await self.get_battery_telemetry(udid)

        async def pull_crash_logs(self, udid: str | None = None) -> list[RawCrashLog]:
            return []

        async def get_profiles(
            self, udid: str | None = None
        ) -> list[ConfigurationProfile]:
            return []

        async def collect_snapshot(self, udid: str | None = None) -> DeviceSnapshot:
            return DeviceSnapshot(
                source_mode="usb",
                captured_at=datetime.now(UTC),
                identity=await self.get_identity(udid),
            )

    app = create_app(
        token=TEST_TOKEN,
        usb_provider=_StaticUsbProvider(),  # type: ignore[arg-type]
        reports_dir=tmp_path,
    )
    client = TestClient(app)
    with client.stream(
        "GET",
        "/api/telemetry/stream?mode=usb&interval_s=0.02&max_events=20",
        headers=_headers(),
    ) as stream_res:
        assert stream_res.status_code == 200
        events = [
            json.loads(line.removeprefix("data:").strip())
            for line in stream_res.iter_lines()
            if line.startswith("data:")
        ]
    assert len(events) == 20
    assert events[0]["frozen_warning"] is None
    assert events[18]["frozen_warning"] is None
    assert events[19]["frozen_warning"]["code"] == "BATTERY_TELEMETRY_FROZEN"


def test_api_analytics_battery_and_session_history(tmp_path: Path) -> None:
    app = create_app(token=TEST_TOKEN, reports_dir=tmp_path)
    client = TestClient(app)

    scan1 = client.post(
        "/api/scan",
        headers=_headers(),
        json={"mode": "demo", "scenario_id": "clean_au_a3293", "settings_health_pct": 94.0},
    )
    assert scan1.status_code == 200
    payload1 = scan1.json()
    assert payload1["analytics_battery"]["log_count"] >= 2
    assert payload1["analytics_battery"]["overall_severity"] == "PASS"

    scan2 = client.post(
        "/api/scan",
        headers=_headers(),
        json={"mode": "demo", "scenario_id": "boosted_battery_panic"},
    )
    assert scan2.status_code == 200
    payload2 = scan2.json()
    assert payload2["analytics_battery"]["overall_severity"] == "AVOID"
    assert payload2["battery"]["settings_health_source"] == "analytics"

    confirm = client.post(
        "/api/region/a-number",
        headers=_headers(),
        json={"a_number": "A3293"},
    )
    assert confirm.status_code == 200

    history_res = client.get("/api/history", headers=_headers())
    assert history_res.status_code == 200
    entries = history_res.json()["entries"]
    assert len(entries) == 2
    assert entries[0]["rank"] == 1
    assert entries[0]["verdict"] == "BUY"
    assert entries[1]["a_number"] == "A3293"

    clear_res = client.delete("/api/history", headers=_headers())
    assert clear_res.status_code == 200
    assert clear_res.json()["entries"] == []

    # 5-device shop batch comparison + full report recall
    for sid, health in [
        ("avoid_hk_a3294_256", 92.0),
        ("acceptable_kr_a3293_256", 91.0),
        ("avoid_uae_ae_a3292_256", 93.0),
        ("clean_au_a3293", 94.0),
        ("ideal_sg_a3293_256", 97.0),
    ]:
        res = client.post(
            "/api/scan",
            headers=_headers(),
            json={
                "mode": "demo",
                "scenario_id": sid,
                "settings_health_pct": health,
                "target_profile": "iphone16pro_256",
            },
        )
        assert res.status_code == 200

    ranked = client.get("/api/history", headers=_headers()).json()["entries"]
    assert len(ranked) == 5
    assert [e["rank"] for e in ranked] == [1, 2, 3, 4, 5]
    assert ranked[0]["serial_suffix"] == "INT4"
    assert ranked[0]["region_tier"] == "TIER_1_BEST"
    assert ranked[-1]["verdict"] == "WALK_AWAY"

    load_first = client.post(f"/api/history/{ranked[0]['id']}/load", headers=_headers())
    assert load_first.status_code == 200
    assert load_first.json()["snapshot"]["identity"]["serial_number"] == "MOCKSG16MINT4"

    missing_load = client.post("/api/history/nonexistent/load", headers=_headers())
    assert missing_load.status_code == 404
