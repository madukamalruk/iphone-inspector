"""Token-guarded FastAPI REST and 1 Hz SSE telemetry routes."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from iphone_inspector import APP_NAME, READ_ONLY_MODE, __version__
from iphone_inspector.analyzers.battery import (
    BATTERY_PRESETS,
    BatteryAssessment,
    WhCheckResult,
    analyze_battery,
    evaluate_wh_check,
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
)
from iphone_inspector.analyzers.scoring import (
    BuyerScoreResult,
    ChecklistStatus,
    compute_buyer_score,
)
from iphone_inspector.analyzers.security import SecurityAssessment, analyze_security
from iphone_inspector.core.mock_provider import MockDeviceProvider
from iphone_inspector.core.models import DeviceSnapshot, Finding
from iphone_inspector.core.provider import ReadOnlyDeviceProvider
from iphone_inspector.reporting.html_report import (
    OPEN_SOURCE_CREDITS,
    InspectionReportBundle,
    export_html_report,
    render_html_report,
)


class ScanRequest(BaseModel):
    """Request body for running a read-only USB or demo inspection scan."""

    mode: Literal["usb", "demo"] = "demo"
    scenario_id: str | None = "clean_au_a3293"
    udid: str | None = None
    settings_health_pct: float | None = Field(default=None, ge=1.0, le=100.0)
    documented_replacement: bool = False
    stix2_json: str | None = None


class ScanResponse(BaseModel):
    """Full inspection payload returned by POST /api/scan."""

    snapshot: DeviceSnapshot
    region: RegionAssessment
    battery: BatteryAssessment | None
    wh_check: WhCheckResult | None
    panic: PanicAssessment
    security: SecurityAssessment
    buyer_score: BuyerScoreResult
    imports: list[ImportedVerificationReport] = Field(default_factory=list)


class WhCheckRequest(BaseModel):
    """Request body for USB-C Power Meter watt-hour verification."""

    claimed_health_pct: float = Field(gt=0.0, le=120.0)
    measured_wh: float | None = Field(default=None, gt=0.0)
    product_type: str | None = None
    design_capacity_mah: int | None = Field(default=None, gt=0)
    start_soc_pct: float = Field(default=20.0, ge=0.0, lt=100.0)
    end_soc_pct: float = Field(default=80.0, gt=0.0, le=100.0)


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
    """Request body for generating and saving a dated HTML/print-PDF report."""

    notes: str = ""
    save_to_disk: bool = True


class ReportExportResponse(BaseModel):
    """Exported standalone report metadata and rendered HTML content."""

    filename: str
    saved_path: str | None = None
    generated_at: datetime
    html: str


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
        self.active_snapshot: DeviceSnapshot | None = None
        self.active_region: RegionAssessment | None = None
        self.active_battery: BatteryAssessment | None = None
        self.active_wh_check: WhCheckResult | None = None
        self.active_panic: PanicAssessment | None = None
        self.active_security: SecurityAssessment | None = None
        self.active_imports: list[ImportedVerificationReport] = []
        self.correlation_findings: list[Finding] = []
        self.manual_statuses: dict[str, ChecklistStatus] = {}
        self.active_score: BuyerScoreResult | None = None

    def _recompute_score(self) -> BuyerScoreResult:
        extra: list[Finding] = list(self.correlation_findings)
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

        region = evaluate_region_and_identity(snapshot.identity)
        battery = (
            analyze_battery(
                snapshot.battery,
                settings_health_pct=req.settings_health_pct,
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
        self.active_wh_check = None
        self.active_panic = panic
        self.active_security = security
        self.active_imports = []
        self.correlation_findings = []
        score = self._recompute_score()

        return ScanResponse(
            snapshot=snapshot,
            region=region,
            battery=battery,
            wh_check=None,
            panic=panic,
            security=security,
            buyer_score=score,
            imports=[],
        )

    def run_wh_check(self, req: WhCheckRequest) -> WhCheckResult:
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
        if self.active_snapshot is not None:
            self._recompute_score()
        return result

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
        return ImportResponse(
            report=report,
            correlation_findings=corr,
            buyer_score=score,
        )

    def update_checklist(self, req: ChecklistScoreRequest) -> BuyerScoreResult:
        self.manual_statuses.update(req.manual_statuses)
        return self._recompute_score()

    def export_report(self, req: ReportExportRequest) -> ReportExportResponse:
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
        bundle = InspectionReportBundle(
            generated_at=datetime.now(UTC),
            snapshot=self.active_snapshot,
            region=self.active_region,
            battery=self.active_battery,
            wh_check=self.active_wh_check,
            panic=self.active_panic,
            security=self.active_security,
            buyer_score=score,
            imports=list(self.active_imports),
            notes=req.notes,
        )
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


def _get_service(request: Request) -> InspectorService:
    return request.app.state.inspector_service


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
            tick = 0
            while max_events is None or tick < max_events:
                if await request.is_disconnected():
                    break
                try:
                    if mode == "usb":
                        if svc.usb_provider is None:
                            err_payload = json.dumps({"detail": "USB provider unavailable"})
                            yield f"event: error\ndata: {err_payload}\n\n"
                            break
                        telemetry = await svc.usb_provider.get_battery_telemetry(udid)
                    else:
                        telemetry = await svc.mock_provider.get_battery_telemetry(
                            scenario_id
                        )
                        if tick > 0:
                            # Apply subtle live oscillation in demo mode to simulate live draw.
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
                    payload = {
                        "tick": tick,
                        "captured_at": telemetry.captured_at.isoformat(),
                        "voltage_mv": telemetry.voltage_mv,
                        "instant_amperage_ma": telemetry.instant_amperage_ma,
                        "power_w": power_w,
                        "temperature_c": telemetry.temperature_c,
                        "state_of_charge_pct": telemetry.state_of_charge_pct,
                        "is_charging": telemetry.is_charging,
                    }
                    yield f"data: {json.dumps(payload)}\n\n"
                except Exception as exc:
                    yield f"event: error\ndata: {json.dumps({'detail': str(exc)})}\n\n"
                    break

                tick += 1
                if max_events is not None and tick >= max_events:
                    break
                await asyncio.sleep(interval_s)

        return StreamingResponse(
            event_generator(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-store",
                "X-Accel-Buffering": "no",
            },
        )

    @router.post("/battery/wh-check", response_model=WhCheckResult)
    async def wh_check(request: Request, body: WhCheckRequest) -> WhCheckResult:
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
