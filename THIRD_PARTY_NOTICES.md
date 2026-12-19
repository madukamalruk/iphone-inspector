# Third-Party Notices & Attributions

`iPhone Inspector` is built strictly using open-source software and publicly documented diagnostic references.

## Clean-Room & Safety Notice
- No source code, signatures, assets, or binaries are copied or reverse-engineered from closed-source utilities (such as `3uTools`, `iMazing`, or `iDeviceLogAnalyzer`).
- All USB communication uses open-source `pymobiledevice3` in a strictly read-only configuration (`erase=False` on crash report pulls, zero write/restore/erase/NVRAM primitives).

## Open-Source Libraries & Dependencies

| Component | Role | License | Project URL |
| :--- | :--- | :--- | :--- |
| `pymobiledevice3` | Read-only USB lockdown, diagnostics, crash report pull, profile inspection | GPL-3.0 | https://github.com/doronz88/pymobiledevice3 |
| `FastAPI` | Loopback HTTP API and SSE telemetry server | MIT | https://github.com/fastapi/fastapi |
| `Uvicorn` | ASGI server for loopback FastAPI | BSD-3-Clause | https://github.com/encode/uvicorn |
| `Pydantic` | Typed data validation and schemas | MIT | https://github.com/pydantic/pydantic |
| `Jinja2` | Standalone HTML / print-PDF report rendering | BSD-3-Clause | https://github.com/pallets/jinja |
| `pywebview` | Windows WebView2 (`edgechromium`) desktop container | BSD-3-Clause | https://github.com/r0x0r/pywebview |
| `PyInstaller` | Windows `--onedir` standalone executable packaging | GPL-2.0 with bootloader exception | https://github.com/pyinstaller/pyinstaller |
| `React` | Frontend UI library | MIT | https://github.com/facebook/react |
| `TypeScript` | Frontend static type system | Apache-2.0 | https://github.com/microsoft/TypeScript |
| `Vite` | Frontend build toolchain | MIT | https://github.com/vitejs/vite |

## Public Technical References
- **iFixit Wiki & Repair Guides** — Publicly documented iPhone kernel panic patterns (`thermalmonitord`, `Missing sensor(s)`, `AOP PANIC`, `SMC PANIC`, flex fault references).
- **Apple Platform Security & Open Kernel References** — Publicly documented iOS configuration profiles, supervision flags, and kernel subsystem identifiers.
