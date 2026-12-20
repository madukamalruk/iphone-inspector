import inspect
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from iphone_inspector.analyzers.panic import CRASH_LOG_PULL_MATCH_PATTERN
from iphone_inspector.analyzers.region import evaluate_region_and_identity
from iphone_inspector.core.models import Severity
from iphone_inspector.core.provider import (
    ReadOnlyDeviceProvider,
    assert_read_only_provider,
)
from iphone_inspector.core.usb_provider import (
    UsbDeviceProvider,
    check_windows_apple_usb_service,
)


@dataclass
class _FakeMuxDevice:
    serial: str
    is_usb: bool
    connection_type: str = "USB"


class _FakeLockdownClient:
    def __init__(
        self,
        values: dict[str, Any],
        disk_usage: dict[str, Any] | None = None,
    ) -> None:
        self._values = values
        self._disk_usage = disk_usage or {}

    async def __aenter__(self) -> "_FakeLockdownClient":
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        return None

    async def get_value(
        self, domain: str | None = None, key: str | None = None
    ) -> Any:
        if domain == "com.apple.disk_usage":
            return self._disk_usage if key is None else self._disk_usage.get(key)
        if key is None:
            return self._values
        return self._values.get(key)


class _FakeDiagnosticsService:
    def __init__(
        self,
        *,
        battery_payload: dict[str, Any] | None = None,
        ioreg_payload: dict[str, Any] | None = None,
        fail: bool = False,
    ) -> None:
        self._battery = battery_payload
        self._ioreg = ioreg_payload
        self._fail = fail

    async def __aenter__(self) -> "_FakeDiagnosticsService":
        if self._fail:
            raise RuntimeError("DiagnosticsService unavailable")
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        return None

    async def get_battery(self) -> dict[str, Any] | None:
        return self._battery

    async def ioregistry(
        self,
        plane: str | None = None,
        name: str | None = None,
        ioclass: str | None = None,
    ) -> dict[str, Any] | None:
        return self._ioreg


class _FakeCrashReportsManager:
    def __init__(
        self,
        *,
        files_to_write: dict[str, str] | None = None,
        remote_analytics_files: dict[str, str] | None = None,
        recorded_calls: list[dict[str, Any]] | None = None,
        fail: bool = False,
    ) -> None:
        self._files = files_to_write or {}
        self._analytics_files = remote_analytics_files or {}
        self._calls = recorded_calls if recorded_calls is not None else []
        self._fail = fail

    async def __aenter__(self) -> "_FakeCrashReportsManager":
        if self._fail:
            raise RuntimeError("CrashReportsManager unavailable")
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        return None

    async def ls(self, path: str = "/", depth: int = 1) -> list[str]:
        return list(self._analytics_files.keys())

    async def pull(
        self,
        out: str,
        entry: str = "/",
        erase: bool = False,
        match: str | None = None,
        progress_bar: bool = True,
    ) -> None:
        self._calls.append(
            {
                "out": out,
                "entry": entry,
                "erase": erase,
                "match": match,
                "progress_bar": progress_bar,
            }
        )
        out_dir = Path(out)
        if entry != "/" and entry in self._analytics_files:
            (out_dir / Path(entry).name).write_text(
                self._analytics_files[entry], encoding="utf-8"
            )
            return
        for name, content in self._files.items():
            (out_dir / name).write_text(content, encoding="utf-8")


class _FakeMobileConfigService:
    def __init__(
        self,
        *,
        profile_list: dict[str, Any] | None = None,
        fail: bool = False,
    ) -> None:
        self._profile_list = profile_list or {}
        self._fail = fail

    async def __aenter__(self) -> "_FakeMobileConfigService":
        if self._fail:
            raise RuntimeError("MobileConfigService unavailable")
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        return None

    async def get_profile_list(self) -> dict[str, Any]:
        return self._profile_list


def test_usb_provider_read_only_invariant() -> None:
    assert_read_only_provider(UsbDeviceProvider)
    provider = UsbDeviceProvider()
    assert isinstance(provider, ReadOnlyDeviceProvider)
    sig = inspect.signature(provider.pull_crash_logs)
    assert "erase" not in sig.parameters


async def test_usb_list_devices_filters_to_usb_only() -> None:
    async def fake_list_devices() -> list[_FakeMuxDevice]:
        return [
            _FakeMuxDevice(serial="00008140-USB1", is_usb=True, connection_type="USB"),
            _FakeMuxDevice(serial="00008140-WIFI", is_usb=False, connection_type="Network"),
        ]

    provider = UsbDeviceProvider(list_devices_fn=fake_list_devices)
    devices = await provider.list_devices()
    assert devices == ["00008140-USB1"]


async def test_usb_collect_snapshot_happy_path_and_erase_false() -> None:
    recorded_pull_calls: list[dict[str, Any]] = []

    async def fake_list_devices() -> list[_FakeMuxDevice]:
        return [_FakeMuxDevice(serial="00008140-MOCKUSB01", is_usb=True)]

    async def fake_lockdown(**kwargs: Any) -> _FakeLockdownClient:
        assert kwargs.get("connection_type") == "USB"
        assert kwargs.get("autopair") is True
        return _FakeLockdownClient(
            values={
                "UniqueDeviceID": "00008140-MOCKUSB01",
                "DeviceName": "Mock USB 16 Pro",
                "ProductType": "iPhone17,1",
                "ModelNumber": "MYNL3X/A",
                "RegulatoryModelNumber": "A3293",
                "RegionInfo": "X/A",
                "SerialNumber": "MOCKUSB16PRO1",
                "InternationalMobileEquipmentIdentity": "350000000000019",
                "InternationalMobileEquipmentIdentity2": "350000000000027",
                "DeviceColor": "Desert Titanium",
                "ProductVersion": "18.3.1",
                "BuildVersion": "22D72",
                "ActivationState": "Activated",
                "IsSupervised": False,
                "SIMStatus": "kCTSIMSupportSIMStatusReady",
            },
            disk_usage={"TotalDiskCapacity": 256 * 1024**3},
        )

    def fake_diag(*, lockdown: Any) -> _FakeDiagnosticsService:
        return _FakeDiagnosticsService(
            battery_payload=None,
            ioreg_payload={
                "DesignCapacity": 3582,
                "NominalChargeCapacity": 3367,
                "AppleRawMaxCapacity": 3380,
                "CycleCount": 120,
                "Voltage": 4150,
                "InstantAmperage": 1200,
                "Temperature": 2950,
                "CurrentCapacity": 72,
                "IsCharging": True,
                "Serial": "MOCKBATTSERIAL01",
            },
        )

    def fake_crash(*, lockdown: Any) -> _FakeCrashReportsManager:
        return _FakeCrashReportsManager(
            files_to_write={
                "panic-full-2026-12-18-100001.ips": (
                    '{"bug_type":"210","timestamp":"2026-12-18 10:00:01.00 +0530"}\n'
                    '{"product":"iPhone17,1","panicString":"panic: i2c0 timeout"}'
                )
            },
            recorded_calls=recorded_pull_calls,
        )

    def fake_mc(*, lockdown: Any) -> _FakeMobileConfigService:
        return _FakeMobileConfigService(
            profile_list={
                "ProfileMetadata": {
                    "com.mock.vpn": {
                        "PayloadIdentifier": "com.mock.vpn",
                        "PayloadDisplayName": "Test DNS Profile",
                        "PayloadContent": [
                            {"PayloadType": "com.apple.dnsSettings.managed"}
                        ],
                    }
                }
            }
        )

    provider = UsbDeviceProvider(
        list_devices_fn=fake_list_devices,
        lockdown_factory=fake_lockdown,
        diagnostics_factory=fake_diag,
        crash_manager_factory=fake_crash,
        mobile_config_factory=fake_mc,
    )

    snapshot = await provider.collect_snapshot()
    assert snapshot.source_mode == "usb"
    assert snapshot.identity.serial_number == "MOCKUSB16PRO1"
    assert snapshot.identity.total_disk_capacity_bytes == 256 * 1024**3
    assert snapshot.battery is not None
    assert snapshot.battery.design_capacity_mah == 3582
    assert len(snapshot.crash_logs) == 1
    assert snapshot.crash_logs[0].source == "usb"
    assert len(snapshot.profiles) == 1
    assert snapshot.profiles[0].has_vpn_or_dns is True

    assert len(recorded_pull_calls) == 1
    assert recorded_pull_calls[0]["erase"] is False
    assert recorded_pull_calls[0]["match"] == CRASH_LOG_PULL_MATCH_PATTERN
    assert recorded_pull_calls[0]["progress_bar"] is False
    # Temp directory must have been cleaned up
    assert not Path(recorded_pull_calls[0]["out"]).exists()


async def test_usb_partial_degradation_and_no_device_error() -> None:
    async def empty_devices() -> list[_FakeMuxDevice]:
        return []

    empty_provider = UsbDeviceProvider(list_devices_fn=empty_devices)
    with pytest.raises(LookupError):
        await empty_provider.collect_snapshot()

    async def one_device() -> list[_FakeMuxDevice]:
        return [_FakeMuxDevice(serial="00008140-MOCKUSB02", is_usb=True)]

    async def fake_lockdown(**kwargs: Any) -> _FakeLockdownClient:
        return _FakeLockdownClient(
            values={
                "UniqueDeviceID": "00008140-MOCKUSB02",
                "ProductType": "iPhone17,1",
                "SerialNumber": "MOCKUSB16PRO2",
            }
        )

    provider = UsbDeviceProvider(
        list_devices_fn=one_device,
        lockdown_factory=fake_lockdown,
        diagnostics_factory=lambda *, lockdown: _FakeDiagnosticsService(fail=True),
        crash_manager_factory=lambda *, lockdown: _FakeCrashReportsManager(fail=True),
        mobile_config_factory=lambda *, lockdown: _FakeMobileConfigService(fail=True),
    )

    snapshot = await provider.collect_snapshot()
    assert snapshot.identity.serial_number == "MOCKUSB16PRO2"
    assert snapshot.battery is None
    assert snapshot.crash_logs == []
    assert snapshot.profiles == []
    assert len(snapshot.warnings) == 3


async def test_unlocked_usb_device_produces_zero_carrier_lock_false_alarm() -> None:
    async def one_device() -> list[_FakeMuxDevice]:
        return [_FakeMuxDevice(serial="00008140-UNLOCKED01", is_usb=True)]

    async def fake_lockdown(**kwargs: Any) -> _FakeLockdownClient:
        return _FakeLockdownClient(
            values={
                "UniqueDeviceID": "00008140-UNLOCKED01",
                "DeviceName": "Mock Unlocked 16 Pro",
                "ProductType": "iPhone17,1",
                "ModelNumber": "MYNL3X/A",
                "RegulatoryModelNumber": "A3293",
                "RegionInfo": "X/A",
                "SerialNumber": "MOCKUNLOCKED1",
                "InternationalMobileEquipmentIdentity": "350000000000019",
                "InternationalMobileEquipmentIdentity2": "350000000000027",
                "WiFiAddress": "02:00:00:00:01:01",
                "BluetoothAddress": "02:00:00:00:01:02",
                "ActivationState": "Activated",
                "CarrierBundleInfoArray": [{"CFBundleIdentifier": "com.carrier.sl"}],
                "SIMStatus": "kCTSIMSupportSIMStatusReady",
                "IsSupervised": False,
                "DeviceColor": "4",
            }
        )

    provider = UsbDeviceProvider(
        list_devices_fn=one_device,
        lockdown_factory=fake_lockdown,
        diagnostics_factory=lambda *, lockdown: _FakeDiagnosticsService(
            battery_payload={"DesignCapacity": 3582, "NominalChargeCapacity": 3400}
        ),
        crash_manager_factory=lambda *, lockdown: _FakeCrashReportsManager(),
        mobile_config_factory=lambda *, lockdown: _FakeMobileConfigService(),
    )

    snapshot = await provider.collect_snapshot()
    assert snapshot.identity.carrier_lock_hint == ""
    assert snapshot.identity.radio_mac_missing is False
    region = evaluate_region_and_identity(snapshot.identity)
    assert region.overall_severity == Severity.PASS
    assert region.device_color_name == "Desert Titanium"
    assert not any(f.code == "CARRIER_LOCK_RISK" for f in region.findings)

    async def missing_mac_lockdown(**kwargs: Any) -> _FakeLockdownClient:
        return _FakeLockdownClient(
            values={
                "UniqueDeviceID": "00008140-UNLOCKED01",
                "ProductType": "iPhone17,1",
                "SerialNumber": "MOCKNOMAC01",
                "BluetoothAddress": "02:00:00:00:01:02",
            }
        )

    nomac_provider = UsbDeviceProvider(
        list_devices_fn=one_device,
        lockdown_factory=missing_mac_lockdown,
        diagnostics_factory=lambda *, lockdown: _FakeDiagnosticsService(fail=True),
        crash_manager_factory=lambda *, lockdown: _FakeCrashReportsManager(fail=True),
        mobile_config_factory=lambda *, lockdown: _FakeMobileConfigService(fail=True),
    )
    nomac_snap = await nomac_provider.collect_snapshot()
    assert nomac_snap.identity.radio_mac_missing is True


async def test_usb_stream_battery_reuses_single_lockdown_and_diag_session() -> None:
    lockdown_opens = 0
    diag_opens = 0

    async def one_device() -> list[_FakeMuxDevice]:
        return [_FakeMuxDevice(serial="00008140-STREAM01", is_usb=True)]

    async def fake_lockdown(**kwargs: Any) -> _FakeLockdownClient:
        nonlocal lockdown_opens
        lockdown_opens += 1
        return _FakeLockdownClient(values={"UniqueDeviceID": "00008140-STREAM01"})

    def fake_diag(*, lockdown: Any) -> _FakeDiagnosticsService:
        nonlocal diag_opens
        diag_opens += 1
        return _FakeDiagnosticsService(
            battery_payload={
                "DesignCapacity": 3582,
                "Voltage": 4120,
                "InstantAmperage": 1100,
                "Temperature": 2950,
                "CurrentCapacity": 65,
                "IsCharging": True,
            }
        )

    provider = UsbDeviceProvider(
        list_devices_fn=one_device,
        lockdown_factory=fake_lockdown,
        diagnostics_factory=fake_diag,
    )

    ticks = []
    async for sample in provider.stream_battery_telemetry(interval_s=0.01, max_events=3):
        ticks.append(sample)

    assert len(ticks) == 3
    assert lockdown_opens == 1
    assert diag_opens == 1


async def test_usb_profile_manifest_merge_and_service_preflight() -> None:
    async def one_device() -> list[_FakeMuxDevice]:
        return [_FakeMuxDevice(serial="00008140-PROF01", is_usb=True)]

    async def fake_lockdown(**kwargs: Any) -> _FakeLockdownClient:
        return _FakeLockdownClient(values={"UniqueDeviceID": "00008140-PROF01"})

    def fake_mc(*, lockdown: Any) -> _FakeMobileConfigService:
        return _FakeMobileConfigService(
            profile_list={
                "ProfileMetadata": {
                    "com.test.manifest": {
                        "PayloadDisplayName": "Manifest Profile",
                    }
                },
                "ProfileManifest": {
                    "com.test.manifest": {
                        "PayloadContent": [{"PayloadType": "com.apple.mdm"}],
                    }
                },
            }
        )

    provider = UsbDeviceProvider(
        list_devices_fn=one_device,
        lockdown_factory=fake_lockdown,
        mobile_config_factory=fake_mc,
    )
    profiles = await provider.get_profiles()
    assert len(profiles) == 1
    assert profiles[0].is_mdm is True

    svc_info = check_windows_apple_usb_service()
    assert "available" in svc_info
    assert "status" in svc_info


async def test_usb_pulls_top_three_newest_analytics_logs_readonly() -> None:
    calls: list[dict[str, Any]] = []
    remote_analytics = {
        "/DiagnosticLogs/Analytics-2026-12-10.ips": '{"bug_type": "298"}\n',
        "/DiagnosticLogs/Analytics-2026-12-12.ips": '{"bug_type": "298"}\n',
        "/DiagnosticLogs/Analytics-2026-12-14.ips.ca.synced": '{"bug_type": "298"}\n',
        "/DiagnosticLogs/Analytics-2026-12-16.ips.ca.synced": '{"bug_type": "298"}\n',
        "/DiagnosticLogs/OtherUnrelated.log": "ignore me",
    }

    async def one_device() -> list[_FakeMuxDevice]:
        return [_FakeMuxDevice(serial="00008140-ANLY01", is_usb=True)]

    async def fake_lockdown(**kwargs: Any) -> _FakeLockdownClient:
        return _FakeLockdownClient(values={"UniqueDeviceID": "00008140-ANLY01"})

    provider = UsbDeviceProvider(
        list_devices_fn=one_device,
        lockdown_factory=fake_lockdown,
        diagnostics_factory=lambda *, lockdown: _FakeDiagnosticsService(),
        crash_manager_factory=lambda *, lockdown: _FakeCrashReportsManager(
            remote_analytics_files=remote_analytics,
            recorded_calls=calls,
        ),
        mobile_config_factory=lambda *, lockdown: _FakeMobileConfigService(),
    )

    snapshot = await provider.collect_snapshot()
    pulled_names = {log.filename for log in snapshot.analytics_logs}
    assert pulled_names == {
        "Analytics-2026-12-16.ips.ca.synced",
        "Analytics-2026-12-14.ips.ca.synced",
        "Analytics-2026-12-12.ips",
    }
    assert all(call["erase"] is False for call in calls)
