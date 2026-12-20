# iPhone Inspector (`v1.3`)

Strictly **read-only** Windows 11 desktop application for fast pre-purchase used iPhone verification over USB or offline demo inspection.

> **Read-Only Hardware Guarantee:** Never writes, erases, restores, flashes, or modifies NVRAM/settings on the target device (`CrashReportsManager.pull(..., erase=False)` is hardcoded and verified in automated tests).

---

## Diagnostic Modules

- **M1 — Identity, Tiered Region & Scam Guard**
  - Evaluates regional suffixes (`Tier 1 Best`: `X/A`, `B/A`, `ZD/A`, EU, `C/A`, `VC/A`, `MY/A`, `TH/A`, `VN/A`, `TA/A`, `HN/A`, `PP/A`, `ID/A`, and verified `ZA/A`; `Tier 2 Acceptable`: `KH/A`, `J/A`, Latin America, verified `ZP/A`; `Verify`: `TU/A` or unverified `ZA/A`/`ZP/A`; `Avoid`: US `LL/A` 14+, China `CH/A`, no-eSIM `A3294`/`A3104`/`A3083`/`A2848`, Middle East `AE/A`/`AA/A`/`AH/A`/`AB/A`, Russia/CIS `RU/A`/`RM/A`).
  - Automatically infers unambiguous `(ProductType, RegionInfo)` A-numbers while intentionally keeping `ZP/A` & `ZA/A` guarded until the USB-C engraving / Settings A-number is confirmed.
  - Decodes model prefixes (`M`, `F`, `N`, `P`, `3` store demo -> `AVOID`), hardware colors, Apple storage tiers (`64–1024 GB`, flagging non-standard NAND capacities), `WIFI_BT_MAC_MISSING`, missing `IMEI2` eSIM risks, `IsSupervised=True` (`HARD_STOP`), and Target Spec Guard (`target_profile="iphone16pro_256"`).
  - Includes one-click `checkcoverage.apple.com` and Sri Lanka TRCSL `1909` (`IMEI <15-digit>`) helpers.
- **M2 — No-Meter Battery & BMS Forensics**
  - Normalizes raw `AppleSmartBattery` / `IOPMPowerSource` telemetry, checks preset `DesignCapacity` mismatches (`iPhone 12–16e`), extracts `BatteryData.LifetimeData` (`TotalOperatingTime`, temperature/voltage extremes, `BatteryCellDisconnectCount`, charger watts, Gas Gauge FW), and flags boosted Settings % (`>= 10 pp` gap) or implausible manufacture/cycle histories.
  - Pulls up to 3 recent `Analytics-*.ips(.ca.synced)` daily logs strictly read-only (`erase=False`) over USB to cross-check multi-day `MaximumCapacityPercent` & `CycleCount` jumps and auto-fill Settings % when absent.
  - Streams live 1 Hz telemetry over SSE with frozen-sensor detection and a **Laptop-Only Timed USB Charge Test (Coulomb Counter)** integrating `∫ I(t) dt` (`mAh`) and `∫ V·I dt` (`Wh`) across elapsed time (`ΔSoC >= 3%`) — plus an optional collapsed external USB-C Power Meter Wh comparator.
- **M3 — Kernel Panic & Daily Analytics Log Decoder**
  - Pulls `.ips` crash reports (`erase=False`) and decodes `26+` hardware panic patterns (`thermalmonitord`, `Missing sensor(s)`, `SMC PANIC`, `AOP PANIC`, `ANS2`/NAND, `SEP`, `i2c`, Camera ISP, NFC/Stockholm, PMU, Face ID/Pearl, SIO, iBoot, Baseband, GPU) across `7 / 30 / 90` days alongside pulled daily Analytics telemetry snapshots.
- **M4 — Security, Profiles & STIX2 IOC Audit**
  - Audits installed configuration profiles (`MobileConfigService`) for MDM enrollment, custom Root CAs, VPN/DNS proxies, supervision flags, and optional user-supplied STIX2 IOC bundles.
- **M5 — 13-Stage Buyer Checklist, External Importers & Ranked Shop Comparison**
  - Combines automated module results with an interactive 13-stage, 100-point buyer checklist (`BUY` / `NEGOTIATE` / `WALK_AWAY`).
  - Supports drag-and-drop imports (`.ips`, `Analytics-*.ips*`, 3uTools `.txt`/`.html`/`.json`, iMazing `.csv`/`.json`) with serial/IMEI cross-verification.
  - **Ranked Multi-Phone Comparison (`Compare` tab):** Scan multiple iPhones in sequence at a shop counter; devices are ranked automatically `#1 Best -> #N Worst` with 1-click **Inspect Full Report** recall and standalone dated HTML / print-PDF export under `reports/`.

---

## Security & Architecture

- **Loopback Only + Session Token:** FastAPI binds strictly to `127.0.0.1` on an ephemeral port and enforces a per-launch cryptographic `X-Inspector-Token` (`webview.token`) on all `/api/*` routes.
- **Tech Stack:** Python `3.11+`, `pymobiledevice3` (async USB), `FastAPI` + `uvicorn`, `React 19` + `TypeScript` + `Vite`, `PyWebView` desktop shell, and `PyInstaller` (`--onedir`).
- **Offline Demo Mode:** Includes 7 realistic inspection scenarios (including an iPhone 16 Pro 256GB 5-phone shortlist demo) runnable with `--demo`.

---

## Development & Usage (Windows 11 PowerShell)

```powershell
# 1. Create and activate a Python 3.11 virtual environment, then install dependencies
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"

# 2. Build the React + TypeScript frontend (outputs to src/iphone_inspector/web_out)
Push-Location frontend
npm install
npm run typecheck
npm run build
Pop-Location

# 3. Launch desktop window (offline demo or live USB mode)
python -m iphone_inspector --demo
python -m iphone_inspector

# 4. Run headless smoke test
python -m iphone_inspector --demo --smoke-test
```

### Verification & Portable `.exe` Build

```powershell
# Lint, type-check, and unit/API tests
ruff check src tests
pyright src tests
pytest -v

# Build portable --onedir executable -> dist/iPhoneInspector/iPhoneInspector.exe
pyinstaller packaging/iphone_inspector.spec --noconfirm
```

---

## Credits & Licensing

See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and the in-app **Credits & Notices** modal for full open-source attributions (`pymobiledevice3` GPL-3.0, FastAPI, PyWebView, React, TypeScript, Vite, and public iFixit Wiki panic references). Zero source code or binaries are copied or reverse-engineered from closed-source utilities.
