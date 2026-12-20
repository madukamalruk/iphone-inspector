"""Standalone HTML and print-ready PDF report generation."""

from iphone_inspector.reporting.html_report import (
    OPEN_SOURCE_CREDITS,
    InspectionReportBundle,
    export_html_report,
    render_html_report,
)

__all__ = [
    "OPEN_SOURCE_CREDITS",
    "InspectionReportBundle",
    "export_html_report",
    "render_html_report",
]
