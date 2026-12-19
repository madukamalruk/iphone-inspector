# AGENTS.md — `iPhone Inspector`

Read-only Windows 11 desktop inspector for pre-purchase used iPhone verification.
See [docs/prd.md](docs/prd.md), [docs/plan.md](docs/plan.md), [docs/decisions.md](docs/decisions.md), and `THIRD_PARTY_NOTICES.md`.

## Tech Stack & Environment
- **Python:** `3.11` via `uv` at `D:\mcp\venvs\iphone-inspector` (keep venvs & caches off `C:\`)
- **Backend:** `pymobiledevice3` (async USB), `FastAPI`, `uvicorn`, `pydantic` v2, `jinja2`
- **Frontend:** `React` + `TypeScript` + `Vite` (Node `26.x`), built to `src/iphone_inspector/web_out` (never `./dist`)
- **Desktop & Build:** `pywebview` (`gui="edgechromium"`), `PyInstaller` (`--onedir` via `packaging/iphone_inspector.spec`, excluding `PyQt5`/`PyQt6`/`PySide6`/`gtk`)
- **QA Tools:** `ruff`, `pyright`, `pytest`, `pytest-asyncio`, `tsc --noEmit`

## Exact Commands (Windows PowerShell 5.1 — use `;` never `&&`)
- Activate venv: `& "D:\mcp\venvs\iphone-inspector\Scripts\Activate.ps1"`
- Backend checks: `ruff check src tests; pyright src tests; pytest -v`
- Frontend checks: `Push-Location frontend; npm run typecheck; npm run build; Pop-Location`
- Run dev (demo mode): `python -m iphone_inspector --demo`
- Build portable `.exe`: `pyinstaller packaging/iphone_inspector.spec --noconfirm`

## Architecture Layout
- `src/iphone_inspector/core/` — `models.py`, `provider.py` (`ReadOnlyDeviceProvider` protocol), `usb_provider.py`, `mock_provider.py`
- `src/iphone_inspector/analyzers/` — `region.py`, `battery.py`, `panic.py`, `security.py`, `importers.py`, `scoring.py`
- `src/iphone_inspector/api/` — Loopback FastAPI app, token middleware, REST + SSE 1 Hz telemetry routes
- `src/iphone_inspector/reporting/` — Standalone HTML / print-PDF report generator + Jinja2 template
- `src/iphone_inspector/desktop/` — `PyWebView` launcher + `127.0.0.1` server lifecycle
- `src/iphone_inspector/signatures/` — Versioned `panic_signatures.json` (public iFixit/Apple refs)
- `src/iphone_inspector/web_out/` — Built Vite frontend assets (gitignored)
- `frontend/` — React + TypeScript + Vite UI source
- `tests/` — Unit, parser, API, and read-only invariant tests + `fixtures/`
- `packaging/` — `iphone_inspector.spec`
- `reports/` — Local dated HTML reports (gitignored)

## Safety, Security & Coding Constraints
- **Strictly Read-Only:** `ReadOnlyDeviceProvider` exposes zero write/delete/flash methods. `CrashReportsManager.pull(..., erase=False)` is hardcoded and verified by tests.
- **Loopback Security:** FastAPI binds only to `127.0.0.1` on an ephemeral port and enforces a per-launch `X-Inspector-Token` header on all `/api/*` routes.
- **UI Standards:** Pure technical English matching iOS Settings, 3uTools, and iMazing; high-contrast calm diagnostic UI (`impeccable` craft).
- **Privacy & Hygiene:** Never commit `reports/`, `*.ips`, real Serial/IMEI dumps, `.env*` (`!.env.example`), or `.claude/settings.local.json`.
- **Execution Discipline:** Work one vertical slice at a time from `docs/plan.md`; verify with real commands before ticking checkboxes.

## Never Do
- Never add flashing, restoring, erasing, NVRAM editing, jailbreaking, MDM/iCloud bypassing, or log deletion.
- Never reverse-engineer or copy closed-source binaries (`iDeviceLogAnalyzer`, `3uTools`, `iMazing`).
- Never create virtual environments or heavy caches on `C:\`.
- Never run `git push` without explicit user approval and a staged-diff secret scan.
