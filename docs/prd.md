# Product Requirements Document (PRD) — `iPhone Inspector`

- **Status:** Approved v1
- **Project Root:** `D:\Projects\iphone-inspector`
- **Python Virtual Environment:** `D:\mcp\venvs\iphone-inspector` (Python `3.11` via `uv`)
- **Distribution:** Private GitHub repository + standalone Windows 11 x64 `.exe`
- **Attribution Policy:** Full open-source credits and license notices (`THIRD_PARTY_NOTICES.md` + in-app Credits view)

---

## 1. Problem Statement & Goals

### Problem Statement
Used iPhone buyers in Sri Lanka face multi-layered hardware, regional, and software scams that cannot be caught by any single off-the-shelf check:
- **Regional & Physical SIM Scams:** US `LL/A` (`A3083`) eSIM-only units modified via CNC frame cutting or housing swaps with aftermarket SIM flexes; China mainland (`CH/A`) / Hong Kong / Macao (`A3294`) dual-SIM units lacking eSIM and (for `CH/A`) permanently blocking FaceTime Audio / Group FaceTime; UAE variants with regional FaceTime activation quirks.
- **Battery Boost & Swap Scams:** BMS chip reprogramming/resets causing iOS Settings, 3uTools, and iMazing to report inflated health (e.g., 99–100%) or artificially low cycle counts.
- **Hidden Hardware & Liquid Damage:** Swapped aftermarket LCD/OLED panels, failing TrueDepth/Face ID flexes, micro-soldered logic boards, and intermittent kernel panics (`panic-full*.ips`) that sellers hide by factory-resetting or omitting logs.
- **Lock & Security Traps:** MDM / remote supervision profiles, untrusted root certificates, or compromised configurations, plus fake or outdated printed "doctor" / 3uTools screenshots.

### Goals
1. Provide a **strictly read-only**, zero-risk USB inspection tool for Windows 11 that safely connects to any seller's iPhone using standard "Trust This Computer" pairing (no Developer Mode required for core checks).
2. Automate device identity extraction, regional scam-guard evaluation, raw `AppleSmartBattery` forensics, live 1 Hz charging telemetry, USB-C Power Meter watt-hour (`Wh`) verification, `panic-full` / `ResetCounter` hardware fault decoding, and configuration profile / MDM auditing.
3. Combine automated USB telemetry with an interactive 30-minute buyer inspection checklist, offline/import correlation (`.ips`, 3uTools, iMazing exports), and a tamper-evident dated HTML/PDF report tied to the device's IMEI and Serial.

---

## 2. Target Users & Operating Environment

- **Primary User:** Personal iPhone buyer / EE undergraduate (Maduka) performing live pre-purchase inspections in Sri Lankan retail shops and post-purchase verification within the checking warranty window.
- **Host Environment:** Windows 11 x64 laptop (Lenovo ThinkPad X1 Carbon Gen 10) with official `Apple Mobile Device Service` (`19.4.0.10`) and `usbaapl64.inf` USB drivers installed. Repo and Python `3.11` venv live on `D:\` to preserve constrained `C:\` disk space.
- **Target Devices:** All iPhones running iOS 15–18+, with dedicated hardware presets and grading bands for:
  - **iPhone 16 Pro (`iPhone17,1`)** — `3,582 mAh` design capacity, `A3293` (Global/AU/SG/EU/UK/KR), `A3292` (CA/JP/AE), `A3294` (CN/HK/MO), `A3083` (US/PR)
  - **iPhone 15 Pro (`iPhone16,1`)** — `3,274 mAh` design capacity, `A3102`, `A3101`, `A3104`, `A2848`
- **Operating Constraints:** Must work offline at retail shops (no required internet dependency during core USB inspection), with optional one-click copy helpers for `checkcoverage.apple.com` and TRCSL SMS `1909`.

---

## 3. v1 Scope & Acceptance Criteria

### Module 1 (`M1`) — USB Device Identity, Region & Scam Guard
Connects over USB via `pymobiledevice3.lockdown.create_using_usbmux(connection_type="USB", autopair=True)` to pull:
- `ProductType`, `ModelNumber` (part code + A-number mapping), `RegionInfo`, `SerialNumber`, `InternationalMobileEquipmentIdentity` (`IMEI` / `IMEI2`), `TotalDiskCapacity`, `DeviceColor`, `ProductVersion`, `BuildVersion`, `ActivationState`, `IsSupervised`, `WiFiAddress`, `BluetoothAddress`, and SIM/carrier lock indicators.
- **Automated Regional & Lock Rules:**
  - `A3083` / `LL/A` → **AVOID** (eSIM-only / CNC SIM-cut & housing-swap scam risk; US carrier-lock risk).
  - `A3294` / `CH/A` / HK-Macao → **AVOID** (No eSIM hardware; `CH/A` permanently blocks FaceTime Audio / Group FaceTime / Links & restricts global Apple Intelligence).
  - `AE/A`, `AA/A`, `AH/A`, `AB/A` → **CAUTION** (Verify FaceTime activation with Sri Lankan SIM after full erase).
  - `KH/A` (South Korea) & `J/A` (Japan) → **INFO** (Verify shutter sound mute with local SIM + Silent Mode).
  - `IsSupervised == True` → **HARD STOP** (MDM / organization supervision active).
- **Cross-Check Helpers:** Prompt to compare iOS `About` A-number vs physical USB-C port engraving vs 3uTools sales region, plus one-click copy buttons for `checkcoverage.apple.com` and TRCSL `IMEI <15-digit>` (`1909`).

**Acceptance Criteria:**
- Renders complete identity payload and deterministic `PASS` / `CAUTION` / `AVOID` / `HARD STOP` badges in `< 3 s` for a connected device or mock payload.
- Unit tests verify all four iPhone 16 Pro A-numbers (`A3293`, `A3292`, `A3294`, `A3083`), regional suffixes (`LL/A`, `CH/A`, `ZP/A`, `X/A`, `KH/A`, `J/A`, `AE/A`), and `IsSupervised=True`.

---

### Module 2 (`M2`) — Deep Battery Forensics, Boost Plausibility & Watt-Hour Comparator
Reads raw `AppleSmartBattery` / `IOPMPowerSource` telemetry via async `DiagnosticsService.get_battery()` / `ioregistry()`:
- Extracts `DesignCapacity`, `NominalChargeCapacity`, `AppleRawMaxCapacity`, `AppleRawCurrentCapacity`, `CycleCount`, `Voltage`, `InstantAmperage`, `Temperature`, `Serial`, and `ManufactureDate`.
- Computes `NominalRatio = NominalChargeCapacity / DesignCapacity * 100` and `RawRatio = AppleRawMaxCapacity / DesignCapacity * 100`, flagging `>= 10` percentage-point discrepancies against user-entered iOS Settings Battery Health %.
- **Boost Plausibility Engine:** Flags impossible/suspicious patterns (e.g., `99–100%` health at `> 400` cycles; `100%` & `< 20` cycles on a 2-year-old device without documented replacement; `ManufactureDate` newer than phone first-use date).
- **USB-C Power Meter Wh Comparator:** Calculates expected `20% -> 80%` energy using `E = DesignAh * 3.86V * 0.60 * health * (1.10..1.20)`, accepts actual measured `Wh` input, and outputs estimated true battery health % vs claimed %.
- **Live 1 Hz Telemetry Stream:** Streams live `Voltage (mV)`, `Current (mA)`, `Power (W)`, `Temperature (°C)`, and `SoC (%)` over SSE/WebSocket; alerts if charging values stay frozen/unresponsive.

**Acceptance Criteria:**
- Unit tests match the buyer's guide `Wh` table for iPhone 16 Pro (`100% -> 9.1–9.9 Wh`, `80% -> 7.3–7.9 Wh`, `70% -> 6.4–7.0 Wh`) within `±0.2 Wh`.
- Plausibility engine triggers deterministic flags across all tested edge cases.
- Live 1 Hz telemetry updates smoothly without blocking FastAPI request handling.

---

### Module 3 (`M3`) — Automated Crash & Panic Log Pull + Hardware Fault Decoder
- Pulls diagnostic logs strictly read-only via `CrashReportsManager.pull(..., erase=False, match=r"(?i)(panic-full|ResetCounter|JetsamEvent).*\.(ips|synced|panic)")`.
- **Hard Invariant:** `erase=False` is enforced in code and verified by automated tests; zero delete/clear methods exist.
- Parses `.ips` JSON header + `panicString` against a curated, versioned signature database (`signatures/panic_signatures.json`, citing public iFixit Wiki & open Apple kernel panic references) covering `thermalmonitord` / `Missing sensor(s)`, `SMC PANIC`, `AOP PANIC`, `ANS2`/`NAND`, `SEP`, `i2c timeout`, `wlan`/`bluetoothd`, charging/audio flexes, and iPhone 15/16 Pro patterns.
- Summarizes `panic-full` counts across `7 / 30 / 90` days with verdict (`0 = Clean`, `1 = Investigate`, `2+ recent = Hard Stop`), probable hardware subsystem, and raw excerpt viewer.

**Acceptance Criteria:**
- USB pull path never invokes crash-log deletion/erasure.
- Offline `.ips` parser correctly classifies at least 8 distinct hardware panic signature fixtures in automated `pytest` checks.

---

### Module 4 (`M4`) — Security, Configuration Profiles & MVT-Style Indicator Audit
- Reads installed configuration profiles via `MobileConfigService.get_profile_list()`.
- Flags MDM enrollment payloads, custom VPN/DNS proxy configurations, user-installed/untrusted root CA certificates, and supervision profiles.
- Supports optional offline MVT-style IOC / stalkerware indicator scanning against user-supplied STIX2 IOC files on pulled logs and profile payloads (strictly read-only, no bundled proprietary feeds).

**Acceptance Criteria:**
- Profile analyzer flags MDM, VPN/DNS, and Root CA payloads in unit tests; clean devices report zero active risk profiles.

---

### Module 5 (`M5`) — 30-Minute Buyer Checklist, Offline/Import Mode & Report Export
- **Offline Demo Mode:** Built-in realistic mock scenarios (`Clean AU A3293 16 Pro`, `Boosted Battery + Panic 16 Pro`, `Cut-SIM US A3083 Scam`) allowing full UI/workflow testing without a physical iPhone.
- **Drag-and-Drop Import Mode:** Parses standalone `.ips` files, exported 3uTools verification reports (`.txt` / `.html` / `.json`), and iMazing battery exports (`.csv` / `.json`) to cross-correlate against live or demo telemetry.
- **Interactive 30-Min Shop Checklist & 100-Point Score:** Tracks all inspection stages (Physical/LCI/Screws, Region/TRCSL, Parts History, Battery Lab, Panic Logs, Laptop Scan, Apple Diagnostics, Live Erase & Online Activation, OLED/Touch/Face ID, Cameras/Audio/Sensors, SIM/Connectivity, USB-C/Drain, Written Invoice), auto-filling USB-verified items and computing a weighted `0–100` score + verdict (`BUY`, `NEGOTIATE`, `WALK AWAY`).
- **Dated Report Export:** Generates a self-contained single-file HTML report (with `@media print` CSS for PDF export) stamped with timestamp, Device Model, Serial, IMEI, telemetry/panic/profile findings, checklist score, and open-source attributions, saved locally under gitignored `reports/`.

**Acceptance Criteria:**
- Offline demo mode renders all 5 modules with zero USB hardware attached.
- Drag-and-drop successfully imports `.ips`, 3uTools, and iMazing sample fixtures.
- Exported HTML opens standalone in any browser with clean print-to-PDF layout.

---

## 4. Explicit Non-Goals (Out of Scope)

- **Zero Write/Destructive Operations:** No flashing, restoring, erasing, NVRAM editing, jailbreaking, iCloud/MDM bypassing, or deleting crash/analytics logs on any iPhone.
- **No Reverse Engineering:** Zero decompilation or copying from closed-source binaries (`iDeviceLogAnalyzer`, `3uTools`, `iMazing`).
- **No External Telemetry / Auto-Uploads:** Device Serial/IMEI never leave localhost automatically.
- **No Ex-Factory Server Replacement:** Does not attempt to replicate Apple's private factory part-serial database; designed to pair cleanly alongside 3uTools, iMazing, and built-in Apple Diagnostics.

---

## 5. Functional & Non-Functional Requirements

| Category | Requirement |
| :--- | :--- |
| **Tech Stack** | Python `3.11` (`D:\mcp\venvs\iphone-inspector`), `pymobiledevice3` (async USB), `FastAPI` + `uvicorn`, React + TypeScript + Vite UI, `PyWebView` desktop shell, `PyInstaller` packaging. |
| **Device Safety** | Strict `ReadOnlyDeviceProvider` interface exposing zero write/delete/flash primitives; `erase=False` enforced on `CrashReportsManager.pull`. |
| **Local Security** | FastAPI binds strictly to `127.0.0.1` on an ephemeral port with a per-launch cryptographic session token (`X-Inspector-Token` / `webview.token`) blocking cross-origin/CSRF calls; `.gitignore` excludes `reports/`, `*.ips`, `.env*` (`!.env.example`), `.claude/settings.local.json`. |
| **Performance** | Initial USB scan `< 5 s`; panic log pull `< 10 s`; `.exe` cold startup `< 6 s`; Vite builds into `src/iphone_inspector/web_out` (avoiding PyInstaller `./dist` collision) and PyInstaller excludes unused GUI toolkits (`PyQt5`, `PyQt6`, `PySide6`, `gtk`). |
| **UI / UX Craft** | Calm, high-contrast diagnostic dashboard (`impeccable` quality) with clear Pass / Caution / Hard Stop hierarchy, readable on a 14" laptop screen in bright shop lighting. |
| **Licensing & Credits** | `THIRD_PARTY_NOTICES.md` and in-app Credits modal attributing `pymobiledevice3` (GPL-3.0), FastAPI (MIT), PyWebView (BSD-3), React/Vite (MIT), and public panic signature sources (iFixit Wiki). |

---

## 6. Risks, Assumptions & Open Questions

### Risks & Mitigations
- **iOS 18+ `AppleSmartBattery` / IORegistry Key Drift:** Different iOS versions may nest or rename battery keys → mitigate with defensive multi-key normalization, graceful partial rendering, and a live iPhone dry run prior to shop use.
- **Python 3.14 Wheel Compatibility:** `pythonnet` / `pywebview` native wheels lag bleeding-edge Python 3.14 → mitigate by pinning Python `3.11` (`uv venv --python 3.11 D:\mcp\venvs\iphone-inspector`).
- **PyInstaller Packaging Gaps:** Missing dynamic imports or WebView2 loader DLLs → mitigate with an explicit `pyinstaller.spec`, `hook-webview`, and an automated `.exe` smoke test.

### Assumptions
- User's Windows 11 laptop retains its verified `Apple Mobile Device Service` (`19.4.0.10`) and `usbaapl64.inf` driver installation.
- At the shop, the seller unlocks the phone and accepts **"Trust This Computer"** for the USB connection.

### Resolved Decisions
1. **UI Language Preference:** Pure technical English (1:1 alignment with iOS Settings, 3uTools, and iMazing terminology).
2. **Windows `.exe` Distribution Mode:** PyInstaller `--onedir` portable folder (`< 2 s` cold startup, minimal Windows Defender false positives).

---

## 7. v1.1 Scope Additions & Audit Hardening
- **Model Number Prefix Decoder (`M1`):** Decode first-letter model prefixes (`M` Brand New Retail, `F` Apple Certified Refurbished, `N` Apple Replacement Unit, `P` Personalized/Engraved, `3` Store Demo Unit).
- **Manual A-Number Confirmation (`M1`):** Allow confirming the physical A-number engraved inside the USB-C port / `Settings -> About` when iOS `lockdownd` omits `RegulatoryModelNumber`, updating `M1` and buyer score immediately.
- **Device Color Decoder & iPhone 12–16 Presets (`M1` & `M2`):** Decode raw Apple `DeviceColor` / `EnclosureColor` identifiers into human-readable names and cover iPhone 12, 13, 14, 15, and 16 battery presets with fallback to the connected device's actual `DesignCapacity`.
- **Expanded Curated Panic Signatures (`M3`):** Expand `signatures/panic_signatures.json` to `25+` public hardware fault signatures (Camera ISP, NFC/Stockholm, PMU, Display/Backlight PMU, MikeyBus, SIO, `watchdogd`, `AOP_EXC`, iBoot, Pearl/Face ID, Baseband, AGX GPU).
- **Windows Apple USB Service Pre-Flight & Report Open/Reveal (`M5`):** Surface non-blocking `Apple Mobile Device Service` readiness in `/api/health` + UI, and allow opening or revealing exported reports strictly confined inside `reports/`.

---

## 8. v1.2 Scope Additions (No-Meter Battery Forensics, Auto A-Number & Operate-Mode Polish)
- **Unambiguous Auto A-Number Inference & Storage Tier Check (`M1`):** Infer regulatory A-number automatically when `(ProductType, RegionInfo)` maps unambiguously (e.g., `iPhone14,5 + LL/A` -> `A2482`, `iPhone17,1 + X/A` -> `A3293`) while keeping `ZP/A` and `ZA/A` explicitly guarded for manual/engraving confirmation; normalize storage capacity to standard Apple tiers (`64–1024 GB`) and flag anomalous NAND capacities.
- **Deep `BatteryData.LifetimeData` & Disconnect Count Forensics (`M2`):** Extract `BatteryCellDisconnectCount`, `TotalOperatingTime`, lifetime temperature/pack-voltage extremes, charger `AdapterDetails.Watts`, and `GasGaugeFirmwareVersion` to catch cell/BMS tampering without external meters.
- **Automated iOS `Analytics-*.ips*` Battery Pull & Multi-Day Cross-Check (`M2` & `M3`):** Read-only (`erase=False`) pull of up to 3 recent `Analytics-*.ips*` logs over USB to extract `last_value_MaximumCapacityPercent`, `CycleCount`, `MaximumFCC`, `NominalChargeCapacity`, and `AverageTemperature`, auto-populating Settings % when omitted and detecting multi-day cycle drops or health jumps.
- **Laptop-Only Live USB Coulomb-Counter Charge Test (`M2`):** Client-side time integration of `∫ I(t) dt` (`mAh`) and `∫ V(t)·I(t) dt` (`Wh`) across live 1 Hz USB telemetry ticks (`ΔSoC >= 3–5%`) to estimate real battery capacity without an external hardware USB-C power meter (collapsing the optional hardware Wh meter section cleanly).
- **Session Device Comparison & Operate-Mode UI Polish (`M5`):** Maintain an in-memory session comparison table (`Compare` tab) across multiple inspected phones, add Overview quick shop actions + worst-first severity sorting/filtering, and refine Operate-mode UI hierarchy.

---

## 9. v1.3 Scope Additions (Complete 16 Pro 256GB Region Matrix, Target Spec Guard & 5-Phone Ranked Shortlist)
- **Full Tiered Region Matrix (`M1`):** Classify Tier 1 Best (`X/A`, `B/A`, `ZD/A`, `DN/A`, `D/A`, `F/A`, `QL/A`, `QN/A`, `FD/A`, `C/A`, `VC/A`, `MY/A`, `TH/A`, `VN/A`, `TA/A`, `HN/A`, `PP/A`, `ID/A`, and verified `ZA/A`), Tier 2 Acceptable (`KH/A`, `J/A`, `E/A`, `BZ/A`, `LZ/A`, EU single-country codes, verified `ZP/A`), Verify (`TU/A`, unverified `ZP/A`/`ZA/A`), and Avoid (`LL/A` 14+, `CH/A`, `AE/A`/`AA/A`/`AH/A`/`AB/A`, `RU/A`/`RM/A`, and `A3294`/`A3104`/`A3083`/`A2848`).
- **Automatic Hardware & Target 256GB Spec Guard (`M1` & `M2`):** Detect missing lockdown Wi-Fi/BT MAC (`WIFI_BT_MAC_MISSING`), missing `IMEI2` on iPhone 16 series (`IMEI2_MISSING_ESIM_RISK`), `3...` store demo units (`AVOID`), battery design-capacity mismatch vs Apple preset (`BATTERY_DESIGN_CAPACITY_MISMATCH`), and `target_profile="iphone16pro_256"` model/storage enforcement.
- **Ranked 5-Phone Comparison & Full Report Recall (`M5`):** Automatically rank inspected session devices `#1 Best` -> `#N Worst`, add curated iPhone 16 Pro 256GB demo shortlist scenarios, and add `POST /api/history/{id}/load` so clicking **Inspect Full Report** reloads any shortlisted phone's full M1–M5 diagnostics.
