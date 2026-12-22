import html as html_lib
from datetime import UTC, datetime
from pathlib import Path

from iphone_inspector.analyzers.battery import analyze_battery, evaluate_wh_check
from iphone_inspector.analyzers.panic import analyze_crash_logs
from iphone_inspector.analyzers.region import evaluate_region_and_identity
from iphone_inspector.analyzers.scoring import CHECKLIST_STAGES, compute_buyer_score
from iphone_inspector.analyzers.security import analyze_security
from iphone_inspector.core.mock_provider import MockDeviceProvider
from iphone_inspector.core.models import ChargeTestSummary
from iphone_inspector.reporting.html_report import (
    InspectionReportBundle,
    export_html_report,
    render_html_report,
)


async def _build_bundle(
    scenario_id: str,
    *,
    device_name_override: str | None = None,
    serial_override: str | None = None,
    notes: str = "",
) -> InspectionReportBundle:
    provider = MockDeviceProvider()
    snap = await provider.collect_snapshot(scenario_id)
    if device_name_override is not None or serial_override is not None:
        updates: dict[str, str] = {}
        if device_name_override is not None:
            updates["device_name"] = device_name_override
        if serial_override is not None:
            updates["serial_number"] = serial_override
        snap = snap.model_copy(update={"identity": snap.identity.model_copy(update=updates)})

    assert snap.battery is not None
    region = evaluate_region_and_identity(snap.identity)
    settings_pct = 94.0 if scenario_id == "clean_au_a3293" else 99.0
    battery = analyze_battery(
        snap.battery,
        settings_health_pct=settings_pct,
        first_use_date=snap.identity.first_use_date,
    )
    wh_check = evaluate_wh_check(
        claimed_health_pct=settings_pct,
        product_type=snap.identity.product_type,
        measured_wh=9.0 if scenario_id == "clean_au_a3293" else 6.8,
    )
    panic = analyze_crash_logs(snap.crash_logs)
    security = analyze_security(
        snap.profiles,
        is_supervised=snap.identity.is_supervised,
        crash_logs=snap.crash_logs,
    )
    buyer_score = compute_buyer_score(
        region=region,
        battery=battery,
        panic=panic,
        security=security,
        wh_check=wh_check,
        manual_statuses={
            s.id: "PASS" for s in CHECKLIST_STAGES if s.kind == "manual"
        },
    )
    return InspectionReportBundle(
        generated_at=datetime(2026, 12, 20, 11, 0, tzinfo=UTC),
        snapshot=snap,
        region=region,
        battery=battery,
        wh_check=wh_check,
        charge_test=ChargeTestSummary(
            status="Projection available",
            elapsed_sec=320,
            sample_count=320,
            start_soc_pct=50,
            current_soc_pct=56,
            edge_start_soc_pct=51,
            edge_end_soc_pct=56,
            edge_delta_soc_pct=5,
            accumulated_mah=180.0,
            accumulated_wh=0.72,
            edge_accumulated_mah=168.0,
            projected_pack_mah=3360,
            projected_health_pct=93.8,
            confidence="medium",
        ),
        panic=panic,
        security=security,
        buyer_score=buyer_score,
        notes=notes,
    )


async def test_render_html_report_contents_and_print_css() -> None:
    clean_bundle = await _build_bundle("clean_au_a3293")
    html = render_html_report(clean_bundle)

    assert "<!DOCTYPE html>" in html
    assert "iPhone 16 Pro" in html
    assert "MOCKAU16PRO01" in html
    assert "350000000000019" in html
    assert "BUY" in html
    assert "Timed USB Charge Test" in html
    assert "MEDIUM" in html
    assert "@media print" in html
    assert "pymobiledevice3" in html
    assert "FastAPI" in html
    assert "iFixit" in html
    for stage in CHECKLIST_STAGES:
        assert html_lib.escape(stage.title) in html

    scam_bundle = await _build_bundle("cut_sim_us_a3083_scam")
    scam_html = render_html_report(scam_bundle)
    assert "WALK_AWAY" in scam_html
    assert "HARD_STOP" in scam_html


async def test_render_html_escapes_xss_and_sanitizes_export_path(tmp_path: Path) -> None:
    bundle = await _build_bundle(
        "clean_au_a3293",
        device_name_override="<script>alert(1)</script>",
        serial_override="../evil\\path",
        notes="<script>alert('xss')</script>Seller refused live erase",
    )
    html = render_html_report(bundle)
    assert "<script>alert(1)</script>" not in html
    assert "<script>alert('xss')</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html

    saved_path = export_html_report(bundle, output_dir=tmp_path)
    assert saved_path.exists()
    assert saved_path.suffix == ".html"
    assert saved_path.resolve().is_relative_to(tmp_path.resolve())
    assert ".." not in saved_path.name
    assert saved_path.read_text(encoding="utf-8") == html
