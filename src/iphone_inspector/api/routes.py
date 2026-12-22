"""Token-guarded FastAPI REST and 1 Hz SSE telemetry routes."""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from iphone_inspector import APP_NAME, READ_ONLY_MODE, __version__
from iphone_inspector.analyzers.analytics_battery import (
    AnalyticsBatteryAssessment,
    analyze_analytics_battery_logs,
)
from iphone_inspector.analyzers.battery import (
    BATTERY_PRESETS,
    BatteryAssessment,
    WhCheckResult,
    analyze_battery,
    detect_frozen_telemetry,
    evaluate_wh_check,
)
from iphone_inspector.analyzers.benchmark import (
    OptimumBenchmarkResult,
    evaluate_optimum_benchmark,
)
from iphone_inspector.analyzers.importers import (
    ImportedVerificationReport,
    correlate_import_with_snapshot,
    import_external_file,
)
from iphone_inspector.analyzers.panic import PanicAssessment, analyze_crash_logs
from iphone_inspector.analyzers.region import (
    RegionAssessment,
    evaluate_region_and_identity,
    normalize_a_number,
)
from iphone_inspector.analyzers.scoring import (
    BuyerScoreResult,
    ChecklistStatus,
    compute_buyer_score,
)
from iphone_inspector.analyzers.security import SecurityAssessment, analyze_security
from iphone_inspector.core.mock_provider import MockDeviceProvider
from iphone_inspector.core.models import (
    ChargeTestSummary,
    DeviceSnapshot,
    Finding,
    RawBatteryTelemetry,
)
from iphone_inspector.core.provider import ReadOnlyDeviceProvider
from iphone_inspector.core.usb_provider import check_windows_apple_usb_service
from iphone_inspector.reporting.html_report import (
    OPEN_SOURCE_CREDITS,
    InspectionReportBundle,
    build_json_audit_payload,
    export_html_report,
    export_json_report,
    export_whole_report,
    render_html_report,
)


class ScanRequest(BaseModel):
    """Request body for running a read-only USB or demo inspection scan."""

    mode: Literal["usb", "demo"] = "demo"
    scenario_id: str | None = "clean_au_a3293"
    udid: str | None = None
    settings_health_pct: float | None = Field(default=None, ge=1.0, le=100.0)
    documented_replacement: bool = False
    manual_a_number: str | None = Field(default=None, max_length=16)
    target_profile: Literal["any", "iphone16pro_256"] = "any"
    stix2_json: str | None = None


class ScanResponse(BaseModel):
    """Full inspection payload returned by POST /api/scan."""

    snapshot: DeviceSnapshot
    region: RegionAssessment
    battery: BatteryAssessment | None
    analytics_battery: AnalyticsBatteryAssessment
    wh_check: WhCheckResult | None
    panic: PanicAssessment
    security: SecurityAssessment
    buyer_score: BuyerScoreResult
    benchmark: OptimumBenchmarkResult | None = None
    imports: list[ImportedVerificationReport] = Field(default_factory=list)


class SessionComparisonEntry(BaseModel):
    """Compact summary of an inspected device stored in-memory for shop comparison."""

    id: str
    rank: int = 0
    scanned_at: datetime
    source_mode: Literal["usb", "demo", "import"]
    product_family: str
    a_number: str
    region_code: str
    region_tier: str = "CAUTION_VERIFY"
    storage_tier_gb: int | None = None
    serial_number: str
    serial_suffix: str
    real_battery_pct: float | None = None
    cycle_count: int | None = None
    cell_disconnect_count: int | None = None
    total_operating_hours: float | None = None
    weighted_ra: int | None = None
    lifetime_max_temp_c: float | None = None
    analytics_max_capacity_pct: float | None = None
    analytics_cycle_count: int | None = None
    benchmark_fit_pct: int | None = None
    panic_full_total: int = 0
    is_supervised: bool = False
    score: int
    verdict: str
    red_flags: list[str] = Field(default_factory=list)


@dataclass
class _SessionRecord:
    snapshot: DeviceSnapshot
    region: RegionAssessment
    battery: BatteryAssessment | None
    analytics_battery: AnalyticsBatteryAssessment
    wh_check: WhCheckResult | None
    panic: PanicAssessment
    security: SecurityAssessment
    imports: list[ImportedVerificationReport]
    correlation_findings: list[Finding]
    manual_statuses: dict[str, ChecklistStatus]
    score: BuyerScoreResult
    benchmark: OptimumBenchmarkResult | None
    target_profile: Literal["any", "iphone16pro_256"]


_VERDICT_ORDER: dict[str, int] = {"BUY": 0, "NEGOTIATE": 1, "WALK_AWAY": 2}
_TIER_ORDER: dict[str, int] = {
    "TIER_1_BEST": 0,
    "TIER_2_ACCEPTABLE": 1,
    "CAUTION_VERIFY": 2,
    "AVOID": 3,
}
_FLAG_SEVERITY_ORDER: dict[str, int] = {
    "HARD_STOP": 0,
    "AVOID": 1,
    "CAUTION": 2,
}


def _extract_red_flags(score_result: BuyerScoreResult) -> list[str]:
    flagged = [
        f
        for f in score_result.findings
        if str(f.severity) in _FLAG_SEVERITY_ORDER
    ]
    flagged.sort(key=lambda f: _FLAG_SEVERITY_ORDER[str(f.severity)])
    seen: list[str] = []
    for item in flagged:
        if item.title not in seen:
            seen.append(item.title)
        if len(seen) >= 4:
            break
    return seen


class WhCheckRequest(BaseModel):
    """Request body for USB-C Power Meter watt-hour verification."""

    claimed_health_pct: float = Field(gt=0.0, le=120.0)
    measured_wh: float | None = Field(default=None, gt=0.0)
    product_type: str | None = None
    design_capacity_mah: int | None = Field(default=None, gt=0)
    start_soc_pct: float = Field(default=20.0, ge=0.0, lt=100.0)
    end_soc_pct: float = Field(default=80.0, gt=0.0, le=100.0)


class WhCheckResponse(BaseModel):
    """USB-C watt-hour check result paired with updated buyer score."""

    wh_check: WhCheckResult
    buyer_score: BuyerScoreResult | None = None


class ManualANumberRequest(BaseModel):
    """Request body for manually confirming physical A-number on active scan."""

    a_number: str = Field(max_length=16)


class ImportRequest(BaseModel):
    """Request body for importing .ips, 3uTools, or iMazing artifacts."""

    filename: str = Field(min_length=1, max_length=255)
    content: str = Field(min_length=1)


class ImportResponse(BaseModel):
    """Parsed external report plus correlation findings against active device."""

    report: ImportedVerificationReport
    correlation_findings: list[Finding] = Field(default_factory=list)
    buyer_score: BuyerScoreResult | None = None


class ChecklistScoreRequest(BaseModel):
    """Request body for updating manual buyer checklist stages."""

    manual_statuses: dict[str, ChecklistStatus] = Field(default_factory=dict)


class ReportExportRequest(BaseModel):
    """Request body for generating and saving a dated HTML/print-PDF or JSON report."""

    notes: str = ""
    save_to_disk: bool = True
    charge_test: ChargeTestSummary | None = None


class ReportExportResponse(BaseModel):
    """Exported standalone report metadata and rendered HTML content."""

    filename: str
    saved_path: str | None = None
    generated_at: datetime
    html: str


class ReportJsonExportResponse(BaseModel):
    """Exported machine-readable AI audit JSON bundle."""

    filename: str
    saved_path: str | None = None
    generated_at: datetime
    json_text: str


class WholeReportExportResponse(BaseModel):
    """Exported paired Whole Session HTML + AI JSON bundle."""

    html_filename: str
    html_saved_path: str | None = None
    json_filename: str
    json_saved_path: str | None = None
    generated_at: datetime
    html: str
    json_text: str


class ReportOpenRequest(BaseModel):
    """Request body for opening or revealing a saved HTML report inside reports_dir."""

    saved_path: str = Field(min_length=1, max_length=512)
    action: Literal["open", "reveal"] = "open"


class InspectorService:
    """In-memory inspection session coordinator backed by read-only providers."""

    def __init__(
        self,
        *,
        mock_provider: MockDeviceProvider | None = None,
        usb_provider: ReadOnlyDeviceProvider | None = None,
        reports_dir: Path | None = None,
    ) -> None:
        self.mock_provider = mock_provider or MockDeviceProvider()
        self.usb_provider = usb_provider
        self.reports_dir = reports_dir or Path("reports")
        self._active_device_key: tuple[str, str | None, str, str] | None = None
        self.active_snapshot: DeviceSnapshot | None = None
        self.active_region: RegionAssessment | None = None
        self.active_battery: BatteryAssessment | None = None
        self.active_analytics_battery: AnalyticsBatteryAssessment | None = None
        self.active_wh_check: WhCheckResult | None = None
        self.active_panic: PanicAssessment | None = None
        self.active_security: SecurityAssessment | None = None
        self.active_imports: list[ImportedVerificationReport] = []
        self.correlation_findings: list[Finding] = []
        self.manual_statuses: dict[str, ChecklistStatus] = {}
        self.active_score: BuyerScoreResult | None = None
        self.active_benchmark: OptimumBenchmarkResult | None = None
        self.active_target_profile: Literal["any", "iphone16pro_256"] = "any"
        self.active_history_id: str | None = None
        self._session_seq: int = 0
        self.session_history: list[SessionComparisonEntry] = []
        self.session_records: dict[str, _SessionRecord] = {}

    def _recompute_score(self) -> BuyerScoreResult:
        extra: list[Finding] = list(self.correlation_findings)
        if self.active_analytics_battery is not None:
            extra.extend(self.active_analytics_battery.findings)
        for imp in self.active_imports:
            extra.extend(imp.findings)
        self.active_score = compute_buyer_score(
            region=self.active_region,
            battery=self.active_battery,
            panic=self.active_panic,
            security=self.active_security,
            wh_check=self.active_wh_check,
            extra_findings=extra,
            manual_statuses=self.manual_statuses,
        )
        return self.active_score

    def _build_entry_and_record(
        self, entry_id: str
    ) -> tuple[SessionComparisonEntry, _SessionRecord]:
        assert self.active_snapshot is not None
        assert self.active_region is not None
        assert self.active_analytics_battery is not None
        assert self.active_panic is not None
        assert self.active_security is not None
        assert self.active_score is not None

        serial = self.active_snapshot.identity.serial_number.strip()
        suffix = serial[-4:] if len(serial) >= 4 else serial
        entry = SessionComparisonEntry(
            id=entry_id,
            scanned_at=self.active_snapshot.captured_at,
            source_mode=self.active_snapshot.source_mode,
            product_family=self.active_region.product_family,
            a_number=self.active_region.a_number,
            region_code=self.active_region.region_code,
            region_tier=self.active_region.region_tier,
            storage_tier_gb=self.active_region.storage_tier_gb,
            serial_number=serial,
            serial_suffix=suffix,
            real_battery_pct=(
                self.active_battery.effective_real_health_pct
                if self.active_battery
                else None
            ),
            cycle_count=self.active_battery.cycle_count if self.active_battery else None,
            cell_disconnect_count=(
                self.active_battery.cell_disconnect_count
                if self.active_battery
                else None
            ),
            total_operating_hours=(
                self.active_battery.total_operating_hours
                if self.active_battery
                else None
            ),
            weighted_ra=self.active_battery.weighted_ra if self.active_battery else None,
            lifetime_max_temp_c=(
                self.active_battery.lifetime_max_temp_c if self.active_battery else None
            ),
            analytics_max_capacity_pct=(
                self.active_analytics_battery.latest.max_capacity_pct
                if self.active_analytics_battery.latest is not None
                else None
            ),
            analytics_cycle_count=(
                self.active_analytics_battery.latest.cycle_count
                if self.active_analytics_battery.latest is not None
                else None
            ),
            benchmark_fit_pct=(
                self.active_benchmark.fit_pct if self.active_benchmark else None
            ),
            panic_full_total=self.active_panic.panic_full_total,
            is_supervised=self.active_region.is_supervised,
            score=self.active_score.score,
            verdict=self.active_score.verdict,
            red_flags=_extract_red_flags(self.active_score),
        )
        record = _SessionRecord(
            snapshot=self.active_snapshot,
            region=self.active_region,
            battery=self.active_battery,
            analytics_battery=self.active_analytics_battery,
            wh_check=self.active_wh_check,
            panic=self.active_panic,
            security=self.active_security,
            imports=list(self.active_imports),
            correlation_findings=list(self.correlation_findings),
            manual_statuses=dict(self.manual_statuses),
            score=self.active_score,
            benchmark=self.active_benchmark,
            target_profile=self.active_target_profile,
        )
        return entry, record

    def _sync_latest_history(self) -> None:
        if (
            self.active_snapshot is None
            or self.active_region is None
            or self.active_analytics_battery is None
            or self.active_panic is None
            or self.active_security is None
            or self.active_score is None
        ):
            return
        target_id = self.active_history_id
        if target_id is None and self.session_history:
            target_id = self.session_history[-1].id
        if target_id is None:
            return
        for idx, existing in enumerate(self.session_history):
            if existing.id == target_id:
                updated_entry, updated_record = self._build_entry_and_record(target_id)
                self.session_history[idx] = updated_entry
                self.session_records[target_id] = updated_record
                break

    def _record_session_entry(self) -> None:
        if (
            self.active_snapshot is None
            or self.active_region is None
            or self.active_analytics_battery is None
            or self.active_panic is None
            or self.active_security is None
            or self.active_score is None
        ):
            return
        serial = self.active_snapshot.identity.serial_number.strip()
        existing_id: str | None = None
        remaining: list[SessionComparisonEntry] = []
        for existing in self.session_history:
            if (
                serial
                and existing.serial_number == serial
                and existing.source_mode == self.active_snapshot.source_mode
            ):
                existing_id = existing.id
            else:
                remaining.append(existing)

        if existing_id is None:
            self._session_seq += 1
            stamp = self.active_snapshot.captured_at.strftime("%H%M%S")
            entry_id = f"{self._session_seq}-{stamp}"
        else:
            entry_id = existing_id

        entry, record = self._build_entry_and_record(entry_id)
        remaining.append(entry)
        if len(remaining) > 50:
            evicted = remaining[:-50]
            for old in evicted:
                self.session_records.pop(old.id, None)
            remaining = remaining[-50:]

        self.session_history = remaining
        self.session_records[entry_id] = record
        self.active_history_id = entry_id

    def get_ranked_history(self) -> list[SessionComparisonEntry]:
        ordered = sorted(
            self.session_history,
            key=lambda e: (
                _VERDICT_ORDER.get(e.verdict, 9),
                -e.score,
                -(e.benchmark_fit_pct if e.benchmark_fit_pct is not None else -1),
                _TIER_ORDER.get(e.region_tier, 9),
                e.panic_full_total,
                -(e.real_battery_pct if e.real_battery_pct is not None else -1.0),
                e.cycle_count if e.cycle_count is not None else 99999,
                e.cell_disconnect_count if e.cell_disconnect_count is not None else 99,
                e.weighted_ra if e.weighted_ra is not None else 9999,
            ),
        )
        return [
            entry.model_copy(update={"rank": idx + 1})
            for idx, entry in enumerate(ordered)
        ]

    def load_history_entry(self, entry_id: str) -> ScanResponse:
        record = self.session_records.get(entry_id)
        if record is None:
            raise HTTPException(
                status_code=404,
                detail=f"Session history entry '{entry_id}' was not found.",
            )
        self.active_snapshot = record.snapshot
        self.active_region = record.region
        self.active_battery = record.battery
        self.active_analytics_battery = record.analytics_battery
        self.active_wh_check = record.wh_check
        self.active_panic = record.panic
        self.active_security = record.security
        self.active_imports = list(record.imports)
        self.correlation_findings = list(record.correlation_findings)
        self.manual_statuses = dict(record.manual_statuses)
        self.active_score = record.score
        self.active_benchmark = record.benchmark
        self.active_target_profile = record.target_profile
        self.active_history_id = entry_id
        self._active_device_key = (
            record.snapshot.source_mode,
            record.snapshot.scenario_id,
            record.snapshot.identity.udid,
            record.snapshot.identity.serial_number,
        )
        return self._build_scan_response()

    def _build_scan_response(self) -> ScanResponse:
        assert self.active_snapshot is not None
        assert self.active_region is not None
        assert self.active_analytics_battery is not None
        assert self.active_panic is not None
        assert self.active_security is not None
        assert self.active_score is not None
        return ScanResponse(
            snapshot=self.active_snapshot,
            region=self.active_region,
            battery=self.active_battery,
            analytics_battery=self.active_analytics_battery,
            wh_check=self.active_wh_check,
            panic=self.active_panic,
            security=self.active_security,
            buyer_score=self.active_score,
            benchmark=self.active_benchmark,
            imports=list(self.active_imports),
        )

    async def run_scan(self, req: ScanRequest) -> ScanResponse:
        if req.mode == "usb":
            if self.usb_provider is None:
                raise HTTPException(
                    status_code=503,
                    detail="USB device provider is not configured in this session.",
                )
            try:
                snapshot = await self.usb_provider.collect_snapshot(req.udid)
            except LookupError as exc:
                raise HTTPException(status_code=404, detail=str(exc)) from exc
            except Exception as exc:
                raise HTTPException(status_code=503, detail=str(exc)) from exc
        else:
            try:
                snapshot = await self.mock_provider.collect_snapshot(req.scenario_id)
            except KeyError as exc:
                raise HTTPException(status_code=404, detail=str(exc)) from exc

        next_device_key = (
            snapshot.source_mode,
            snapshot.scenario_id,
            snapshot.identity.udid,
            snapshot.identity.serial_number,
        )
        if self._active_device_key is not None and next_device_key != self._active_device_key:
            self.manual_statuses = {}
        self._active_device_key = next_device_key

        self.active_target_profile = req.target_profile
        region = evaluate_region_and_identity(
            snapshot.identity,
            manual_a_number=req.manual_a_number,
            target_profile=req.target_profile,
        )
        analytics_battery = analyze_analytics_battery_logs(
            snapshot.analytics_logs,
            live_battery=snapshot.battery,
            documented_replacement=req.documented_replacement,
        )
        analytics_pct = (
            analytics_battery.latest.max_capacity_pct
            if analytics_battery.latest is not None
            else None
        )
        battery = (
            analyze_battery(
                snapshot.battery,
                product_type=snapshot.identity.product_type,
                settings_health_pct=req.settings_health_pct,
                analytics_max_capacity_pct=analytics_pct,
                first_use_date=snapshot.identity.first_use_date,
                documented_replacement=req.documented_replacement,
            )
            if snapshot.battery is not None
            else None
        )
        panic = analyze_crash_logs(snapshot.crash_logs)
        try:
            security = analyze_security(
                snapshot.profiles,
                is_supervised=snapshot.identity.is_supervised,
                crash_logs=snapshot.crash_logs,
                stix2_json=req.stix2_json,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        self.active_snapshot = snapshot
        self.active_region = region
        self.active_battery = battery
        self.active_analytics_battery = analytics_battery
        self.active_wh_check = None
        self.active_panic = panic
        self.active_security = security
        self.active_imports = []
        self.correlation_findings = []
        self._recompute_score()
        self.active_benchmark = evaluate_optimum_benchmark(
            snapshot=snapshot,
            region=region,
            battery=battery,
            panic=panic,
            security=security,
            target_profile=req.target_profile,
        )
        self._record_session_entry()
        return self._build_scan_response()

    def confirm_a_number(self, req: ManualANumberRequest) -> ScanResponse:
        if self.active_snapshot is None:
            raise HTTPException(
                status_code=400,
                detail="Run a device scan before confirming an A-number.",
            )
        if req.a_number.strip() and not normalize_a_number(req.a_number):
            raise HTTPException(
                status_code=400,
                detail="A-number must match format A#### (e.g. A3293).",
            )
        self.active_region = evaluate_region_and_identity(
            self.active_snapshot.identity,
            manual_a_number=req.a_number,
            target_profile=self.active_target_profile,
        )
        self._recompute_score()
        if (
            self.active_panic is not None
            and self.active_security is not None
        ):
            self.active_benchmark = evaluate_optimum_benchmark(
                snapshot=self.active_snapshot,
                region=self.active_region,
                battery=self.active_battery,
                panic=self.active_panic,
                security=self.active_security,
                target_profile=self.active_target_profile,
            )
        self._sync_latest_history()
        return self._build_scan_response()

    def run_wh_check(self, req: WhCheckRequest) -> WhCheckResponse:
        product_type = req.product_type
        if product_type is None and self.active_snapshot is not None:
            product_type = self.active_snapshot.identity.product_type
        design_mah = req.design_capacity_mah
        if (
            design_mah is None
            and product_type not in BATTERY_PRESETS
            and self.active_snapshot is not None
            and self.active_snapshot.battery is not None
        ):
            design_mah = self.active_snapshot.battery.design_capacity_mah

        try:
            result = evaluate_wh_check(
                claimed_health_pct=req.claimed_health_pct,
                measured_wh=req.measured_wh,
                product_type=product_type,
                design_capacity_mah=design_mah,
                start_soc_pct=req.start_soc_pct,
                end_soc_pct=req.end_soc_pct,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        self.active_wh_check = result
        score = self._recompute_score() if self.active_snapshot is not None else None
        self._sync_latest_history()
        return WhCheckResponse(wh_check=result, buyer_score=score)

    def import_artifact(self, req: ImportRequest) -> ImportResponse:
        try:
            report = import_external_file(req.filename, req.content)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        self.active_imports.append(report)
        corr: list[Finding] = []
        if self.active_snapshot is not None:
            corr = correlate_import_with_snapshot(report, self.active_snapshot)
            self.correlation_findings.extend(corr)
        score = self._recompute_score() if self.active_snapshot is not None else None
        self._sync_latest_history()
        return ImportResponse(
            report=report,
            correlation_findings=corr,
            buyer_score=score,
        )

    def update_checklist(self, req: ChecklistScoreRequest) -> BuyerScoreResult:
        self.manual_statuses.update(req.manual_statuses)
        score = self._recompute_score()
        self._sync_latest_history()
        return score

    def _build_report_bundle(self, req: ReportExportRequest) -> InspectionReportBundle:
        if (
            self.active_snapshot is None
            or self.active_region is None
            or self.active_panic is None
            or self.active_security is None
        ):
            raise HTTPException(
                status_code=400,
                detail="Run a device scan before exporting an inspection report.",
            )
        score = self._recompute_score()
        return InspectionReportBundle(
            generated_at=datetime.now(UTC),
            snapshot=self.active_snapshot,
            region=self.active_region,
            battery=self.active_battery,
            analytics_battery=self.active_analytics_battery,
            wh_check=self.active_wh_check,
            charge_test=req.charge_test,
            benchmark=self.active_benchmark,
            panic=self.active_panic,
            security=self.active_security,
            buyer_score=score,
            imports=list(self.active_imports),
            notes=req.notes,
        )

    def export_report(self, req: ReportExportRequest) -> ReportExportResponse:
        bundle = self._build_report_bundle(req)
        html = render_html_report(bundle)
        saved_path_str: str | None = None
        if req.save_to_disk:
            saved_path = export_html_report(bundle, output_dir=self.reports_dir)
            saved_path_str = str(saved_path)
            filename = saved_path.name
        else:
            filename = f"inspection-{bundle.generated_at.strftime('%Y%m%d-%H%M%S')}.html"
        return ReportExportResponse(
            filename=filename,
            saved_path=saved_path_str,
            generated_at=bundle.generated_at,
            html=html,
        )

    def export_json_report(self, req: ReportExportRequest) -> ReportJsonExportResponse:
        bundle = self._build_report_bundle(req)
        payload = build_json_audit_payload(
            bundle,
            app_name=APP_NAME,
            version=__version__,
            correlation_findings=list(self.correlation_findings),
            session_comparison=self.get_ranked_history(),
        )
        saved_path_str: str | None = None
        if req.save_to_disk:
            saved_path, json_text = export_json_report(
                payload, bundle, output_dir=self.reports_dir
            )
            saved_path_str = str(saved_path)
            filename = saved_path.name
        else:
            json_text = json.dumps(payload, indent=2, ensure_ascii=False)
            filename = f"inspection-{bundle.generated_at.strftime('%Y%m%d-%H%M%S')}.json"
        return ReportJsonExportResponse(
            filename=filename,
            saved_path=saved_path_str,
            generated_at=bundle.generated_at,
            json_text=json_text,
        )

    def export_whole_report(
        self, req: ReportExportRequest
    ) -> WholeReportExportResponse:
        bundle = self._build_report_bundle(req)
        result = export_whole_report(
            bundle,
            app_name=APP_NAME,
            version=__version__,
            correlation_findings=list(self.correlation_findings),
            session_comparison=self.get_ranked_history(),
            output_dir=self.reports_dir,
            save_to_disk=req.save_to_disk,
        )
        return WholeReportExportResponse(**result)

    def open_saved_report(self, req: ReportOpenRequest) -> dict[str, str]:
        base_dir = self.reports_dir.resolve()
        target = Path(req.saved_path).resolve()
        if not target.is_relative_to(base_dir) or target.suffix.lower() not in {
            ".html",
            ".json",
        }:
            raise HTTPException(
                status_code=403,
                detail="Access restricted to HTML/JSON report files inside the reports directory.",
            )
        if not target.is_file():
            raise HTTPException(status_code=404, detail="Saved report file not found.")

        if sys.platform == "win32":
            if req.action == "reveal":
                subprocess.Popen(["explorer", f"/select,{target}"])
            else:
                startfile = getattr(os, "startfile", None)
                if callable(startfile):
                    startfile(str(target))
        return {"status": "ok", "action": req.action, "path": str(target)}


def _get_service(request: Request) -> InspectorService:
    return request.app.state.inspector_service


def _format_telemetry_event(
    tick: int,
    telemetry: RawBatteryTelemetry,
    window: list[RawBatteryTelemetry],
    *,
    min_samples: int = 20,
) -> dict[str, Any]:
    window.append(telemetry)
    if len(window) > 25:
        del window[:-25]

    frozen = detect_frozen_telemetry(window, min_samples=min_samples)
    power_w = (
        round(
            (telemetry.voltage_mv / 1000.0)
            * (telemetry.instant_amperage_ma / 1000.0),
            2,
        )
        if telemetry.voltage_mv is not None
        and telemetry.instant_amperage_ma is not None
        else None
    )
    return {
        "tick": tick,
        "captured_at": telemetry.captured_at.isoformat(),
        "voltage_mv": telemetry.voltage_mv,
        "instant_amperage_ma": telemetry.instant_amperage_ma,
        "power_w": power_w,
        "temperature_c": telemetry.temperature_c,
        "state_of_charge_pct": telemetry.state_of_charge_pct,
        "apple_raw_current_capacity_mah": telemetry.apple_raw_current_capacity_mah,
        "nominal_charge_capacity_mah": telemetry.nominal_charge_capacity_mah,
        "design_capacity_mah": telemetry.design_capacity_mah,
        "is_charging": telemetry.is_charging,
        "external_connected": telemetry.external_connected,
        "frozen_warning": frozen.model_dump() if frozen is not None else None,
    }


def build_api_router() -> APIRouter:
    """Create the /api router with all read-only diagnostic endpoints."""
    router = APIRouter(prefix="/api")

    @router.get("/health")
    async def health(request: Request) -> dict[str, Any]:
        svc = _get_service(request)
        return {
            "app": APP_NAME,
            "version": __version__,
            "read_only": READ_ONLY_MODE,
            "usb_available": svc.usb_provider is not None,
            "usb_service": check_windows_apple_usb_service(),
        }

    @router.get("/scenarios")
    async def list_scenarios(request: Request) -> dict[str, Any]:
        svc = _get_service(request)
        presets = {
            key: {
                "product_type": preset.product_type,
                "marketing_name": preset.marketing_name,
                "design_capacity_mah": preset.design_capacity_mah,
                "nominal_voltage_v": preset.nominal_voltage_v,
            }
            for key, preset in BATTERY_PRESETS.items()
        }
        return {
            "scenarios": [s.model_dump() for s in svc.mock_provider.list_scenarios()],
            "battery_presets": presets,
        }

    @router.post("/scan", response_model=ScanResponse)
    async def scan_device(request: Request, body: ScanRequest) -> ScanResponse:
        svc = _get_service(request)
        return await svc.run_scan(body)

    @router.post("/region/a-number", response_model=ScanResponse)
    async def confirm_a_number(
        request: Request, body: ManualANumberRequest
    ) -> ScanResponse:
        svc = _get_service(request)
        return svc.confirm_a_number(body)

    @router.get("/telemetry/stream")
    async def stream_telemetry(
        request: Request,
        mode: Literal["usb", "demo"] = Query(default="demo"),
        scenario_id: str | None = Query(default="clean_au_a3293"),
        udid: str | None = Query(default=None),
        interval_s: float = Query(default=1.0, ge=0.02, le=5.0),
        max_events: int | None = Query(default=None, ge=1, le=3600),
    ) -> StreamingResponse:
        svc = _get_service(request)

        async def event_generator() -> AsyncIterator[str]:
            window: list[RawBatteryTelemetry] = []
            tick = 0
            try:
                if mode == "usb":
                    if svc.usb_provider is None:
                        err_payload = json.dumps({"detail": "USB provider unavailable"})
                        yield f"event: error\ndata: {err_payload}\n\n"
                        return
                    stream_fn: Any = getattr(
                        svc.usb_provider, "stream_battery_telemetry", None
                    )
                    if stream_fn is not None:
                        stream_iter: AsyncIterator[RawBatteryTelemetry] = stream_fn(
                            udid, interval_s=interval_s, max_events=max_events
                        )
                        async for telemetry in stream_iter:
                            if await request.is_disconnected():
                                break
                            payload = _format_telemetry_event(tick, telemetry, window)
                            yield f"data: {json.dumps(payload)}\n\n"
                            tick += 1
                    else:
                        while max_events is None or tick < max_events:
                            if await request.is_disconnected():
                                break
                            telemetry = await svc.usb_provider.get_battery_telemetry(udid)
                            payload = _format_telemetry_event(tick, telemetry, window)
                            yield f"data: {json.dumps(payload)}\n\n"
                            tick += 1
                            if max_events is not None and tick >= max_events:
                                break
                            await asyncio.sleep(interval_s)
                    return

                while max_events is None or tick < max_events:
                    if await request.is_disconnected():
                        break
                    telemetry = await svc.mock_provider.get_battery_telemetry(
                        scenario_id
                    )
                    if tick > 0:
                        delta_ma = (tick % 3 - 1) * 15
                        delta_mv = (tick % 2) * 4
                        base_ma = telemetry.instant_amperage_ma or 0
                        base_mv = telemetry.voltage_mv or 4000
                        telemetry = telemetry.model_copy(
                            update={
                                "instant_amperage_ma": base_ma + delta_ma,
                                "voltage_mv": base_mv + delta_mv,
                                "captured_at": datetime.now(UTC),
                            }
                        )
                    payload = _format_telemetry_event(tick, telemetry, window)
                    yield f"data: {json.dumps(payload)}\n\n"
                    tick += 1
                    if max_events is not None and tick >= max_events:
                        break
                    await asyncio.sleep(interval_s)
            except Exception as exc:
                yield f"event: error\ndata: {json.dumps({'detail': str(exc)})}\n\n"

        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-store",
                "X-Accel-Buffering": "no",
            },
        )

    @router.post("/battery/wh-check", response_model=WhCheckResponse)
    async def wh_check(request: Request, body: WhCheckRequest) -> WhCheckResponse:
        svc = _get_service(request)
        return svc.run_wh_check(body)

    @router.post("/import", response_model=ImportResponse)
    async def import_file(request: Request, body: ImportRequest) -> ImportResponse:
        svc = _get_service(request)
        return svc.import_artifact(body)

    @router.post("/checklist/score", response_model=BuyerScoreResult)
    async def checklist_score(
        request: Request, body: ChecklistScoreRequest
    ) -> BuyerScoreResult:
        svc = _get_service(request)
        return svc.update_checklist(body)

    @router.post("/report/export", response_model=ReportExportResponse)
    async def export_report(
        request: Request, body: ReportExportRequest
    ) -> ReportExportResponse:
        svc = _get_service(request)
        return svc.export_report(body)

    @router.post("/report/export-json", response_model=ReportJsonExportResponse)
    async def export_json(
        request: Request, body: ReportExportRequest
    ) -> ReportJsonExportResponse:
        svc = _get_service(request)
        return svc.export_json_report(body)

    @router.post("/report/export-whole", response_model=WholeReportExportResponse)
    async def export_whole(
        request: Request, body: ReportExportRequest
    ) -> WholeReportExportResponse:
        svc = _get_service(request)
        return svc.export_whole_report(body)

    @router.post("/report/open")
    async def open_report(
        request: Request, body: ReportOpenRequest
    ) -> dict[str, str]:
        svc = _get_service(request)
        return svc.open_saved_report(body)

    @router.get("/history")
    async def get_history(request: Request) -> dict[str, Any]:
        svc = _get_service(request)
        return {"entries": [entry.model_dump() for entry in svc.get_ranked_history()]}

    @router.post("/history/{entry_id}/load", response_model=ScanResponse)
    async def load_history(request: Request, entry_id: str) -> ScanResponse:
        svc = _get_service(request)
        return svc.load_history_entry(entry_id)

    @router.delete("/history")
    async def clear_history(request: Request) -> dict[str, Any]:
        svc = _get_service(request)
        svc.session_history.clear()
        svc.session_records.clear()
        svc.active_history_id = None
        return {"entries": []}

    @router.get("/credits")
    async def credits() -> dict[str, Any]:
        return {
            "app": APP_NAME,
            "version": __version__,
            "clean_room_notice": (
                "Built strictly on open-source libraries and public diagnostic references. "
                "Zero source code or binaries copied from closed-source tools."
            ),
            "libraries": OPEN_SOURCE_CREDITS,
        }

    return router
