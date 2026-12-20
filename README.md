# iPhone Inspector

Strictly read-only Windows 11 desktop inspector for pre-purchase used iPhone verification.

## Diagnostic Modules
- **M1 — Identity, Region & Scam Guard:** Extracts hardware/lockdown metadata via USB, flags `A3083`/`LL/A` (cut-SIM / eSIM-only risk), `A3294`/`CH/A` (no eSIM / FaceTime limits), Middle East FaceTime verification (`AE/A`, `AA/A`, `AH/A`, `AB/A`), Japan/Korea shutter notes (`J/A`, `KH/A`), and `IsSupervised=True` (`HARD_STOP`), plus one-click `checkcoverage.apple.com` and TRCSL `1909` (`IMEI <15-digit>`) helpers.
- **M2 — Deep Battery Forensics & `Wh` Comparator:** Normalizes raw `AppleSmartBattery` / `IOPMPowerSource` ratios, detects Settings % gaps (`>= 10` pp) and BMS boost/date anomalies, streams live 1 Hz telemetry over SSE, and validates USB-C Power Meter `20% -> 80%` watt-hour intake (`iPhone 16 Pro` `3,582 mAh` & `15 Pro` `3,274 mAh` presets).
- **M3 — Kernel Panic & Reset Log Decoder:** Pulls `.ips` logs strictly read-only (`CrashReportsManager.pull(..., erase=False)`) and decodes hardware fault patterns (`thermalmonitord`, `Missing sensor(s)`, `SMC PANIC`, `AOP PANIC`, `ANS2`/NAND, `SEP`, `i2c` timeouts, `wlan`/audio/charging flexes) across `7 / 30 / 90` days.
- **M4 — Security & Profile Audit:** Inspects installed configuration profiles (`MobileConfigService.get_profile_list()`) for MDM enrollment, custom Root CAs, VPN/DNS proxies, and optional user-supplied STIX2 IOC bundles.
- **M5 — 30-Minute Buyer Checklist, Importers & Reports:** Combines automated USB checks with interactive manual inspection toggles (`0–100` score + `BUY` / `NEGOTIATE` / `WALK_AWAY`), drag-and-drop imports (`.ips`, 3uTools, iMazing), and standalone dated HTML/print-PDF reports saved under `reports/`.

## Safety & Security Guarantees
- **Strictly Read-Only:** `ReadOnlyDeviceProvider` exposes zero write, erase, restore, flash, or NVRAM methods; `erase=False` is hardcoded and tested.
- **Loopback Only:** FastAPI binds exclusively to `127.0.0.1` on an ephemeral port and enforces a per-launch cryptographic `X-Inspector-Token` on every `/api/*` route.

## Development & Usage (Windows 11 PowerShell)

```powershell
# Activate Python 3.11 environment
& "D:\mcp\venvs\iphone-inspector\Scripts\Activate.ps1"

# Launch desktop window in offline demo mode
python -m iphone_inspector --demo

# Launch desktop window for live USB inspection (requires Apple Mobile Device Service)
python -m iphone_inspector

# Run headless loopback smoke test
python -m iphone_inspector --demo --smoke-test
```

### Verification & Portable `.exe` Build

```powershell
# Backend checks
ruff check src tests; pyright src tests; pytest -v

# Frontend build (outputs to src/iphone_inspector/web_out)
Push-Location frontend; npm run typecheck; npm run build; Pop-Location

# Build portable --onedir executable -> dist/iPhoneInspector/iPhoneInspector.exe
pyinstaller packaging/iphone_inspector.spec --noconfirm
```

## Credits & Licensing
See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and the in-app **Credits & Notices** dialog for open-source attributions (`pymobiledevice3` GPL-3.0, FastAPI, PyWebView, React, TypeScript, Vite, and public iFixit Wiki references). Zero code or binaries are copied or reverse-engineered from closed-source tools.
