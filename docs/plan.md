# Implementation Plan — `iPhone Inspector`

> Thin, end-to-end verifiable vertical slices. Execute **one slice at a time**, verify with real tool output, scan staged diffs for secrets, and commit after each green slice.

---

### Slice 0 — Repo, Safety & Toolchain Setup (`~20 min`)
- **Goal:** Initialize safe private Git repo, `D:\mcp\venvs\iphone-inspector` Python 3.11 environment, linting/typing/testing toolchain, and attribution scaffold.
- **Files touched:** `.gitignore` (`.env*`, `!.env.example`, `.claude/settings.local.json`, `reports/`, `*.ips`, `build/`, `dist/`, `src/iphone_inspector/web_out/`), `.env.example`, `THIRD_PARTY_NOTICES.md`, `pyproject.toml`, `src/iphone_inspector/__init__.py`, `tests/test_smoke.py`.
- **Tasks:**
  - [x] Run `git init` in `D:\Projects\iphone-inspector` and create `.gitignore` + `.env.example`.
  - [x] Verify ignore rules via `git check-ignore -v .env .claude/settings.local.json reports/test.html sample.ips`.
  - [x] Create Python `3.11` venv via `uv venv --python 3.11 D:\mcp\venvs\iphone-inspector` and install project + dev dependencies (`pymobiledevice3`, `fastapi`, `uvicorn`, `pydantic`, `jinja2`, `pywebview`, `pyinstaller`, `pytest`, `pytest-asyncio`, `ruff`, `pyright`).
  - [x] Create `THIRD_PARTY_NOTICES.md`, `pyproject.toml`, and smoke test.
- **Verification Check:** `ruff check src tests; pyright src tests; pytest -v` passes (`1 passed`).

---

### Slice 1 — Core Read-Only Protocol, Mock Scenarios & `M1` Identity / Region Scam Guard (`~30 min`)
- **Goal:** Establish strict read-only device models/provider abstraction and deterministic region/A-number/MDM scam-guard evaluation.
- **Files touched:** `src/iphone_inspector/core/models.py`, `src/iphone_inspector/core/provider.py`, `src/iphone_inspector/core/mock_provider.py`, `src/iphone_inspector/analyzers/region.py`, `tests/test_region.py`.
- **Tasks:**
  - [x] Define Pydantic models for device identity, battery, panic logs, profiles, and findings (`PASS`, `INFO`, `CAUTION`, `AVOID`, `HARD_STOP`).
  - [x] Define `ReadOnlyDeviceProvider` protocol (zero write/delete/flash methods) and `MockDeviceProvider` with 3 presets (`Clean AU A3293`, `Boosted Battery + Panic`, `Cut-SIM US A3083 Scam`).
  - [x] Implement `analyzers/region.py` rules for `A3293`, `A3292`, `A3294`, `A3083` (`16 Pro`), `15 Pro` equivalents, `LL/A`, `CH/A`, `AE/A`/`AA/A`/`AH/A`/`AB/A`, `KH/A`, `J/A`, `IsSupervised`, plus `checkcoverage.apple.com` and TRCSL `1909` string helpers.
  - [x] Write unit tests covering all 4 A-numbers, region suffixes, and `IsSupervised=True`.
- **Verification Check:** `pytest tests/test_region.py -v; pyright src tests; ruff check src tests`.

---

### Slice 2 — `M2` Deep Battery Forensics, Boost Plausibility & `Wh` Comparator (`~35 min`)
- **Goal:** Compute raw battery capacity ratios, detect boost/reset anomalies, and verify USB-C Power Meter `20% -> 80%` watt-hour math.
- **Files touched:** `src/iphone_inspector/analyzers/battery.py`, `tests/test_battery.py`.
- **Tasks:**
  - [x] Implement raw `AppleSmartBattery` / `IOPMPowerSource` normalizer (`DesignCapacity`, `NominalChargeCapacity`, `AppleRawMaxCapacity`, `CycleCount`, `Voltage`, `InstantAmperage`, `Temperature`, `ManufactureDate`, `Serial`).
  - [x] Implement Settings % gap detector (`>= 10` percentage points) and Boost Plausibility rules (cycle/age mismatches, `ManufactureDate > FirstUseDate`).
  - [x] Implement `Wh` comparator (`E = DesignAh * 3.86 * 0.60 * health * (1.10..1.20)`) with `iPhone 16 Pro` (`3,582 mAh`) & `15 Pro` (`3,274 mAh`) presets.
  - [x] Write unit tests verifying guide reference table (`100% -> 9.1–9.9 Wh`, `80% -> 7.3–7.9 Wh`, `70% -> 6.4–7.0 Wh` within `±0.2 Wh`) and plausibility edge cases.
- **Verification Check:** `pytest tests/test_battery.py -v; pyright src tests; ruff check src tests`.

---

### Slice 3 — `M3` Panic Log Pull (`erase=False` Invariant) & Hardware Fault Decoder (`~35 min`)
- **Goal:** Pull/parse `.ips` panic & reset logs read-only and classify hardware faults using a curated signature database.
- **Files touched:** `src/iphone_inspector/signatures/panic_signatures.json`, `src/iphone_inspector/analyzers/panic.py`, `tests/fixtures/*.ips`, `tests/test_panic.py`.
- **Tasks:**
  - [x] Author `panic_signatures.json` with 12+ well-attributed signatures (`thermalmonitord`, `Missing sensor(s)`, `SMC PANIC`, `AOP PANIC`, `ANS2`/`NAND`, `SEP`, `i2c timeout`, `wlan`/`bluetoothd`, charging/audio flexes).
  - [x] Implement `.ips` JSON + header/panicString parser and 7/30/90-day severity scorer (`0 = Clean`, `1 = Investigate`, `2+ = Hard Stop`).
  - [x] Add `tests/fixtures/` anonymized sample `.ips` files and `tests/test_panic.py` verifying 8+ distinct hardware fault classifications + strict `erase=False` invariant.
- **Verification Check:** `pytest tests/test_panic.py -v; pyright src tests; ruff check src tests`.

---

### Slice 4 — `M4` Security/Profile Audit + `M5` Importers & 100-Point Scoring (`~35 min`)
- **Goal:** Audit iOS configuration profiles/STIX2 IOCs, import external 3uTools/iMazing reports, and compute the weighted 100-point buyer score.
- **Files touched:** `src/iphone_inspector/analyzers/security.py`, `src/iphone_inspector/analyzers/importers.py`, `src/iphone_inspector/analyzers/scoring.py`, `tests/test_security.py`, `tests/test_importers.py`, `tests/test_scoring.py`.
- **Tasks:**
  - [x] Implement `analyzers/security.py` to flag MDM, VPN/DNS proxies, user-installed root CAs, and optional user-supplied STIX2 IOC matches.
  - [x] Implement `analyzers/importers.py` for `.ips` files, 3uTools verification exports (`.txt`/`.html`/`.json`), and iMazing battery exports (`.csv`/`.json`).
  - [x] Implement `analyzers/scoring.py` unifying USB checks + manual 30-min checklist toggles into `0–100` score + `BUY` / `NEGOTIATE` / `WALK_AWAY`.
  - [x] Write full unit tests for all three modules.
- **Verification Check:** `pytest -v; pyright src tests; ruff check src tests`.

---

### Slice 5 — Loopback FastAPI Server (`X-Inspector-Token`) & HTML/Print-PDF Exporter (`~35 min`)
- **Goal:** Expose token-guarded REST + 1 Hz SSE telemetry endpoints and generate self-contained dated HTML/print-PDF reports.
- **Files touched:** `src/iphone_inspector/api/app.py`, `src/iphone_inspector/api/routes.py`, `src/iphone_inspector/reporting/html_report.py`, `src/iphone_inspector/reporting/templates/report.html.j2`, `tests/test_api.py`, `tests/test_reporting.py`.
- **Tasks:**
  - [x] Build FastAPI app enforcing `X-Inspector-Token` on all `/api/*` endpoints, with endpoints for `/api/scan`, `/api/scenarios`, `/api/telemetry/stream` (1 Hz SSE), `/api/battery/wh-check`, `/api/import`, `/api/checklist/score`, `/api/report/export`, `/api/credits`.
  - [x] Build standalone Jinja2 HTML report exporter (`@media print` PDF-ready) saving to gitignored `reports/`.
  - [x] Write API security (`401` without token, `200` with token) and report export tests.
- **Verification Check:** `pytest tests/test_api.py tests/test_reporting.py -v; pyright src tests; ruff check src tests`.

---

### Slice 6 — React + TypeScript + Vite UI & Browser Verification (`~60 min`)
- **Goal:** Build a crisp, high-craft technical English UI covering all 5 modules, live telemetry chart, offline demo mode, drag-and-drop import, checklist, and Credits modal.
- **Files touched:** `frontend/package.json`, `frontend/vite.config.ts` (`outDir: "../src/iphone_inspector/web_out"`), `frontend/src/**`.
- **Tasks:**
  - [x] Scaffold Vite React TypeScript app outputting to `src/iphone_inspector/web_out` (never `./dist`).
  - [x] Build calm diagnostic UI (`impeccable` polish): Device Header + Mode Switcher (USB / Demo / Import), Identity & Region Scam Guard, Battery Forensics + Live 1 Hz Chart + `Wh` Comparator, Panic Log Decoder, Security/MDM Audit, 30-Min Checklist + 100-Pt Score, Export Report, Credits modal.
  - [x] Verify production build and run live browser subagent + Chrome DevTools console/network/a11y inspection against `--demo` server.
- **Verification Check:** `Push-Location frontend; npm run typecheck; npm run build; Pop-Location` + zero console errors / layout issues in live browser audit.

---

### Slice 7 — Live USB `pymobiledevice3` Provider & Hardware Dry-Run (`~30 min`)
- **Goal:** Connect real async `pymobiledevice3` services behind `ReadOnlyDeviceProvider` with defensive iOS 18+ normalization.
- **Files touched:** `src/iphone_inspector/core/usb_provider.py`, `tests/test_usb_provider.py`.
- **Tasks:**
  - [x] Implement `UsbDeviceProvider` using `create_using_usbmux`, `DiagnosticsService.get_battery()`, `CrashReportsManager.pull(..., erase=False)`, and `MobileConfigService.get_profile_list()`.
  - [x] Write mocked async tests verifying graceful partial degradation when optional keys/services are unavailable and confirming `erase=False`.
  - [x] Run 1 live USB inspection dry-run when any iPhone is connected on Windows 11 *(verified live against a physical iPhone 13 on iOS 26.5 via rebuilt `iPhoneInspector.exe`: HTTP 200, 0 warnings, 7 `.ips` logs pulled read-only, 1 Hz USB SSE stream verified)*.
- **Verification Check:** `pytest tests/test_usb_provider.py -v; pyright src tests; ruff check src tests`.

---

### Slice 8 — `PyWebView` Desktop Shell, `PyInstaller --onedir` `.exe` & Release Gate (`~35 min`)
- **Goal:** Package the complete application into a fast `< 2 s` portable `--onedir` Windows executable and run final verification.
- **Files touched:** `src/iphone_inspector/desktop/launcher.py`, `src/iphone_inspector/__main__.py`, `packaging/iphone_inspector.spec`, `README.md`.
- **Tasks:**
  - [x] Implement `desktop/launcher.py` starting loopback FastAPI + `PyWebView` (`edgechromium`) with `webview.token` injection and `--demo` / `--smoke-test` flags.
  - [x] Configure `packaging/iphone_inspector.spec` (`--onedir`, bundling `web_out`, `signatures`, `templates`, `pymobiledevice3` & `webview` data/DLLs; excluding `PyQt5`, `PyQt6`, `PySide6`, `gtk`).
  - [x] Build `.exe` (`pyinstaller packaging/iphone_inspector.spec --noconfirm`), run `.exe --demo --smoke-test`, run full test suite, and perform secret scan + code review gate.
- **Verification Check:** All unit/API/UI checks green, built `.exe` launches cleanly in `--demo --smoke-test` mode, `git status` clean of secrets/artifacts.

---

### Slice 9 — Bug Fixes, Deep Audit & v1.1 Features (`~60 min`)
- **Goal:** Resolve all 6 audited bugs + edge-case findings, deliver 5 v1.1 capabilities, and complete independent end-to-end + frozen `.exe` verification.
- **Tasks:**
  - [x] Fix Bug #1 (`usb_provider.py` + `region.py`): Remove false `CARRIER_LOCK_RISK` on unlocked activated USB iPhones + add integration test.
  - [x] Fix Bug #2 (`App.tsx`): Clear stale Demo `Settings %` when switching to `USB` mode and prompt clearly.
  - [x] Fix Bug #3 (`usb_provider.py` + `routes.py` + `LiveTelemetryChart.tsx`): Persistent single-session USB 1 Hz SSE stream, wired `detect_frozen_telemetry()`, and bounded SSE error handling.
  - [x] Fix Bug #4 & v1.1 #3 (`region.py` + `battery.py` + `BatteryTab.tsx`): Full iPhone 12–16 presets (`iPhone14,5` = `3,227 mAh`), device `DesignCapacity` fallback, and human-readable color decoder.
  - [x] Fix Bug #5 (`routes.py` + `App.tsx` + `ChecklistImportTab.tsx`): Reset manual checklist & import correlation on device/scenario change, and return `{ wh_check, buyer_score }` from `/api/battery/wh-check`.
  - [x] Fix Bug #6 & Audit Hardening (`region.py` + `battery.py` + `usb_provider.py`): `ZA/A` A-number guard, bare `RegionInfo` suffix normalization, centi-Kelvin temp + bytes `ManufactureDate` decoding, and `ProfileManifest` merge.
  - [x] Implement v1.1 #1, #2, #4, #5: Model prefix decoder (`M`/`F`/`N`/`P`/`3`), manual A-number confirmation (`/api/region/a-number` + UI), `25+` panic signatures + fixtures, and `Apple Mobile Device Service` pre-flight + `/api/report/open`.
  - [x] Run full verification gates (`ruff`, `pyright`, `pytest`, `tsc`, `vite build`, live browser audit, frozen `.exe` `--smoke-test` + `--no-window` USB `/api/scan` probe).
- **Verification Check:** All backend, frontend, live browser, and frozen `.exe` USB + demo checks pass with zero errors.

---

### Slice 10 — v1.2 Auto A-Number, No-Meter Battery Forensics, Session Compare & UI Polish (`~60 min`)
- **Goal:** Eliminate unnecessary `A_NUMBER_MISSING` cautions via safe `(ProductType, RegionInfo)` inference, add laptop-only battery verification (`Analytics-*.ips*` cross-check, `LifetimeData`/`BatteryCellDisconnectCount`, live USB coulomb-counter), add Session Compare, and polish the Operate-mode UI.
- **Tasks:**
  - [x] Extend `models.py`, `region.py` (auto A-number inference keeping `ZP/A`/`ZA/A` guarded + storage tier check), `battery.py` (`LifetimeData` & disconnect count), and add `analyzers/analytics_battery.py` (`Analytics-*.ips*` parser & multi-day boost detector).
  - [x] Wire USB `Analytics-*.ips*` pull (`erase=False`), enrich `mock_provider.py`, add `analytics_ips` support to `importers.py`, add `/api/history` session comparison, and update `report.html.j2`.
  - [x] Polish Operate-mode frontend (`styles.css`, `App.tsx`, `OverviewTab.tsx`, `IdentityTab.tsx`, `BatteryTab.tsx`, `LiveTelemetryChart.tsx` coulomb counter, `PanicTab.tsx`, `SessionCompareTab.tsx`).
  - [x] Run full test suite (`ruff`, `pyright`, `pytest -v`, `tsc --noEmit`, `vite build`), live browser subagent audit, and PyInstaller `--onedir` `.exe` verification, then commit locally.
- **Verification Check:** All unit/API/UI/browser checks pass with zero console errors, rebuilt `.exe` passes `--demo --smoke-test` and non-demo USB `/api/scan` probe.

---

### Slice 11 — v1.3 Complete 16 Pro 256GB Region Matrix, Target Spec Guard & Ranked 5-Phone Recall (`~45 min`)
- **Goal:** Encode the full Tier 1/Tier 2/Verify/Avoid iPhone 16 Pro region matrix, add automatic 256GB/MAC/IMEI2/DesignCapacity guards, rank session devices `#1 -> #N` with full M1–M5 recall (`/api/history/{id}/load`), and add 4 realistic iPhone 16 Pro 256GB demo scenarios.
- **Tasks:**
  - [x] Expand `models.py`, `usb_provider.py`, `region.py`, and `battery.py` with full Tier 1–Avoid regions, `WIFI_BT_MAC_MISSING`, `IMEI2_MISSING_ESIM_RISK`, `BATTERY_DESIGN_CAPACITY_MISMATCH`, and `target_profile="iphone16pro_256"`.
  - [x] Add 4 iPhone 16 Pro 256GB demo scenarios (`mock_provider.py`), ranked session history + `POST /api/history/{id}/load` (`routes.py`), and `report.html.j2` region tier display.
  - [x] Add Target Profile selector (`App.tsx`), Region Tier badge (`IdentityTab.tsx`), and Ranked Comparison + "Load 5-Phone Demo Shortlist" + "Inspect Full Report" (`SessionCompareTab.tsx`).
  - [x] Update tests, verify `ruff`, `pyright`, `pytest`, `tsc`, `vite build`, browser audit, rebuilt `.exe`, and commit locally.

---

### Slice 12 — v1.4 Shop-Counter UX & Carryover Safety Hardening (`~30 min`)
- **Goal:** Eliminate manual battery/receipt carryover across USB scans, isolate USB vs Demo shortlists, separate M3/M4 status, elevate battery discrepancy & charge-test visibility, and support `600×560` Windows snap layouts.
- **Tasks:**
  - [x] Apply reviewed shop-counter UX patch (`App.tsx`, `OverviewTab.tsx`, `BatteryTab.tsx`, `LiveTelemetryChart.tsx`, `SessionCompareTab.tsx`, `batteryEvidence.ts`, `styles.css`, `launcher.py`).
  - [x] Run `ruff`, `pyright`, `pytest` (`105` passed), `tsc --noEmit`, `vite build`, and multi-viewport browser QA (`1280×800` + `640×600`) with zero console errors.
  - [x] Rebuild `iPhoneInspector.exe`, verify `--demo --smoke-test` (`SMOKE_EXIT=0`) and live `--no-window` USB probe (`404`), clean `reports/`, and commit locally on `main`.

---

### Slice 13 — v1.4 Custom Branding, UI Polish, Design System & Flagship README (`~30 min`)
- **Goal:** Generate custom desktop app icon + multi-size Windows `.ico`, wire favicon/brand icon across React + FastAPI + PyInstaller `.spec`, fix `Module & code` underscore wrapping + `<740px` static topbar, author `docs/DESIGN.md`, capture live UI showcase screenshot, write flagship `README.md`, rebuild `.exe`, and release `v1.4.0` on GitHub.
- **Tasks:**
  - [x] Generate & crop clean squircle `assets/icon.png`, `packaging/icon.ico`, `frontend/src/assets/app-icon.png`, `frontend/public/icon.png`, and `frontend/public/favicon.ico`, and wire into `app.py`, `index.html`, `App.tsx`, `styles.css`, and `iphone_inspector.spec`.
  - [x] Fix `Module & code` `<wbr />` breaks (`OverviewTab.tsx`) and static `<740px` topbar (`styles.css`), author `docs/DESIGN.md`, and verify via `ruff`, `pyright`, `pytest` (`105` passed), `tsc`, `vite build`, and live browser QA (`1280×800` + `640×600`, `0` console/404 errors).
  - [x] Write flagship `README.md` with real `docs/assets/compare-shortlist.png`, rebuild `.exe` with native icon, re-verify `--smoke-test` & live USB probe, commit locally, push `main`, and push `v1.4.0` tag.

---

### Slice 14 — v1.5 Real-Hardware Telemetry Fixes, Persistent Edge-to-Edge Charge Test, Hover InfoTips & AI Audit Export (`~45 min`)
- **Goal:** Fix real iPhone 13 telemetry bugs discovered over live USB (`LifetimeData` glitch spike inversion, iOS hardware/storage/baseband/charger extraction, iPhone 13 color map), lift Charge Test state to persist across tab switches with edge-to-edge SoC integration + accuracy guidance, add accessible `ⓘ` InfoTips + priority highlighting, and export complete AI-ready JSON (`POST /api/report/export-json`) + HTML reports.
- **Tasks:**
  - [x] Extend `models.py`, `battery.py`, `usb_provider.py`, and `region.py` with `_decode_lifetime_temperature_c` glitch filtering, rich `BatteryData`/`ChargerData`/`WeightedRa` registers, `com.apple.disk_usage` free/capacity data, hardware/baseband/carrier fields, `ChargeTestSummary`, and iPhone 13 color names.
  - [x] Add `apple_raw_current_capacity_mah` SSE streaming, `POST /api/report/export-json`, Charge Test embedding in `report.html.j2`, and `.json`/`.html` path-confined opening (`routes.py`, `html_report.py`).
  - [x] Lift `useChargeTest` hook into `App.tsx` with persistent sidebar live pill + edge-to-edge SoC projection, add `<InfoTip>` tooltips + `priority-card` styling across all modules, and add "Export AI Audit JSON" buttons.
  - [x] Verify `ruff`, `pyright`, `pytest` (`106` passed), `tsc --noEmit`, `vite build`, live connected iPhone 13 USB end-to-end audit (`D17AP`, `97.7%` capacity, `WeightedRa=166`, `life_max_t=null`), live Browser QA (Charge Test persistence + InfoTip positioning), rebuilt `.exe`, and local commit on `main`.

---

### Slice 15 — v1.6 Realistic 2-Year Optimum Benchmark, Arbitrary-Count Shop Batch Compare, 16 Pro Checklist & Apple UI Polish (`~35 min`)
- **Goal:** Benchmark any inspected iPhone against realistic ~2-year used targets (`>=85–88%` BMS health, `<=450` cycles, `<=250` WeightedRa, `<=45 °C` peak temp, `0` disconnects/panics, AU/SG/NZ/UK/EU/JP/KR green), support arbitrary shop batch sizes (`50` history slots + direct Compare USB scan), update M5 manual stages for iPhone 16 Pro physical checks, and apply Apple-grade translucent/hairline UI polish.
- **Tasks:**
  - [x] Create `benchmark.py` (`evaluate_optimum_benchmark`), update `scoring.py` stages (`Auto-Brightness`, `Manual Analytics & VPN`, `Camera Control & Action Button`), extend `routes.py` + `html_report.py` + `report.html.j2`, and expand `session_history` capacity to `50` with `benchmark_fit_pct` and `weighted_ra` ranking tie-breakers.
  - [x] Render the **2-Year Used Optimum Benchmark** card on `OverviewTab.tsx`, shop batch triage + direct USB scan on `SessionCompareTab.tsx`, and Apple-grade frosted topbar + elevated card styling in `styles.css`.
  - [x] Verify `tests/test_benchmark.py` + full suite (`113` passed, `ruff` 0, `pyright` 0, `tsc` 0, `vite build` 0), Browser QA (`1280×800` & `640×600`, `0` errors), rebuilt `iPhoneInspector.exe` `--demo --smoke-test`, and local commit on `main`.

---

### Slice 16 — v1.7 Deep iOS Analytics Forensics, Step-by-Step Guided Flow & Whole Session AI Export (`~30 min`)
- **Goal:** Extract extended `Analytics-*.ips` hardware/battery forensics beyond panic logs (`MinimumFCC`, `MaximumQmax`/`MinimumQmax`, `WeightedRa`, `TotalOperatingTime`, pack voltage bounds, unexpected shutdowns, thermal mitigations, and nested `/Retired` USB log discovery), display them in M2 & Compare, add a 7-step guided footer (`Overview -> Compare`), and add unified `Export Whole Report (HTML + AI JSON)` inside Compare.
- **Tasks:**
  - [x] Extend `AnalyticsBatterySnapshot` (`models.py`), `analytics_battery.py` (extended NDJSON parsing + `ANALYTICS_OPERATING_TIME_RESET`, `ANALYTICS_UNEXPECTED_SHUTDOWN`, `ANALYTICS_HIGH_IMPEDANCE`), `usb_provider.py` (`ls("/", depth=3)`), `whole_report.html.j2`, `html_report.py`, and `routes.py` (`POST /api/report/export-whole`).
  - [x] Add extended Analytics columns (`BatteryTab.tsx`), Analytics cross-check + **Export Whole Report (HTML + AI JSON)** panel (`SessionCompareTab.tsx`), and 7-step guided footer bar (`App.tsx`, `styles.css`).
  - [x] Verify `tests/test_analytics_battery.py` + `tests/test_api.py` (`114` passed, `ruff` 0, `pyright` 0, `tsc` 0, `vite build` 0), Browser QA (`Step 1 -> Step 7`, Whole Export HTML + JSON), rebuilt `iPhoneInspector.exe --demo --smoke-test`, and local commit on `main`.

---

## Candidate Project Skills (Earned Only)
*Create `.agents/skills/<name>/SKILL.md` only after the pattern repeats twice:*
- `add-panic-signature` — Adding/verifying new `.ips` panic fixtures and signature rules.
- `pyinstaller-exe-release` — Rebuilding Vite `web_out` + PyInstaller `--onedir` bundle + `.exe` smoke check.

## Risks & Open Questions
- **iOS 18+ Key Drift:** Validate `UsbDeviceProvider` against a real iPhone via one live dry-run before shop day (graceful fallbacks keep M1/M3/M5 working even if one key shifts).
- **Private GitHub Repo Remote:** Ready to push only after all slices pass and you explicitly confirm creating/pushing to your private GitHub repository.

## Next Up
After approving this plan, open `D:\Projects\iphone-inspector` in a new Antigravity window/chat and run **"Start Slice 0 from docs/plan.md"** (or reply here to begin Slice 0 immediately).
