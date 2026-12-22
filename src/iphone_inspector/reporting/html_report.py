"""Standalone HTML and print-ready PDF report renderer and safe file exporter."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from importlib import resources
from pathlib import Path
from typing import Any

from jinja2 import Environment, select_autoescape
from pydantic import BaseModel, Field

from iphone_inspector.analyzers.analytics_battery import AnalyticsBatteryAssessment
from iphone_inspector.analyzers.battery import BatteryAssessment, WhCheckResult
from iphone_inspector.analyzers.benchmark import OptimumBenchmarkResult
from iphone_inspector.analyzers.importers import ImportedVerificationReport
from iphone_inspector.analyzers.panic import PanicAssessment
from iphone_inspector.analyzers.region import RegionAssessment
from iphone_inspector.analyzers.scoring import BuyerScoreResult
from iphone_inspector.analyzers.security import SecurityAssessment
from iphone_inspector.core.models import ChargeTestSummary, DeviceSnapshot

OPEN_SOURCE_CREDITS: list[dict[str, str]] = [
    {
        "name": "pymobiledevice3",
        "license": "GPL-3.0",
        "role": "Read-only USB lockdown, diagnostics, crash report pull, and profile audit",
        "url": "https://github.com/doronz88/pymobiledevice3",
    },
    {
        "name": "FastAPI",
        "license": "MIT",
        "role": "Loopback HTTP API and SSE telemetry server",
        "url": "https://github.com/fastapi/fastapi",
    },
    {
        "name": "Uvicorn",
        "license": "BSD-3-Clause",
        "role": "ASGI loopback server",
        "url": "https://github.com/encode/uvicorn",
    },
    {
        "name": "Pydantic",
        "license": "MIT",
        "role": "Typed diagnostic data validation",
        "url": "https://github.com/pydantic/pydantic",
    },
    {
        "name": "Jinja2",
        "license": "BSD-3-Clause",
        "role": "Self-contained HTML / print-PDF report rendering",
        "url": "https://github.com/pallets/jinja",
    },
    {
        "name": "pywebview",
        "license": "BSD-3-Clause",
        "role": "Windows WebView2 desktop shell",
        "url": "https://github.com/r0x0r/pywebview",
    },
    {
        "name": "React / TypeScript / Vite",
        "license": "MIT / Apache-2.0",
        "role": "Interactive diagnostic frontend",
        "url": "https://vite.dev/",
    },
    {
        "name": "iFixit Wiki & Public Apple References",
        "license": "Public Reference",
        "role": "Hardware kernel panic signature patterns",
        "url": "https://www.ifixit.com/Wiki/iPhone_Kernel_Panics",
    },
]

_SAFE_TOKEN_PATTERN = re.compile(r"[^A-Za-z0-9_-]+")


class InspectionReportBundle(BaseModel):
    """Complete inspection payload rendered into a standalone HTML report."""

    generated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    snapshot: DeviceSnapshot
    region: RegionAssessment
    battery: BatteryAssessment | None = None
    analytics_battery: AnalyticsBatteryAssessment | None = None
    wh_check: WhCheckResult | None = None
    charge_test: ChargeTestSummary | None = None
    benchmark: OptimumBenchmarkResult | None = None
    panic: PanicAssessment
    security: SecurityAssessment
    buyer_score: BuyerScoreResult
    imports: list[ImportedVerificationReport] = Field(default_factory=list)
    notes: str = ""


def _get_jinja_env() -> Environment:
    return Environment(autoescape=select_autoescape(enabled_extensions=("html", "j2", "xml")))


def render_html_report(bundle: InspectionReportBundle) -> str:
    """Render a self-contained HTML5 / @media print report with strict XSS escaping."""
    template_text = (
        resources.files("iphone_inspector.reporting.templates")
        .joinpath("report.html.j2")
        .read_text(encoding="utf-8")
    )
    env = _get_jinja_env()
    template = env.from_string(template_text)
    return template.render(bundle=bundle, credits=OPEN_SOURCE_CREDITS)


def _sanitize_slug(raw: str, fallback: str) -> str:
    cleaned = _SAFE_TOKEN_PATTERN.sub("-", raw.strip()).strip("-")
    return cleaned[:40] if cleaned else fallback


def export_html_report(
    bundle: InspectionReportBundle,
    output_dir: Path | str = Path("reports"),
) -> Path:
    """Write a dated HTML report inside output_dir with path-traversal protection."""
    base_dir = Path(output_dir).resolve()
    base_dir.mkdir(parents=True, exist_ok=True)

    timestamp_slug = bundle.generated_at.astimezone(UTC).strftime("%Y%m%d-%H%M%S")
    model_slug = _sanitize_slug(
        bundle.region.product_family or bundle.snapshot.identity.product_type, "iphone"
    )
    serial_slug = _sanitize_slug(bundle.snapshot.identity.serial_number, "unknown")
    filename = f"inspection-{timestamp_slug}-{model_slug}-{serial_slug}.html"

    target_path = (base_dir / filename).resolve()
    if not target_path.is_relative_to(base_dir):
        raise ValueError("Resolved report path escapes output directory")

    html = render_html_report(bundle)
    target_path.write_text(html, encoding="utf-8")
    return target_path


def _report_filename_parts(bundle: InspectionReportBundle) -> tuple[str, str, str]:
    timestamp_slug = bundle.generated_at.astimezone(UTC).strftime("%Y%m%d-%H%M%S")
    model_slug = _sanitize_slug(
        bundle.region.product_family or bundle.snapshot.identity.product_type, "iphone"
    )
    serial_slug = _sanitize_slug(bundle.snapshot.identity.serial_number, "unknown")
    return timestamp_slug, model_slug, serial_slug


def build_json_audit_payload(
    bundle: InspectionReportBundle,
    *,
    app_name: str,
    version: str,
    correlation_findings: list[Any] | None = None,
    session_comparison: list[Any] | None = None,
) -> dict[str, Any]:
    """Build a complete AI-agent-ready JSON audit dictionary for the inspected device."""
    snapshot_dict = bundle.snapshot.model_dump(mode="json")
    # Drop raw plist binary dump repetition while keeping full normalized fields & raw keys list
    if isinstance(snapshot_dict.get("battery"), dict):
        raw_src = snapshot_dict["battery"].pop("raw_source", None)
        if isinstance(raw_src, dict):
            snapshot_dict["battery"]["raw_source_keys"] = sorted(raw_src.keys())

    return {
        "schema_version": "1.5",
        "app": app_name,
        "version": version,
        "read_only": True,
        "generated_at": bundle.generated_at.isoformat(),
        "notes": bundle.notes,
        "source_mode": bundle.snapshot.source_mode,
        "device_identity": snapshot_dict.get("identity"),
        "region_assessment": bundle.region.model_dump(mode="json"),
        "battery_telemetry": snapshot_dict.get("battery"),
        "battery_assessment": (
            bundle.battery.model_dump(mode="json") if bundle.battery is not None else None
        ),
        "analytics_battery": (
            bundle.analytics_battery.model_dump(mode="json")
            if bundle.analytics_battery is not None
            else None
        ),
        "wh_check": (
            bundle.wh_check.model_dump(mode="json") if bundle.wh_check is not None else None
        ),
        "benchmark": (
            bundle.benchmark.model_dump(mode="json")
            if bundle.benchmark is not None
            else None
        ),
        "charge_test": (
            bundle.charge_test.model_dump(mode="json")
            if bundle.charge_test is not None
            else None
        ),
        "panic_assessment": bundle.panic.model_dump(mode="json"),
        "security_assessment": bundle.security.model_dump(mode="json"),
        "imports": [imp.model_dump(mode="json") for imp in bundle.imports],
        "correlation_findings": [
            f.model_dump(mode="json") if hasattr(f, "model_dump") else f
            for f in (correlation_findings or [])
        ],
        "buyer_score": bundle.buyer_score.model_dump(mode="json"),
        "session_comparison": [
            e.model_dump(mode="json") if hasattr(e, "model_dump") else e
            for e in (session_comparison or [])
        ],
        "warnings": list(bundle.snapshot.warnings),
    }


def export_json_report(
    payload: dict[str, Any],
    bundle: InspectionReportBundle,
    output_dir: Path | str = Path("reports"),
) -> tuple[Path, str]:
    """Write a dated AI-ready JSON audit report inside output_dir safely."""
    base_dir = Path(output_dir).resolve()
    base_dir.mkdir(parents=True, exist_ok=True)
    timestamp_slug, model_slug, serial_slug = _report_filename_parts(bundle)
    filename = f"inspection-{timestamp_slug}-{model_slug}-{serial_slug}.json"
    target_path = (base_dir / filename).resolve()
    if not target_path.is_relative_to(base_dir):
        raise ValueError("Resolved report path escapes output directory")
    json_text = json.dumps(payload, indent=2, ensure_ascii=False)
    target_path.write_text(json_text, encoding="utf-8")
    return target_path, json_text


AI_CROSS_AUDIT_PROMPT = (
    "Audit this complete iPhone Inspector Whole Session Report together with any attached "
    "3uTools, iMazing, or iOS Settings/Analytics screenshots. Cross-check: "
    "(1) Do Serial, Model, Region, Storage, Battery Health %, Cycle Count, Operating Hours, and "
    "WeightedRa agree across USB lockdown, Analytics-*.ips, 3uTools, and iMazing (flag any "
    "single-tool spoofing where 3uTools passes while USB BMS or Analytics shows resets/gaps)? "
    "(2) Does the #1 shortlisted phone meet ~2-year used optimum criteria with zero kernel panics, "
    "cell disconnects, or cut-SIM/region traps? "
    "(3) Give a clear BUY / NEGOTIATE / WALK AWAY verdict."
)


def render_whole_html_report(
    bundle: InspectionReportBundle,
    *,
    session_comparison: list[Any] | None = None,
) -> str:
    """Render unified Whole Session HTML report for AI & buyer cross-verification."""
    template_text = (
        resources.files("iphone_inspector.reporting.templates")
        .joinpath("whole_report.html.j2")
        .read_text(encoding="utf-8")
    )
    env = _get_jinja_env()
    template = env.from_string(template_text)
    return template.render(
        bundle=bundle,
        session_comparison=session_comparison or [],
        ai_prompt=AI_CROSS_AUDIT_PROMPT,
    )


def export_whole_report(
    bundle: InspectionReportBundle,
    *,
    app_name: str,
    version: str,
    correlation_findings: list[Any] | None = None,
    session_comparison: list[Any] | None = None,
    output_dir: Path | str = Path("reports"),
    save_to_disk: bool = True,
) -> dict[str, Any]:
    """Generate and optionally save paired Whole Session HTML and AI JSON files."""
    payload = build_json_audit_payload(
        bundle,
        app_name=app_name,
        version=version,
        correlation_findings=correlation_findings,
        session_comparison=session_comparison,
    )
    payload["ai_audit_prompt"] = AI_CROSS_AUDIT_PROMPT
    html = render_whole_html_report(bundle, session_comparison=session_comparison)
    json_text = json.dumps(payload, indent=2, ensure_ascii=False)

    timestamp_slug, model_slug, serial_slug = _report_filename_parts(bundle)
    html_filename = f"whole-inspection-{timestamp_slug}-{model_slug}-{serial_slug}.html"
    json_filename = f"whole-inspection-{timestamp_slug}-{model_slug}-{serial_slug}.json"
    html_saved_path: str | None = None
    json_saved_path: str | None = None

    if save_to_disk:
        base_dir = Path(output_dir).resolve()
        base_dir.mkdir(parents=True, exist_ok=True)
        html_path = (base_dir / html_filename).resolve()
        json_path = (base_dir / json_filename).resolve()
        if not html_path.is_relative_to(base_dir) or not json_path.is_relative_to(base_dir):
            raise ValueError("Resolved whole-report path escapes output directory")
        html_path.write_text(html, encoding="utf-8")
        json_path.write_text(json_text, encoding="utf-8")
        html_saved_path = str(html_path)
        json_saved_path = str(json_path)

    return {
        "html_filename": html_filename,
        "html_saved_path": html_saved_path,
        "json_filename": json_filename,
        "json_saved_path": json_saved_path,
        "generated_at": bundle.generated_at,
        "html": html,
        "json_text": json_text,
    }
