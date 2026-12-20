"""Core read-only models, provider protocol, and built-in device providers."""

from iphone_inspector.core.mock_provider import MockDeviceProvider
from iphone_inspector.core.models import (
    SEVERITY_RANK,
    ConfigurationProfile,
    DeviceIdentity,
    DeviceSnapshot,
    Finding,
    MockScenarioInfo,
    RawBatteryTelemetry,
    RawCrashLog,
    RegionAssessment,
    Severity,
    worst_severity,
)
from iphone_inspector.core.provider import (
    FORBIDDEN_WRITE_VERBS,
    ReadOnlyDeviceProvider,
    assert_read_only_provider,
)
from iphone_inspector.core.usb_provider import (
    UsbDeviceProvider,
    check_windows_apple_usb_service,
)

__all__ = [
    "ConfigurationProfile",
    "DeviceIdentity",
    "DeviceSnapshot",
    "FORBIDDEN_WRITE_VERBS",
    "Finding",
    "MockDeviceProvider",
    "MockScenarioInfo",
    "RawBatteryTelemetry",
    "RawCrashLog",
    "ReadOnlyDeviceProvider",
    "RegionAssessment",
    "SEVERITY_RANK",
    "Severity",
    "UsbDeviceProvider",
    "assert_read_only_provider",
    "check_windows_apple_usb_service",
    "worst_severity",
]
