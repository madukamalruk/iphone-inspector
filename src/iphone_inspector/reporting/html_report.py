"""Standalone HTML and print-ready PDF report renderer and safe file exporter."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from importlib import resources
from pathlib import Path

from jinja2 import Environment, select_autoescape
from pydantic import BaseModel, Field

from iphone_inspector.analyzers.analytics_battery import AnalyticsBatteryAssessment
from iphone_inspector.analyzers.battery import BatteryAssessment, WhCheckResult
from iphone_inspector.analyzers.importers import ImportedVerificationReport
from iphone_inspector.analyzers.panic import PanicAssessment
from iphone_inspector.analyzers.region import RegionAssessment
from iphone_inspector.analyzers.scoring import BuyerScoreResult
from iphone_inspector.analyzers.security import SecurityAssessment
from iphone_inspector.core.models import DeviceSnapshot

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
