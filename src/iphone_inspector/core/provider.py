"""Strictly read-only device provider protocol and safety assertions."""

from __future__ import annotations

import inspect
from typing import Literal, Protocol, runtime_checkable

from iphone_inspector.core.models import (
    ConfigurationProfile,
    DeviceIdentity,
    DeviceSnapshot,
    RawBatteryTelemetry,
    RawCrashLog,
)

FORBIDDEN_WRITE_VERBS: tuple[str, ...] = (
    "erase",
    "delete",
    "remove",
    "clear",
    "flash",
    "restore",
    "write",
    "set_",
    "modify",
    "reset",
    "bypass",
    "jailbreak",
    "nvram",
    "install",
    "uninstall",
)


@runtime_checkable
class ReadOnlyDeviceProvider(Protocol):
    """Read-only abstraction over USB, mock, and imported iPhone telemetry sources."""

    @property
    def provider_name(self) -> str: ...

    @property
    def source_mode(self) -> Literal["usb", "demo", "import"]: ...

    async def list_devices(self) -> list[str]: ...

    async def get_identity(self, udid: str | None = None) -> DeviceIdentity: ...

    async def get_battery_telemetry(self, udid: str | None = None) -> RawBatteryTelemetry: ...

    async def pull_crash_logs(self, udid: str | None = None) -> list[RawCrashLog]: ...

    async def get_profiles(self, udid: str | None = None) -> list[ConfigurationProfile]: ...

    async def collect_snapshot(self, udid: str | None = None) -> DeviceSnapshot: ...


def assert_read_only_provider(provider_cls: type[object]) -> None:
    """Verify a provider class exposes zero write/delete/flash methods or erase flags."""
    for attr_name in dir(provider_cls):
        if attr_name.startswith("_"):
            continue
        attr_value = getattr(provider_cls, attr_name, None)
        if not callable(attr_value):
            continue
        lowered = attr_name.lower()
        for verb in FORBIDDEN_WRITE_VERBS:
            if verb in lowered:
                raise AssertionError(
                    f"Provider {provider_cls.__name__} exposes forbidden method '{attr_name}'"
                )

    pull_fn = getattr(provider_cls, "pull_crash_logs", None)
    if callable(pull_fn):
        params = inspect.signature(pull_fn).parameters
        if "erase" in params:
            raise AssertionError(
                f"Provider {provider_cls.__name__}.pull_crash_logs must not accept 'erase'"
            )
