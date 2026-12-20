from iphone_inspector.analyzers.battery import analyze_battery
from iphone_inspector.analyzers.panic import analyze_crash_logs
from iphone_inspector.analyzers.region import evaluate_region_and_identity
from iphone_inspector.analyzers.scoring import (
    CHECKLIST_STAGES,
    ChecklistStatus,
    compute_buyer_score,
)
from iphone_inspector.analyzers.security import analyze_security
from iphone_inspector.core.mock_provider import MockDeviceProvider
from iphone_inspector.core.models import Severity


def _all_manual_pass() -> dict[str, ChecklistStatus]:
    return {
        stage.id: "PASS"
        for stage in CHECKLIST_STAGES
        if stage.kind == "manual"
    }


def test_checklist_stages_sum_to_100() -> None:
    assert len(CHECKLIST_STAGES) == 13
    assert sum(stage.weight for stage in CHECKLIST_STAGES) == 100
    assert len({stage.id for stage in CHECKLIST_STAGES}) == 13


async def test_buyer_score_clean_complete_and_pending() -> None:
    provider = MockDeviceProvider()
    snap = await provider.collect_snapshot("clean_au_a3293")
    assert snap.battery is not None

    region = evaluate_region_and_identity(snap.identity)
    battery = analyze_battery(
        snap.battery,
        settings_health_pct=94.0,
        first_use_date=snap.identity.first_use_date,
    )
    panic = analyze_crash_logs(snap.crash_logs)
    security = analyze_security(
        snap.profiles,
        is_supervised=snap.identity.is_supervised,
        crash_logs=snap.crash_logs,
    )

    full_res = compute_buyer_score(
        region=region,
        battery=battery,
        panic=panic,
        security=security,
        manual_statuses=_all_manual_pass(),
    )
    assert full_res.score == 100
    assert full_res.verdict == "BUY"
    assert full_res.checklist_complete is True
    assert full_res.pending_count == 0
    assert full_res.hard_stop_reasons == []

    pending_res = compute_buyer_score(
        region=region,
        battery=battery,
        panic=panic,
        security=security,
    )
    assert pending_res.score == 100
    assert pending_res.verdict == "BUY"
    assert pending_res.checklist_complete is False
    assert pending_res.pending_count == 9


async def test_buyer_score_negotiate_and_walk_away_overrides() -> None:
    provider = MockDeviceProvider()
    snap = await provider.collect_snapshot("clean_au_a3293")
    assert snap.battery is not None

    # Create negotiable combination: AE/A (CAUTION) + 82% battery (CAUTION)
    caution_identity = snap.identity.model_copy(update={"region_info": "AE/A"})
    caution_battery_raw = snap.battery.model_copy(
        update={
            "nominal_charge_capacity_mah": 2937,  # 82.0%
            "apple_raw_max_capacity_mah": 2945,
        }
    )
    region = evaluate_region_and_identity(caution_identity)
    battery = analyze_battery(caution_battery_raw, settings_health_pct=82.0)
    panic = analyze_crash_logs([])
    security = analyze_security([])

    negotiate_res = compute_buyer_score(
        region=region,
        battery=battery,
        panic=panic,
        security=security,
        manual_statuses=_all_manual_pass(),
    )
    assert negotiate_res.verdict == "NEGOTIATE"
    assert 65 <= negotiate_res.score <= 94

    # Hard stop scenario overrides even if all manual checks are PASS
    scam = await provider.collect_snapshot("cut_sim_us_a3083_scam")
    assert scam.battery is not None
    scam_res = compute_buyer_score(
        region=evaluate_region_and_identity(scam.identity),
        battery=analyze_battery(
            scam.battery,
            settings_health_pct=99.0,
            first_use_date=scam.identity.first_use_date,
        ),
        panic=analyze_crash_logs(scam.crash_logs),
        security=analyze_security(
            scam.profiles,
            is_supervised=scam.identity.is_supervised,
            crash_logs=scam.crash_logs,
        ),
        manual_statuses=_all_manual_pass(),
    )
    assert scam_res.verdict == "WALK_AWAY"
    assert len(scam_res.hard_stop_reasons) >= 1
    assert scam_res.overall_severity == Severity.HARD_STOP

    # Critical manual failure triggers WALK_AWAY
    manual_fail = _all_manual_pass()
    manual_fail["live_erase_activation"] = "FAIL"
    crit_fail_res = compute_buyer_score(
        region=evaluate_region_and_identity(snap.identity),
        battery=analyze_battery(snap.battery, settings_health_pct=94.0),
        panic=panic,
        security=security,
        manual_statuses=manual_fail,
    )
    assert crit_fail_res.verdict == "WALK_AWAY"
    assert len(crit_fail_res.hard_stop_reasons) >= 1
