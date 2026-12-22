"""Strictly read-only async USB provider backed by pymobiledevice3."""

from __future__ import annotations

import asyncio
import inspect
import re
import sys
import tempfile
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from contextlib import AbstractAsyncContextManager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from iphone_inspector.core.models import (
    ConfigurationProfile,
    DeviceIdentity,
    DeviceSnapshot,
    RawBatteryTelemetry,
    RawCrashLog,
)

MAX_PULLED_LOG_BYTES = 5 * 1024 * 1024
MAX_ANALYTICS_LOGS = 3
_ANALYTICS_FILENAME_PATTERN = re.compile(
    r"^Analytics-\d{4}-\d{2}-\d{2}.*\.ips(?:\.ca\.synced)?$",
    re.IGNORECASE,
)


def _default_list_devices() -> Awaitable[list[Any]]:
    from pymobiledevice3.usbmux import list_devices

    return list_devices()


def _default_lockdown_factory(**kwargs: Any) -> Awaitable[Any]:
    from pymobiledevice3.lockdown import create_using_usbmux

    return create_using_usbmux(**kwargs)


def _default_diagnostics_factory(*, lockdown: Any) -> AbstractAsyncContextManager[Any]:
    from pymobiledevice3.services.diagnostics import DiagnosticsService

    return DiagnosticsService(lockdown=lockdown)


def _default_crash_manager_factory(*, lockdown: Any) -> AbstractAsyncContextManager[Any]:
    from pymobiledevice3.services.crash_reports import CrashReportsManager

    return CrashReportsManager(lockdown=lockdown)


def _default_mobile_config_factory(*, lockdown: Any) -> AbstractAsyncContextManager[Any]:
    from pymobiledevice3.services.mobile_config import MobileConfigService

    return MobileConfigService(lockdown=lockdown)


def _str_or_empty(val: Any) -> str:
    return str(val).strip() if val is not None else ""


def _int_or_none(val: Any) -> int | None:
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, int):
        return val
    try:
        return int(val)
    except (TypeError, ValueError):
        return None


def _derive_carrier_lock_hint(values: Mapping[str, Any]) -> str:
    sim_status = _str_or_empty(values.get("SIMStatus"))
    lowered_sim = sim_status.lower()
    if sim_status and any(
        token in lowered_sim for token in ("carrierlock", "simlock", "networklocked", "locked")
    ) and "unlocked" not in lowered_sim:
        return f"SIMStatus reports {sim_status}"

    for key in ("CarrierLockStatus", "SIMLockStatus", "LockStatus"):
        val = _str_or_empty(values.get(key))
        lowered_val = val.lower()
        if (
            val
            and "lock" in lowered_val
            and "unlocked" not in lowered_val
            and "no sim restrictions" not in lowered_val
        ):
            return f"{key}: {val}"
    return ""


def check_windows_apple_usb_service() -> dict[str, Any]:
    """Check Apple Mobile Device Service status on Windows 11 safely without blocking."""
    service_name = "Apple Mobile Device Service"
    if sys.platform != "win32":
        return {
            "platform": sys.platform,
            "service_name": service_name,
            "available": False,
            "status": "unsupported_platform",
            "detail": "Windows Apple Mobile Device Service check applies to Windows hosts only.",
        }
    try:
        import psutil

        svc = psutil.win_service_get(service_name)
        status = str(svc.status()).lower()
        running = status == "running"
        return {
            "platform": sys.platform,
            "service_name": service_name,
            "available": running,
            "status": status,
            "detail": (
                "Apple Mobile Device Service is running."
                if running
                else f"Apple Mobile Device Service status is '{status}' "
                "(start service or open Apple Devices/iTunes)."
            ),
        }
    except Exception as exc:
        return {
            "platform": sys.platform,
            "service_name": service_name,
            "available": False,
            "status": "not_found",
            "detail": f"Apple Mobile Device Service unavailable ({type(exc).__name__}).",
        }


class UsbDeviceProvider:
    """Strictly read-only async USB provider using pymobiledevice3."""

    def __init__(
        self,
        *,
        list_devices_fn: Callable[[], Awaitable[list[Any]]] | None = None,
        lockdown_factory: Callable[..., Awaitable[Any]] | None = None,
        diagnostics_factory: Callable[..., AbstractAsyncContextManager[Any]] | None = None,
        crash_manager_factory: Callable[..., AbstractAsyncContextManager[Any]] | None = None,
        mobile_config_factory: Callable[..., AbstractAsyncContextManager[Any]] | None = None,
    ) -> None:
        self._list_devices_fn = list_devices_fn or _default_list_devices
        self._lockdown_factory = lockdown_factory or _default_lockdown_factory
        self._diagnostics_factory = diagnostics_factory or _default_diagnostics_factory
        self._crash_manager_factory = (
            crash_manager_factory or _default_crash_manager_factory
        )
        self._mobile_config_factory = (
            mobile_config_factory or _default_mobile_config_factory
        )

    @property
    def provider_name(self) -> str:
        return "UsbDeviceProvider"

    @property
    def source_mode(self) -> Literal["usb", "demo", "import"]:
        return "usb"

    async def list_devices(self) -> list[str]:
        """List UDIDs/serials of USB-connected iOS devices."""
        devices = await self._list_devices_fn()
        usb_serials: list[str] = []
        for dev in devices:
            is_usb = getattr(dev, "is_usb", None)
            if is_usb is False:
                continue
            if is_usb is None and str(getattr(dev, "connection_type", "")).upper() != "USB":
                continue
            serial = _str_or_empty(getattr(dev, "serial", ""))
            if serial:
                usb_serials.append(serial)
        return usb_serials

    async def _open_lockdown(self, udid: str | None) -> Any:
        target_udid = udid
        if not target_udid:
            devices = await self.list_devices()
            if not devices:
                raise LookupError(
                    "No USB-connected iPhone detected. Unlock the iPhone, connect via USB, "
                    "and accept 'Trust This Computer'."
                )
            target_udid = devices[0]
        return await self._lockdown_factory(
            serial=target_udid,
            connection_type="USB",
            autopair=True,
        )

    async def _read_identity(self, client: Any, fallback_udid: str = "") -> DeviceIdentity:
        raw_values = await client.get_value()
        values: Mapping[str, Any] = raw_values if isinstance(raw_values, Mapping) else {}

        disk_bytes = _int_or_none(values.get("TotalDiskCapacity"))
        data_capacity_bytes = _int_or_none(values.get("TotalDataCapacity"))
        data_available_bytes = _int_or_none(values.get("TotalDataAvailable"))
        if disk_bytes is None or data_capacity_bytes is None or data_available_bytes is None:
            try:
                disk_domain = await client.get_value(domain="com.apple.disk_usage")
                if isinstance(disk_domain, Mapping):
                    if disk_bytes is None:
                        disk_bytes = _int_or_none(disk_domain.get("TotalDiskCapacity"))
                    if data_capacity_bytes is None:
                        data_capacity_bytes = _int_or_none(
                            disk_domain.get("TotalDataCapacity")
                        )
                    if data_available_bytes is None:
                        data_available_bytes = _int_or_none(
                            disk_domain.get("TotalDataAvailable")
                        )
            except Exception:
                pass

        from iphone_inspector.analyzers.region import _PRODUCT_FAMILY_MAP

        product_type = _str_or_empty(values.get("ProductType"))
        serial_number = _str_or_empty(values.get("SerialNumber"))
        wifi_address = _str_or_empty(values.get("WiFiAddress"))
        bluetooth_address = _str_or_empty(values.get("BluetoothAddress"))
        marketing_name = _str_or_empty(values.get("MarketingName")) or _PRODUCT_FAMILY_MAP.get(
            product_type, ""
        )

        carrier_name = ""
        carrier_bundles = values.get("CarrierBundleInfoArray")
        if isinstance(carrier_bundles, list):
            for entry in carrier_bundles:
                if isinstance(entry, Mapping):
                    cf_id = _str_or_empty(entry.get("CFBundleIdentifier"))
                    if cf_id:
                        carrier_name = cf_id.removeprefix("com.apple.")
                        break

        raw_pw = values.get("PasswordProtected")
        password_protected = bool(raw_pw) if isinstance(raw_pw, bool) else None
        raw_brick = values.get("BrickState")
        brick_state = bool(raw_brick) if isinstance(raw_brick, bool) else None

        return DeviceIdentity(
            udid=_str_or_empty(values.get("UniqueDeviceID")) or fallback_udid,
            device_name=_str_or_empty(values.get("DeviceName")),
            product_type=product_type,
            marketing_name=marketing_name,
            model_number=_str_or_empty(values.get("ModelNumber")),
            regulatory_model_number=_str_or_empty(values.get("RegulatoryModelNumber")),
            region_info=_str_or_empty(values.get("RegionInfo")),
            serial_number=serial_number,
            imei=_str_or_empty(values.get("InternationalMobileEquipmentIdentity")),
            imei2=_str_or_empty(values.get("InternationalMobileEquipmentIdentity2")),
            total_disk_capacity_bytes=disk_bytes,
            device_color=_str_or_empty(values.get("DeviceColor")),
            enclosure_color=_str_or_empty(values.get("DeviceEnclosureColor")),
            product_version=_str_or_empty(values.get("ProductVersion")),
            build_version=_str_or_empty(values.get("BuildVersion")),
            activation_state=_str_or_empty(values.get("ActivationState")),
            is_supervised=bool(values.get("IsSupervised", False)),
            wifi_address=wifi_address,
            bluetooth_address=bluetooth_address,
            radio_mac_missing=bool(
                serial_number and product_type and not (wifi_address and bluetooth_address)
            ),
            sim_status=_str_or_empty(values.get("SIMStatus")),
            carrier_lock_hint=_derive_carrier_lock_hint(values),
            hardware_model=_str_or_empty(values.get("HardwareModel")),
            hardware_platform=_str_or_empty(values.get("HardwarePlatform")),
            cpu_architecture=_str_or_empty(values.get("CPUArchitecture")),
            baseband_version=_str_or_empty(values.get("BasebandVersion")),
            firmware_version=_str_or_empty(values.get("FirmwareVersion")),
            time_zone=_str_or_empty(values.get("TimeZone")),
            carrier_name=carrier_name,
            password_protected=password_protected,
            brick_state=brick_state,
            total_data_capacity_bytes=data_capacity_bytes,
            total_data_available_bytes=data_available_bytes,
        )

    async def _read_battery(self, client: Any) -> RawBatteryTelemetry:
        async with self._diagnostics_factory(lockdown=client) as diag:
            return await self._read_battery_from_diag(diag)

    async def _read_battery_from_diag(self, diag: Any) -> RawBatteryTelemetry:
        from iphone_inspector.analyzers.battery import normalize_battery_payload

        payload = await diag.get_battery()
        if not isinstance(payload, Mapping) or (
            "DesignCapacity" not in payload
            and "BatteryData" not in payload
            and "NominalChargeCapacity" not in payload
        ):
            fallback = await diag.ioregistry(name="AppleSmartBattery")
            if isinstance(fallback, Mapping):
                merged = dict(payload) if isinstance(payload, Mapping) else {}
                merged.update(fallback)
                payload = merged
        return normalize_battery_payload(payload if isinstance(payload, Mapping) else {})

    async def _read_crash_and_analytics_logs(
        self, client: Any
    ) -> tuple[list[RawCrashLog], list[RawCrashLog]]:
        from iphone_inspector.analyzers.panic import build_safe_crash_pull_kwargs

        crash_logs: list[RawCrashLog] = []
        analytics_logs: list[RawCrashLog] = []
        with tempfile.TemporaryDirectory(prefix="iphone-inspector-crash-") as tmp_dir:
            root = Path(tmp_dir)
            crash_dir = root / "crash"
            analytics_dir = root / "analytics"
            crash_dir.mkdir(parents=True, exist_ok=True)
            analytics_dir.mkdir(parents=True, exist_ok=True)

            pull_kwargs = build_safe_crash_pull_kwargs(crash_dir)
            if pull_kwargs.get("erase") is not False:
                raise AssertionError("CrashReportsManager.pull erase flag must be False")
            pull_kwargs["progress_bar"] = False

            async with self._crash_manager_factory(lockdown=client) as crash_mgr:
                await crash_mgr.pull(**pull_kwargs)

                ls_fn: Any = getattr(crash_mgr, "ls", None)
                if ls_fn is not None and callable(ls_fn):
                    try:
                        maybe_entries: Any = ls_fn("/", depth=2)
                        entries: Any = (
                            await maybe_entries
                            if inspect.isawaitable(maybe_entries)
                            else maybe_entries
                        )
                        matched_entries = [
                            str(entry)
                            for entry in entries
                            if _ANALYTICS_FILENAME_PATTERN.match(Path(str(entry)).name)
                        ]
                        matched_entries.sort(
                            key=lambda p: Path(p).name, reverse=True
                        )
                        for entry in matched_entries[:MAX_ANALYTICS_LOGS]:
                            await crash_mgr.pull(
                                out=str(analytics_dir),
                                entry=entry,
                                erase=False,
                                progress_bar=False,
                            )
                    except Exception:
                        analytics_logs = []

            for file_path in sorted(crash_dir.rglob("*")):
                if not file_path.is_file():
                    continue
                if file_path.stat().st_size > MAX_PULLED_LOG_BYTES:
                    continue
                content = file_path.read_text(encoding="utf-8", errors="replace")
                crash_logs.append(
                    RawCrashLog(
                        filename=file_path.name,
                        content=content,
                        source="usb",
                    )
                )

            for file_path in sorted(analytics_dir.rglob("*")):
                if not file_path.is_file():
                    continue
                if file_path.stat().st_size > MAX_PULLED_LOG_BYTES:
                    continue
                content = file_path.read_text(encoding="utf-8", errors="replace")
                analytics_logs.append(
                    RawCrashLog(
                        filename=file_path.name,
                        content=content,
                        source="usb",
                    )
                )
        return crash_logs, analytics_logs

    async def _read_crash_logs(self, client: Any) -> list[RawCrashLog]:
        crash_logs, _ = await self._read_crash_and_analytics_logs(client)
        return crash_logs

    async def _read_profiles(self, client: Any) -> list[ConfigurationProfile]:
        from iphone_inspector.analyzers.security import normalize_profile_payload

        async with self._mobile_config_factory(lockdown=client) as mc:
            response = await mc.get_profile_list()
        if not isinstance(response, Mapping):
            return []

        profiles: list[ConfigurationProfile] = []
        metadata = response.get("ProfileMetadata")
        manifest = response.get("ProfileManifest")
        if isinstance(metadata, Mapping):
            for identifier, raw_profile in metadata.items():
                if isinstance(raw_profile, Mapping):
                    enriched = dict(raw_profile)
                    enriched.setdefault("PayloadIdentifier", str(identifier))
                    if isinstance(manifest, Mapping):
                        manifest_entry = manifest.get(identifier)
                        if isinstance(manifest_entry, Mapping):
                            for m_key, m_val in manifest_entry.items():
                                enriched.setdefault(m_key, m_val)
                    profiles.append(normalize_profile_payload(enriched))
        return profiles

    async def get_identity(self, udid: str | None = None) -> DeviceIdentity:
        client = await self._open_lockdown(udid)
        async with client:
            return await self._read_identity(client, fallback_udid=udid or "")

    async def get_battery_telemetry(self, udid: str | None = None) -> RawBatteryTelemetry:
        client = await self._open_lockdown(udid)
        async with client:
            return await self._read_battery(client)

    async def stream_battery_telemetry(
        self,
        udid: str | None = None,
        *,
        interval_s: float = 1.0,
        max_events: int | None = None,
    ) -> AsyncIterator[RawBatteryTelemetry]:
        """Stream battery telemetry over a single persistent lockdown/diagnostics session."""
        client = await self._open_lockdown(udid)
        async with client, self._diagnostics_factory(lockdown=client) as diag:
            tick = 0
            while max_events is None or tick < max_events:
                yield await self._read_battery_from_diag(diag)
                tick += 1
                if max_events is not None and tick >= max_events:
                    break
                await asyncio.sleep(interval_s)

    async def pull_crash_logs(self, udid: str | None = None) -> list[RawCrashLog]:
        client = await self._open_lockdown(udid)
        async with client:
            return await self._read_crash_logs(client)

    async def get_profiles(self, udid: str | None = None) -> list[ConfigurationProfile]:
        client = await self._open_lockdown(udid)
        async with client:
            return await self._read_profiles(client)

    async def collect_snapshot(self, udid: str | None = None) -> DeviceSnapshot:
        warnings: list[str] = []
        client = await self._open_lockdown(udid)
        async with client:
            identity = await self._read_identity(client, fallback_udid=udid or "")

            battery: RawBatteryTelemetry | None = None
            try:
                battery = await self._read_battery(client)
            except Exception as exc:
                warnings.append(f"Battery telemetry unavailable: {exc}")

            crash_logs: list[RawCrashLog] = []
            analytics_logs: list[RawCrashLog] = []
            try:
                crash_logs, analytics_logs = await self._read_crash_and_analytics_logs(client)
            except Exception as exc:
                warnings.append(f"Crash report pull unavailable: {exc}")

            profiles: list[ConfigurationProfile] = []
            try:
                profiles = await self._read_profiles(client)
            except Exception as exc:
                warnings.append(f"Configuration profile read unavailable: {exc}")

        return DeviceSnapshot(
            source_mode=self.source_mode,
            scenario_id=None,
            captured_at=datetime.now(UTC),
            identity=identity,
            battery=battery,
            crash_logs=crash_logs,
            analytics_logs=analytics_logs,
            profiles=profiles,
            warnings=warnings,
        )
