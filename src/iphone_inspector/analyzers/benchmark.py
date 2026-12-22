"""Realistic ~2-year used iPhone Optimum Benchmark comparator."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from iphone_inspector.analyzers.battery import BatteryAssessment
from iphone_inspector.analyzers.panic import PanicAssessment
from iphone_inspector.analyzers.region import RegionAssessment
from iphone_inspector.analyzers.security import SecurityAssessment
from iphone_inspector.core.models import DeviceSnapshot, Severity

BenchmarkStatus = Literal["OPTIMUM", "ACCEPTABLE", "BELOW", "AVOID", "UNKNOWN"]
RelativeVerdict = Literal["ABOVE_OPTIMUM", "MEETS_OPTIMUM", "BELOW_OPTIMUM", "AVOID"]

_OPTIMUM_SAFE_REGIONS: frozenset[str] = frozenset(
    {
        "X/A",
        "B/A",
        "ZD/A",
        "DN/A",
        "D/A",
        "F/A",
        "QL/A",
        "QN/A",
        "FD/A",
        "C/A",
        "VC/A",
        "MY/A",
        "TH/A",
        "VN/A",
        "TA/A",
        "HN/A",
        "PP/A",
        "ID/A",
        "J/A",
        "KH/A",
    }
)


class BenchmarkMetricCheck(BaseModel):
    """Comparison row between the 2-year optimum target and this inspected phone."""

    id: str
    label: str
    target_label: str
    actual_label: str
    status: BenchmarkStatus
    score_weight: int
    earned_weight: float
    note: str = ""


class OptimumBenchmarkResult(BaseModel):
    """Realistic 2-year used iPhone benchmark evaluation."""

    profile_name: str
    fit_pct: int
    relative_verdict: RelativeVerdict
    summary: str
    metrics: list[BenchmarkMetricCheck] = Field(default_factory=list)


def _earn(status: BenchmarkStatus, weight: int) -> float:
    if status == "OPTIMUM":
        return float(weight)
    if status == "ACCEPTABLE":
        return round(weight * 0.75, 2)
    if status == "BELOW":
        return round(weight * 0.30, 2)
    return 0.0


def evaluate_optimum_benchmark(
    *,
    snapshot: DeviceSnapshot,
    region: RegionAssessment,
    battery: BatteryAssessment | None,
    panic: PanicAssessment,
    security: SecurityAssessment,
    target_profile: Literal["any", "iphone16pro_256"] = "iphone16pro_256",
) -> OptimumBenchmarkResult:
    """Compare a plugged/scanned iPhone against a realistic ~2-year used optimum baseline."""
    metrics: list[BenchmarkMetricCheck] = []

    # 1. Region (weight 18) — AU/SG/NZ/UK/EU/JP/KR all OPTIMUM (green) for Sri Lanka use
    reg_code = (region.region_code or "").strip().upper()
    if region.region_tier == "AVOID" or reg_code in {"LL/A", "CH/A", "RU/A", "RM/A"}:
        reg_status: BenchmarkStatus = "AVOID"
        reg_note = "Restricted/high-scam region — avoid for Sri Lanka purchase."
    elif (
        region.region_tier in {"TIER_1_BEST", "TIER_2_ACCEPTABLE"}
        or reg_code in _OPTIMUM_SAFE_REGIONS
        or (reg_code == "ZA/A" and region.a_number not in {"A3294", "A3104"})
    ):
        reg_status = "OPTIMUM"
        if reg_code in {"J/A", "KH/A"}:
            reg_note = (
                "Approved for Sri Lanka (eSIM + nano-SIM; shutter mutes in "
                "Silent Mode with local SIM)."
            )
        elif reg_code == "ZA/A" and not region.a_number:
            reg_note = (
                "Singapore ZA/A region approved; verify A-number is "
                "A3293/A3292 (not A3294)."
            )
        else:
            reg_note = (
                "Approved international variant with full eSIM + nano-SIM & "
                "FaceTime support."
            )
    elif reg_code:
        reg_status = "ACCEPTABLE"
        reg_note = f"Verify {reg_code} SIM hardware & carrier lock in Settings -> About."
    else:
        reg_status = "UNKNOWN"
        reg_note = "Region suffix missing."

    metrics.append(
        BenchmarkMetricCheck(
            id="region",
            label="Region & SIM Spec",
            target_label="AU / SG / NZ / UK / EU / JP / KR",
            actual_label=f"{reg_code or 'N/A'} ({region.a_number or 'Unconfirmed'})",
            status=reg_status,
            score_weight=18,
            earned_weight=_earn(reg_status, 18),
            note=reg_note,
        )
    )

    # 2. Battery Real Health (weight 20) — realistic 2-year optimum >= 88% (85% floor)
    real_pct = battery.effective_real_health_pct if battery else None
    if real_pct is None:
        bat_status: BenchmarkStatus = "UNKNOWN"
        bat_actual = "Unavailable"
        bat_note = "Raw battery capacity telemetry unavailable."
    elif real_pct >= 93.0:
        bat_status = "OPTIMUM"
        bat_actual = f"{real_pct:.1f}% (Raw BMS)"
        bat_note = "Exceeds realistic 2-year wear expectation (>= 93%)."
    elif real_pct >= 88.0:
        bat_status = "OPTIMUM"
        bat_actual = f"{real_pct:.1f}% (Raw BMS)"
        bat_note = "Meets realistic 2-year optimum (>= 88%)."
    elif real_pct >= 85.0:
        bat_status = "ACCEPTABLE"
        bat_actual = f"{real_pct:.1f}% (Raw BMS)"
        bat_note = "Within 85–88% realistic 2-year acceptable floor."
    elif real_pct >= 80.0:
        bat_status = "BELOW"
        bat_actual = f"{real_pct:.1f}% (Raw BMS)"
        bat_note = "Below 85% optimum floor — factor replacement battery into price."
    else:
        bat_status = "AVOID"
        bat_actual = f"{real_pct:.1f}% (Raw BMS)"
        bat_note = "Below 80% service threshold — worn out pack."

    if (
        battery is not None
        and battery.settings_gap_pct is not None
        and battery.settings_gap_pct >= 10.0
    ):
        bat_status = "AVOID"
        bat_note = f"Settings vs Raw gap {battery.settings_gap_pct:+.1f} pp indicates BMS boost!"

    metrics.append(
        BenchmarkMetricCheck(
            id="battery_health",
            label="Battery Health (BMS)",
            target_label=">= 88% (85% SL floor)",
            actual_label=bat_actual,
            status=bat_status,
            score_weight=20,
            earned_weight=_earn(bat_status, 20),
            note=bat_note,
        )
    )

    # 3. Battery Cycle Wear (weight 12) — realistic 2-year usage <= 450 cycles (650 max acceptable)
    cycles = battery.cycle_count if battery else None
    if cycles is None:
        cyc_status: BenchmarkStatus = "UNKNOWN"
        cyc_actual = "Unavailable"
        cyc_note = "Cycle count unavailable."
    elif cycles <= 450:
        cyc_status = "OPTIMUM"
        cyc_actual = f"{cycles} cycles"
        cyc_note = "Healthy 2-year cycle wear (<= 450 cycles)."
    elif cycles <= 650:
        cyc_status = "ACCEPTABLE"
        cyc_actual = f"{cycles} cycles"
        cyc_note = "Moderate 2-year wear (451–650 cycles)."
    else:
        cyc_status = "BELOW"
        cyc_actual = f"{cycles} cycles"
        cyc_note = "Heavy cycle wear (> 650 cycles)."

    metrics.append(
        BenchmarkMetricCheck(
            id="cycles",
            label="Charge Cycle Wear",
            target_label="<= 450 cycles (<= 650 ok)",
            actual_label=cyc_actual,
            status=cyc_status,
            score_weight=12,
            earned_weight=_earn(cyc_status, 12),
            note=cyc_note,
        )
    )

    # 4. Internal Resistance / WeightedRa (weight 10)
    w_ra = battery.weighted_ra if battery else None
    if w_ra is None:
        ra_status: BenchmarkStatus = "UNKNOWN"
        ra_actual = "Unavailable"
        ra_note = "WeightedRa register not reported on this iOS/provider."
    elif w_ra <= 250:
        ra_status = "OPTIMUM"
        ra_actual = f"{w_ra} WeightedRa"
        ra_note = "Low cell internal impedance — strong peak power delivery."
    elif w_ra < 400:
        ra_status = "ACCEPTABLE"
        ra_actual = f"{w_ra} WeightedRa"
        ra_note = "Normal aged cell impedance (251–399)."
    else:
        ra_status = "BELOW"
        ra_actual = f"{w_ra} WeightedRa"
        ra_note = "High impedance (>= 400) — risk of voltage sag."

    metrics.append(
        BenchmarkMetricCheck(
            id="internal_resistance",
            label="Cell Impedance (WeightedRa)",
            target_label="<= 250 WeightedRa",
            actual_label=ra_actual,
            status=ra_status,
            score_weight=10,
            earned_weight=_earn(ra_status, 10),
            note=ra_note,
        )
    )

    # 5. Thermal History (weight 10) — lifetime max <= 45 C, live <= 38 C
    max_t = battery.lifetime_max_temp_c if battery else None
    live_t = battery.temperature_c if battery else None
    if max_t is None and live_t is None:
        th_status: BenchmarkStatus = "UNKNOWN"
        th_actual = "Unavailable"
        th_note = "Thermal registers unavailable."
    else:
        peak_seen = max_t if max_t is not None else live_t
        assert peak_seen is not None
        actual_parts: list[str] = []
        if max_t is not None:
            actual_parts.append(f"Max {max_t:.1f} °C")
        if live_t is not None:
            actual_parts.append(f"Live {live_t:.1f} °C")
        th_actual = " · ".join(actual_parts)
        if (max_t is None or max_t <= 45.0) and (live_t is None or live_t <= 38.0):
            th_status = "OPTIMUM"
            th_note = "Normal operating thermal history — no severe heat stress."
        elif (max_t is None or max_t <= 50.0) and (live_t is None or live_t <= 42.0):
            th_status = "ACCEPTABLE"
            th_note = "Slightly warm peak or live temperature."
        else:
            th_status = "BELOW"
            th_note = "High thermal exposure (> 50 °C peak or > 42 °C live)."

    metrics.append(
        BenchmarkMetricCheck(
            id="thermal_history",
            label="Thermal History",
            target_label="<= 45 °C peak · <= 38 °C live",
            actual_label=th_actual,
            status=th_status,
            score_weight=10,
            earned_weight=_earn(th_status, 10),
            note=th_note,
        )
    )

    # 6. Battery & Housing Integrity (weight 10) — 0 cell disconnects
    disc = battery.cell_disconnect_count if battery else None
    if disc is None:
        disc_status: BenchmarkStatus = "UNKNOWN"
        disc_actual = "Unavailable"
        disc_note = "Cell disconnect counter not exposed."
    elif disc == 0:
        disc_status = "OPTIMUM"
        disc_actual = "0 disconnects"
        disc_note = "Factory battery connector never unplugged."
    else:
        disc_status = "BELOW"
        disc_actual = f"{disc} disconnect(s)"
        disc_note = "Battery connector previously disconnected — verify seal & genuine part."

    metrics.append(
        BenchmarkMetricCheck(
            id="cell_disconnects",
            label="Internal Seal / Disconnects",
            target_label="0 disconnects",
            actual_label=disc_actual,
            status=disc_status,
            score_weight=10,
            earned_weight=_earn(disc_status, 10),
            note=disc_note,
        )
    )

    # 7. Storage & NAND Health (weight 10)
    nand_panics = sum(
        1
        for log in panic.parsed_logs
        if any(
            "nand" in sig.subsystem.lower() or "ans2" in sig.id.lower()
            for sig in log.matched_signatures
        )
    )
    tier_gb = region.storage_tier_gb
    target_storage = (
        "256 GB · 0 NAND panics"
        if target_profile == "iphone16pro_256"
        else "Standard tier · 0 NAND panics"
    )
    if nand_panics > 0:
        st_status: BenchmarkStatus = "AVOID"
        st_actual = f"{tier_gb or '?'} GB · {nand_panics} NAND panic(s)"
        st_note = "NAND/ANS2 storage fault recorded — severe hardware risk."
    elif any(f.code == "STORAGE_CAPACITY_UNUSUAL" for f in region.findings):
        st_status = "BELOW"
        st_actual = f"{tier_gb or '?'} GB (Unusual)"
        st_note = "Non-standard NAND tier detected."
    elif target_profile == "iphone16pro_256" and tier_gb is not None and tier_gb != 256:
        st_status = "BELOW"
        st_actual = f"{tier_gb} GB (Target: 256 GB)"
        st_note = f"Device is {tier_gb} GB rather than your target 256 GB spec."
    elif tier_gb is None:
        st_status = "UNKNOWN"
        st_actual = "Storage unknown · 0 NAND panics"
        st_note = "Disk capacity unavailable; zero NAND faults."
    else:
        free_gb = (
            f" ({snapshot.identity.total_data_available_bytes / 1e9:.1f} GB free)"
            if snapshot.identity.total_data_available_bytes
            else ""
        )
        st_status = "OPTIMUM"
        st_actual = f"{tier_gb} GB{free_gb} · 0 NAND panics"
        st_note = "Genuine storage tier with zero NAND/storage kernel errors."

    metrics.append(
        BenchmarkMetricCheck(
            id="storage_nand",
            label="Storage & NAND Health",
            target_label=target_storage,
            actual_label=st_actual,
            status=st_status,
            score_weight=10,
            earned_weight=_earn(st_status, 10),
            note=st_note,
        )
    )

    # 8. Kernel Stability & MDM Security (weight 10)
    if (
        security.is_supervised
        or security.mdm_count > 0
        or panic.overall_severity == Severity.HARD_STOP
    ):
        stab_status: BenchmarkStatus = "AVOID"
        stab_actual = f"{panic.panic_full_total} panics · MDM {security.mdm_count}"
        stab_note = "Critical kernel panic or MDM/supervision lock detected."
    elif (
        panic.panic_full_total == 0
        and security.root_ca_count == 0
        and security.vpn_dns_count == 0
    ):
        stab_status = "OPTIMUM"
        stab_actual = "0 panics · 0 MDM/VPN"
        stab_note = "Clean kernel logs and zero remote management or VPN profiles."
    else:
        stab_status = "ACCEPTABLE"
        stab_actual = (
            f"{panic.panic_full_total} panics · {security.vpn_dns_count} VPN/DNS"
        )
        stab_note = "Review non-critical log or VPN profile before buying."

    metrics.append(
        BenchmarkMetricCheck(
            id="stability_security",
            label="Stability & Security",
            target_label="0 panics · 0 MDM/VPN",
            actual_label=stab_actual,
            status=stab_status,
            score_weight=10,
            earned_weight=_earn(stab_status, 10),
            note=stab_note,
        )
    )

    evaluated_weight = sum(m.score_weight for m in metrics if m.status != "UNKNOWN")
    earned_total = sum(m.earned_weight for m in metrics if m.status != "UNKNOWN")
    fit_pct = round((earned_total / evaluated_weight) * 100) if evaluated_weight > 0 else 0

    has_avoid = any(m.status == "AVOID" for m in metrics)
    if has_avoid:
        relative_verdict: RelativeVerdict = "AVOID"
        summary = (
            "Fails one or more optimum hard criteria (avoid region, "
            "boosted/worn battery, MDM, or kernel panic)."
        )
    elif fit_pct >= 93 and real_pct is not None and real_pct >= 92.0:
        relative_verdict = "ABOVE_OPTIMUM"
        summary = (
            f"Exceeds typical ~2-year used baseline ({fit_pct}% benchmark fit — "
            "lower wear than expected)."
        )
    elif fit_pct >= 80:
        relative_verdict = "MEETS_OPTIMUM"
        summary = (
            f"Meets your ~2-year used optimum criteria ({fit_pct}% benchmark fit — "
            "safe candidate for physical checks)."
        )
    else:
        relative_verdict = "BELOW_OPTIMUM"
        summary = (
            f"Falls below ~2-year optimum baseline ({fit_pct}% fit — "
            "inspect flagged wear or negotiate)."
        )

    profile_name = (
        "2-Year Used iPhone 16 Pro 256GB Optimum"
        if target_profile == "iphone16pro_256"
        else "2-Year Used iPhone Optimum Baseline"
    )
    return OptimumBenchmarkResult(
        profile_name=profile_name,
        fit_pct=fit_pct,
        relative_verdict=relative_verdict,
        summary=summary,
        metrics=metrics,
    )
