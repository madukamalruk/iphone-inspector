"""Module 5: 30-minute buyer checklist and weighted 100-point scoring engine."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Literal

from pydantic import BaseModel, Field

from iphone_inspector.analyzers.battery import BatteryAssessment, WhCheckResult
from iphone_inspector.analyzers.panic import PanicAssessment
from iphone_inspector.analyzers.region import RegionAssessment
from iphone_inspector.analyzers.security import SecurityAssessment
from iphone_inspector.core.models import Finding, Severity, worst_severity

ChecklistStatus = Literal["PASS", "CAUTION", "FAIL", "PENDING", "NA"]
BuyerVerdict = Literal["BUY", "NEGOTIATE", "WALK_AWAY"]


class ChecklistStageSpec(BaseModel):
    """Definition of one inspection stage in the 30-minute buyer checklist."""

    id: str
    order: int
    title: str
    category: str
    weight: int
    kind: Literal["auto", "manual"]
    critical: bool = False
    guidance: str


CHECKLIST_STAGES: tuple[ChecklistStageSpec, ...] = (
    ChecklistStageSpec(
        id="physical_lci_screws",
        order=1,
        title="Physical, LCI & Pentalobe Screws",
        category="Physical",
        weight=8,
        kind="manual",
        guidance=(
            "Inspect pentalobe screws for tool marks, display-to-frame seal gap, "
            "and SIM-tray Liquid Contact Indicator (white, not red/pink)."
        ),
    ),
    ChecklistStageSpec(
        id="region_trcsl",
        order=2,
        title="Region Suffix, A-Number & TRCSL / Apple Coverage",
        category="Identity (M1)",
        weight=10,
        kind="auto",
        critical=True,
        guidance=(
            "Confirm A-number inside USB-C port matches About, avoid LL/A & CH/A, "
            "and verify Serial on checkcoverage.apple.com + IMEI via TRCSL 1909."
        ),
    ),
    ChecklistStageSpec(
        id="parts_history",
        order=3,
        title="Parts & Service History, True Tone & Auto-Brightness",
        category="Software",
        weight=8,
        kind="manual",
        guidance=(
            "Check Settings -> General -> About -> Parts & Service History for "
            "'Unknown'/'Used' notices, confirm True Tone toggles cleanly, and verify "
            "Auto-Brightness responds to covering the ambient light sensor."
        ),
    ),
    ChecklistStageSpec(
        id="battery_lab",
        order=4,
        title="Raw Battery Health, Boost Check & Wh Test",
        category="Battery (M2)",
        weight=12,
        kind="auto",
        critical=True,
        guidance=(
            "Confirm raw AppleSmartBattery capacity matches Settings within < 5 pp "
            "and cycle/manufacture dates are plausible."
        ),
    ),
    ChecklistStageSpec(
        id="panic_logs",
        order=5,
        title="Analytics Panic & Reset Log Scan",
        category="Hardware (M3)",
        weight=12,
        kind="auto",
        critical=True,
        guidance="Verify zero panic-full logs in Analytics Data and read-only pull.",
    ),
    ChecklistStageSpec(
        id="laptop_security_scan",
        order=6,
        title="MDM, Supervision, Root CA & Profile Audit",
        category="Security (M4)",
        weight=10,
        kind="auto",
        critical=True,
        guidance="Confirm IsSupervised=False and zero MDM or untrusted Root CA profiles.",
    ),
    ChecklistStageSpec(
        id="apple_diagnostics",
        order=7,
        title="Manual Analytics Logs, VPN/Profiles & Apple Diagnostics",
        category="Diagnostics",
        weight=6,
        kind="manual",
        guidance=(
            "Open Settings -> Privacy & Security -> Analytics Data to spot any manual "
            "panic logs, verify Settings -> General -> VPN & Device Management is empty, "
            "and run built-in Apple Diagnostics if available."
        ),
    ),
    ChecklistStageSpec(
        id="live_erase_activation",
        order=8,
        title="Live Erase All Content & Online Activation",
        category="Activation",
        weight=8,
        kind="manual",
        critical=True,
        guidance=(
            "Watch seller sign out of Find My / Apple ID, run Erase All Content and "
            "Settings, and activate cleanly with your own SIM & Apple ID."
        ),
    ),
    ChecklistStageSpec(
        id="oled_touch_faceid",
        order=9,
        title="OLED Uniformity, 120Hz ProMotion, Touch & Face ID",
        category="Display & Biometrics",
        weight=6,
        kind="manual",
        critical=True,
        guidance=(
            "Test gray/black uniformity, 120Hz scroll smoothness, full-screen touch "
            "drag test, and live Face ID enrollment."
        ),
    ),
    ChecklistStageSpec(
        id="cameras_audio_sensors",
        order=10,
        title="Cameras (0.5x–5x), Camera Control, Action Button & Audio",
        category="Optics & Audio",
        weight=6,
        kind="manual",
        guidance=(
            "Test every lens (0.5x/1x/5x focus, OIS), test the capacitive Camera Control "
            "press/slide button & Action button (iPhone 16 Pro), earpiece/speakers, Voice "
            "Memos mics, and proximity sensor."
        ),
    ),
    ChecklistStageSpec(
        id="sim_connectivity",
        order=11,
        title="Local SIM Calls, 4G/5G Data, Wi-Fi, BT & AirDrop",
        category="Connectivity",
        weight=5,
        kind="manual",
        guidance="Place a live test call with a Sri Lankan SIM and test Wi-Fi/BT/GPS.",
    ),
    ChecklistStageSpec(
        id="usbc_drain_test",
        order=12,
        title="USB-C PD Fast Charge, Data Sync & 10-Min Drain Check",
        category="Power",
        weight=5,
        kind="manual",
        guidance=(
            "Confirm stable USB-C charging/data connection, MagSafe coil, and "
            "<= 3–4% battery drain during 10 min camera/screen benchmark."
        ),
    ),
    ChecklistStageSpec(
        id="written_invoice",
        order=13,
        title="IMEI-Stamped Invoice & Checking Warranty Terms",
        category="Purchase Safety",
        weight=4,
        kind="manual",
        guidance=(
            "Obtain a dated receipt listing exact IMEI, Serial, seller NIC/address, "
            "and written checking warranty return terms."
        ),
    ),
)


class ChecklistItemState(BaseModel):
    """Evaluated state for a single checklist stage."""

    id: str
    order: int
    title: str
    category: str
    weight: int
    kind: Literal["auto", "manual"]
    critical: bool
    status: ChecklistStatus
    earned_points: float
    note: str = ""


class BuyerScoreResult(BaseModel):
    """Unified 0-100 score, checklist breakdown, and buyer verdict."""

    score: int
    verdict: BuyerVerdict
    overall_severity: Severity
    checklist_complete: bool
    completed_count: int
    pending_count: int
    hard_stop_reasons: list[str] = Field(default_factory=list)
    items: list[ChecklistItemState] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)


def _severity_to_status(severity: Severity) -> ChecklistStatus:
    if severity in {Severity.PASS, Severity.INFO}:
        return "PASS"
    if severity == Severity.CAUTION:
        return "CAUTION"
    return "FAIL"


def _severity_multiplier(severity: Severity) -> float:
    return {
        Severity.PASS: 1.0,
        Severity.INFO: 0.95,
        Severity.CAUTION: 0.65,
        Severity.AVOID: 0.25,
        Severity.HARD_STOP: 0.0,
    }[severity]


def compute_buyer_score(
    *,
    region: RegionAssessment | None = None,
    battery: BatteryAssessment | None = None,
    panic: PanicAssessment | None = None,
    security: SecurityAssessment | None = None,
    wh_check: WhCheckResult | None = None,
    extra_findings: Sequence[Finding] = (),
    manual_statuses: Mapping[str, ChecklistStatus] | None = None,
) -> BuyerScoreResult:
    """Compute weighted 0-100 buyer score and BUY / NEGOTIATE / WALK_AWAY verdict."""
    manual_map: dict[str, ChecklistStatus] = (
        dict(manual_statuses) if manual_statuses is not None else {}
    )
    all_findings: list[Finding] = []
    for source_findings in (
        region.findings if region else (),
        battery.findings if battery else (),
        panic.findings if panic else (),
        security.findings if security else (),
        [wh_check.finding] if (wh_check and wh_check.finding) else (),
        extra_findings,
    ):
        all_findings.extend(source_findings)

    auto_assessments: dict[str, tuple[Severity, str] | None] = {
        "region_trcsl": (
            (
                region.overall_severity,
                f"Region {region.region_code or 'N/A'} / {region.a_number or 'N/A'}",
            )
            if region
            else None
        ),
        "battery_lab": None,
        "panic_logs": (
            (
                panic.overall_severity,
                f"Verdict: {panic.verdict_label} ({panic.panic_full_total} panics)",
            )
            if panic
            else None
        ),
        "laptop_security_scan": (
            (
                security.overall_severity,
                f"Profiles: {security.profile_count}, IOCs: {security.ioc_match_count}",
            )
            if security
            else None
        ),
    }

    if battery is not None:
        battery_sev = battery.overall_severity
        if wh_check is not None and wh_check.finding is not None:
            battery_sev = worst_severity((battery_sev, wh_check.finding.severity))
        auto_assessments["battery_lab"] = (
            battery_sev,
            (
                f"Real health: {battery.effective_real_health_pct or 'N/A'}%, "
                f"Cycles: {battery.cycle_count or 'N/A'}"
            ),
        )

    items: list[ChecklistItemState] = []
    earned_weight = 0.0
    evaluated_weight = 0.0
    completed_count = 0
    pending_count = 0
    hard_stop_reasons: list[str] = []

    for stage in CHECKLIST_STAGES:
        if stage.kind == "auto":
            auto_val = auto_assessments.get(stage.id)
            if auto_val is None:
                status: ChecklistStatus = "PENDING"
                earned = 0.0
                note = "Awaiting device scan."
                pending_count += 1
            else:
                sev, note = auto_val
                status = _severity_to_status(sev)
                earned = round(stage.weight * _severity_multiplier(sev), 2)
                evaluated_weight += stage.weight
                earned_weight += earned
                completed_count += 1
        else:
            status = manual_map.get(stage.id, "PENDING")
            if status == "PASS":
                earned = float(stage.weight)
                evaluated_weight += stage.weight
                earned_weight += earned
                completed_count += 1
                note = "Verified PASS by buyer."
            elif status == "CAUTION":
                earned = round(stage.weight * 0.6, 2)
                evaluated_weight += stage.weight
                earned_weight += earned
                completed_count += 1
                note = "Marked CAUTION during manual inspection."
            elif status == "FAIL":
                earned = 0.0
                evaluated_weight += stage.weight
                completed_count += 1
                note = "Failed manual inspection check."
                if stage.critical:
                    hard_stop_reasons.append(f"Critical manual check failed: {stage.title}")
            elif status == "NA":
                earned = 0.0
                completed_count += 1
                note = "Marked Not Applicable."
            else:
                earned = 0.0
                pending_count += 1
                note = stage.guidance

        items.append(
            ChecklistItemState(
                id=stage.id,
                order=stage.order,
                title=stage.title,
                category=stage.category,
                weight=stage.weight,
                kind=stage.kind,
                critical=stage.critical,
                status=status,
                earned_points=earned,
                note=note,
            )
        )

    score = int(round((earned_weight / evaluated_weight) * 100.0)) if evaluated_weight > 0 else 0

    for finding in all_findings:
        if finding.severity == Severity.HARD_STOP:
            hard_stop_reasons.append(finding.title)

    avoid_findings = [f for f in all_findings if f.severity == Severity.AVOID]
    caution_findings = [f for f in all_findings if f.severity == Severity.CAUTION]
    manual_fails = [item for item in items if item.kind == "manual" and item.status == "FAIL"]

    if hard_stop_reasons or score < 65 or len(avoid_findings) >= 2:
        verdict: BuyerVerdict = "WALK_AWAY"
        if not hard_stop_reasons and len(avoid_findings) >= 2:
            hard_stop_reasons.append(
                f"Multiple high-risk AVOID findings ({len(avoid_findings)} flagged)"
            )
    elif avoid_findings or caution_findings or manual_fails or score < 93:
        verdict = "NEGOTIATE"
    else:
        verdict = "BUY"

    overall_sev = worst_severity(f.severity for f in all_findings)
    if hard_stop_reasons:
        overall_sev = Severity.HARD_STOP
    elif verdict == "NEGOTIATE" and overall_sev in {Severity.PASS, Severity.INFO}:
        overall_sev = Severity.CAUTION

    return BuyerScoreResult(
        score=score,
        verdict=verdict,
        overall_severity=overall_sev,
        checklist_complete=pending_count == 0,
        completed_count=completed_count,
        pending_count=pending_count,
        hard_stop_reasons=hard_stop_reasons,
        items=items,
        findings=all_findings,
    )
