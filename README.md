<div align="center">

<img src="assets/icon.png" alt="iPhone Inspector App Icon" width="128" height="128" />

# iPhone Inspector

**Strictly read-only Windows 11 desktop forensics & pre-purchase audit suite for used iPhones.**

[![Release](https://img.shields.io/badge/release-v1.4.0-0F4C81?style=flat-square)](https://github.com/madukamalruk/iphone-inspector/releases/tag/v1.4.0)
[![Python](https://img.shields.io/badge/python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![Frontend](https://img.shields.io/badge/React%2019-TypeScript%20%2B%20Vite-1E40AF?style=flat-square&logo=react&logoColor=white)](frontend/)
[![Platform](https://img.shields.io/badge/OS-Windows%2011%20x64-0F4C81?style=flat-square&logo=windows&logoColor=white)](#development--build-windows-11)
[![Safety](https://img.shields.io/badge/hardware-Read--Only%20Verified-14532D?style=flat-square)](#safety--security-guarantees)
[![Tests](https://img.shields.io/badge/tests-105%20passing-14532D?style=flat-square)](#verification--portable-exe-build)
[![License](https://img.shields.io/badge/clean--room-GPL--3.0%20Deps-475569?style=flat-square)](THIRD_PARTY_NOTICES.md)

[Modules](#diagnostic-modules-m1m5) · [5-Phone Workflow](#5-phone-shop-counter-workflow) · [Region Matrix](#iphone-16-pro-256gb-region-matrix) · [Architecture](#architecture) · [Design System](docs/DESIGN.md) · [Build & Run](#development--build-windows-11)

</div>

---

## Why iPhone Inspector?

Buying a pre-owned flagship iPhone at a retail counter in 30 minutes exposes buyers to **boosted BMS battery health**, **cut-frame US `LL/A` SIM mods**, **no-eSIM `A3294` Hong Kong swaps**, **corporate MDM supervision**, and **intermittent kernel-panic hardware faults** (`thermalmonitord`, `SMC`, `AOP`, `ANS2` NAND).

**iPhone Inspector** pairs directly over USB (`usbmuxd` / `Apple Mobile Device Service`) in **strictly read-only mode** — zero writes, zero resets, zero log deletions (`erase=False` enforced in code and tests) — and ranks multiple candidate phones side-by-side from **`#1 to inspect`** to **`Worst`**.

<div align="center">
  <img src="docs/assets/compare-shortlist.png" alt="iPhone Inspector Ranked 5-Phone Shortlist View" width="880" />
  <br />
  <sub><em>5-Phone Demo Shortlist comparing Singapore ZA/A, Australia X/A, Korea KH/A, UAE AE/A, and HK A3294 candidates with automatic ranking and 1-click full report recall.</em></sub>
</div>

---

## Diagnostic Modules (`M1–M5`)

| Module | What It Inspects | Key Scam & Defect Catchers |
| :--- | :--- | :--- |
| **M1 · Identity, Region & Spec Guard** | `lockdownd` hardware identity, A-number, `RegionInfo`, `ModelNumber`, `TotalDiskCapacity`, `WiFiAddress`, `BluetoothAddress`, `IMEI2`, `IsSupervised` | Auto-infers unambiguous A-numbers while keeping `ZA/A` & `ZP/A` guarded; flags **`A3083`/`LL/A` cut-SIM**, **`A3294`/`CH/A` no-eSIM**, **Middle East `AE/A` FaceTime risks**, **`WIFI_BT_MAC_MISSING`**, **`IMEI2_MISSING_ESIM_RISK`**, **`3...` demo units (`AVOID`)**, non-standard NAND storage, and **Target Spec mismatch (`16 Pro 256GB`)**. Includes 1-click `checkcoverage.apple.com` & TRCSL `1909` helpers. |
| **M2 · No-Meter Battery & BMS Forensics** | `AppleSmartBattery`, `BatteryData.LifetimeData`, `AdapterDetails.Watts`, `GasGaugeFirmwareVersion`, 1 Hz SSE telemetry, daily `Analytics-*.ips*` | Separates **BMS health estimate** vs **iOS Settings / Analytics claim** (`+pp` delta), flags BMS boost (`>= 10 pp` gap), manufacture date after first use, `BatteryCellDisconnectCount`, high operating hours with low cycles, `DesignCapacity` preset mismatch, and includes a **Laptop-Only Timed USB Charge Test (Coulomb Counter `∫ I dt`)** plus optional collapsed hardware Wh meter comparator. |
| **M3 · Panic & Daily Analytics Decoder** | Read-only crash & daily analytics pull (`CrashReportsManager.pull(..., erase=False)`) | Scans **`26+` hardware panic signatures** (`thermalmonitord`, `Missing sensor(s)`, `SMC PANIC`, `AOP PANIC`, `ANS2`/NAND, `SEP`, Camera ISP, NFC, PMU, Pearl/Face ID, SIO, iBoot) across `7 / 30 / 90` days plus multi-day `Analytics-*.ips*` battery logs. |
| **M4 · Security, Profiles & STIX2 IOC** | `MobileConfigService` (`ProfileMetadata` + `ProfileManifest`) & optional STIX2 bundles | Flags active MDM enrollment, corporate supervision (`HARD_STOP`), custom untrusted Root CAs, VPN/DNS proxies, and known spyware indicators. |
| **M5 · 13-Stage Checklist, Importers & Compare** | 100-point weighted buyer checklist, `.ips` / `Analytics-*.ips*` / 3uTools / iMazing importers, standalone HTML reports | **Zero evidence carryover** between USB phones, separate **`USB shortlist` vs `Demo shortlist`**, missing readings displayed honestly as **`Unknown`**, `#1 Best -> #N` ranking with **Inspect Full Report** recall, and printable A4 HTML reports (`reports/`). |

---

## 5-Phone Shop Counter Workflow

1. Launch [`iPhoneInspector.exe`](packaging/iphone_inspector.spec) (`Target: 16 Pro 256GB`, **USB** mode).
2. **Plug Phone #1** → Tap **Trust This Computer** on iPhone → Click **Scan** → Enter `Settings -> Battery -> Battery Health %` in **M2 Battery & Wh Lab** (`Apply & Re-Scan`) → **Unplug**.
3. Repeat for **Phone #2 through Phone #5** (`Settings %` and receipt flags automatically clear on each new USB scan).
4. Open **Compare** to see all candidates automatically ranked `#1` to `#5` with battery/panic deltas (`vs #1`), tier badges, and red flags.
5. Click **Inspect Full Report** on **`#1 to inspect`** to run the remaining M5 physical checklist, timed 10-minute USB Charge Test, and export an IMEI-stamped HTML/PDF report.

---

## iPhone 16 Pro (`256GB`) Region Matrix

| Tier | Suffix Codes | Notes & Verdict |
| :--- | :--- | :--- |
| **Tier 1 · Best** | `X/A`, `B/A`, `ZD/A`, `DN/A`, `D/A`, `F/A`, `QL/A`, `QN/A`, `FD/A`, `C/A`, `VC/A`, `MY/A`, `TH/A`, `VN/A`, `TA/A`, `HN/A`, `PP/A`, `ID/A`, verified **`ZA/A` (`A3293`/`A3292`)** | `PASS` — 1× nano-SIM + dual eSIM, full FaceTime, Apple Intelligence, and quiet shutter. |
| **Tier 2 · Acceptable** | `KH/A`, `J/A`, `E/A`, `BZ/A`, `LZ/A`, `PM/A`, `RO/A`, `SE/A`, `T/A`, `Y/A`, `IP/A`, `GR/A`, verified **`ZP/A` (`A3293`/`A3292`)** | `INFO` — Full nano-SIM + eSIM. Verify `KH/A` & `J/A` shutter mute live with a local SIM in Silent Mode. |
| **Caution · Verify** | `TU/A`, unverified `ZA/A` or `ZP/A`, unknown codes | `CAUTION` — Confirm physical A-number inside USB-C port / `Settings -> About` before buying (`ZA/A`/`ZP/A` can share HK `A3294`). |
| **Avoid** | `LL/A` (`A3083` 14/15/16), `CH/A`, `A3294` (`ZP/A` HK/Macao), `AE/A`, `AA/A`, `AH/A`, `AB/A`, `RU/A`, `RM/A`, `3...` Demo units | `AVOID` — Cut-SIM housing swaps, missing eSIM hardware, FaceTime limits, sanctions exclusions, or demo OLED wear. |

---

## Architecture

```mermaid
flowchart LR
    USB["USB iPhone (Read-Only)\nusbmuxd + lockdownd + Diagnostics\nCrashReports (erase=False) + MobileConfig"]
    DEMO["Offline Demo Provider\n7 Curated Scenarios\n(16 Pro 256GB Shortlist)"]
    API["Loopback FastAPI Server\n127.0.0.1 + X-Inspector-Token\nREST + 1 Hz Battery SSE"]
    ANALYZERS["Pure Python Analyzers\nM1 Region/Spec · M2 Battery/Analytics\nM3 Panics · M4 Security · M5 Scoring"]
    UI["PyWebView EdgeChromium Shell\nReact 19 + TypeScript + Vite"]

    USB --> API
    DEMO --> API
    API <--> ANALYZERS
    API <--> UI
```

---

## Safety & Security Guarantees

- **Strictly Read-Only Provider Contract:** `ReadOnlyDeviceProvider` exposes zero write, restore, erase, reboot, or NVRAM mutation methods; verified by automated invariant tests ([`tests/test_region.py`](tests/test_region.py), [`tests/test_usb_provider.py`](tests/test_usb_provider.py)).
- **Local-Only Loopback Binding:** FastAPI binds exclusively to `127.0.0.1` on an ephemeral port and enforces a per-launch cryptographic `X-Inspector-Token` (`webview.token`) with `Cache-Control: no-store` and `X-Content-Type-Options: nosniff`.
- **Operate-Mode Craft & Accessibility:** Complete token/contrast (`>= 6.32:1`), `600×560` Windows snap rules, and brand icon guidelines are documented in [`docs/DESIGN.md`](docs/DESIGN.md).

---

## Development & Build (Windows 11)

```powershell
# 1. Create Python 3.11+ virtual environment and install dependencies
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"

# 2. Build the React + TypeScript frontend -> src/iphone_inspector/web_out
Push-Location frontend
npm install
npm run typecheck
npm run build
Pop-Location

# 3. Launch in Demo mode or Live USB mode
python -m iphone_inspector --demo
python -m iphone_inspector

# 4. Run headless smoke self-test
python -m iphone_inspector --demo --smoke-test
```

### Verification & Portable `.exe` Build

```powershell
# Static analysis & unit/API test suite (105 tests)
ruff check src tests
pyright src tests
pytest -v

# Build portable --onedir bundle with native icon -> dist/iPhoneInspector/iPhoneInspector.exe
pyinstaller packaging/iphone_inspector.spec --noconfirm
```

---

## Credits & Licensing

Built cleanly from scratch using open-source libraries and public diagnostic documentation — zero code or binaries copied from closed-source utilities. See [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) and the in-app **Credits & Notices** modal for full attributions (`pymobiledevice3` GPL-3.0, FastAPI, PyWebView, React, Vite, Lucide Icons, and public iFixit Wiki references).
