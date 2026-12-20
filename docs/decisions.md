# Architecture Decision Records — `iPhone Inspector`

## ADR-001 — Python 3.11 Virtual Environment on `D:\`
- **Date:** 2026-12-20
- **Status:** Accepted
- **Decision:** Pin Python `3.11` via `uv` at `D:\mcp\venvs\iphone-inspector` instead of using global Python `3.14` or creating `.venv` inside `C:\`.
- **Rationale:** Global `C:\` drive space is constrained, and `pythonnet` / `pywebview` native Windows wheels lag bleeding-edge Python `3.14`. Keeping the environment on `D:\` ensures reliable wheel installs and keeps `C:\` clean.
- **Alternatives Considered:** Global Python `3.14` (rejected due to wheel risk); in-repo `.venv` (less consistent across clean rebuilds).

## ADR-002 — Strictly Read-Only `pymobiledevice3` Adapter & Clean-Room Attribution
- **Date:** 2026-12-20
- **Status:** Accepted
- **Decision:** Build on open-source `pymobiledevice3` wrapped behind a `ReadOnlyDeviceProvider` protocol that exposes zero write/delete/flash methods and hardcodes `CrashReportsManager.pull(..., erase=False)`. Use curated public panic signatures (iFixit Wiki / open Apple references) with full open-source credits in `THIRD_PARTY_NOTICES.md`.
- **Rationale:** Guarantees zero risk to a seller's iPhone during inspection and avoids any reverse-engineering or copying of closed-source utilities (`iDeviceLogAnalyzer`, `3uTools`, `iMazing`).
- **Alternatives Considered:** `libimobiledevice` CLI subprocesses (less ergonomic for iOS 17/18+ `DiagnosticsService` / async telemetry); wrapping closed binaries (rejected).

## ADR-003 — Loopback FastAPI + Vite React UI (`web_out`) + PyWebView `--onedir` Bundle
- **Date:** 2026-12-20
- **Status:** Accepted
- **Decision:** Pair a token-protected loopback (`127.0.0.1`) FastAPI backend with a React + TypeScript + Vite frontend outputting to `src/iphone_inspector/web_out`, hosted inside `PyWebView` (`edgechromium`) and packaged with PyInstaller `--onedir`.
- **Rationale:** Delivers modern responsive diagnostics, charts, and print-ready HTML/PDF reports while avoiding PyInstaller `./dist` folder collisions (`web_out`), yielding `< 2 s` cold startup and fewer Windows Defender false positives than `--onefile`.
- **Alternatives Considered:** PySide6 native Qt UI (heavier bundle, slower styling); PyInstaller `--onefile` (slower `6–10 s` temp extraction startup).

## ADR-004 — Pure Technical English UI
- **Date:** 2026-12-20
- **Status:** Accepted
- **Decision:** Use pure technical English across all UI labels, badges, and exported reports.
- **Rationale:** Matches iOS Settings (`Parts & Service History`, `Analytics Data`, `Cycle Count`), 3uTools, and iMazing terminology 1:1 during live shop cross-checks.
- **Alternatives Considered:** Bilingual English/Sinhala tooltips (rejected by user in Phase 2 review).

## ADR-005 — Persistent USB Telemetry Stream, Service Pre-Flight & Confined Report Opening
- **Date:** 2026-12-20
- **Status:** Accepted
- **Decision:** Stream 1 Hz USB battery telemetry over a single persistent `lockdown` + `DiagnosticsService` session with rolling `detect_frozen_telemetry()` evaluation; check `Apple Mobile Device Service` state via `psutil.win_service_get`; and confine `/api/report/open` strictly to `.html` files inside `reports_dir.resolve()` without shell interpolation.
- **Rationale:** Eliminates per-second USB TLS handshakes, surfaces frozen-charging sensor traps live, gives immediate USB driver readiness feedback, and preserves WebView2 local report open/reveal safety.
- **Alternatives Considered:** Per-tick TLS reconnection (causes USB latency and drops); `subprocess` shell commands (rejected for command-injection and traversal safety).

## ADR-006 — No-Meter Battery Forensics via Analytics Logs, LifetimeData & Live Coulomb Counting
- **Date:** 2026-12-20
- **Status:** Accepted
- **Decision:** Prioritize laptop-only battery verification using read-only `Analytics-*.ips*` battery logs, `BatteryData.LifetimeData` / `BatteryCellDisconnectCount` inspection, and live 1 Hz USB coulomb/energy integration (`∫ I(t) dt`, `∫ V(t)·I(t) dt`), while keeping external USB-C hardware power-meter `Wh` entry as a collapsible optional tool.
- **Rationale:** Buyers inspecting phones in shops without a physical USB-C inline watt-hour meter still need independent multi-signal verification against BMS boosting using hardware/OS telemetry already present on the iPhone and laptop USB connection.
- **Alternatives Considered:** Requiring an external USB-C power meter (impractical when buyer lacks hardware); relying solely on iOS Settings % (easily fooled by BMS resets).
