# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller --onedir build specification for iPhone Inspector (Windows 11 x64)."""

from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, copy_metadata

SPEC_DIR = Path(SPECPATH).resolve()
ROOT_DIR = SPEC_DIR.parent
SRC_DIR = ROOT_DIR / "src"
PKG_DIR = SRC_DIR / "iphone_inspector"

datas = [
    (str(PKG_DIR / "web_out"), "iphone_inspector/web_out"),
    (str(PKG_DIR / "signatures"), "iphone_inspector/signatures"),
    (str(PKG_DIR / "reporting" / "templates"), "iphone_inspector/reporting/templates"),
    (str(ROOT_DIR / "THIRD_PARTY_NOTICES.md"), "."),
]
binaries = []

for pkg in ("webview", "pythonnet", "clr_loader", "pymobiledevice3"):
    datas.extend(collect_data_files(pkg))
    binaries.extend(collect_dynamic_libs(pkg))

for meta_pkg in ("pyimg4", "pymobiledevice3", "iphone-inspector"):
    datas.extend(copy_metadata(meta_pkg))

hiddenimports = [
    "uvicorn.logging",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan",
    "uvicorn.lifespan.on",
    "webview.platforms.winforms",
    "webview.platforms.edgechromium",
    "iphone_inspector.core.usb_provider",
    "pymobiledevice3.usbmux",
    "pymobiledevice3.lockdown",
    "pymobiledevice3.services.diagnostics",
    "pymobiledevice3.services.crash_reports",
    "pymobiledevice3.services.mobile_config",
    "psutil",
]

excludes = [
    "PyQt5",
    "PyQt6",
    "PySide2",
    "PySide6",
    "gtk",
    "gi",
    "tkinter",
    "matplotlib",
    "IPython",
    "ipython",
    "jedi",
    "pytest",
]

a = Analysis(
    [str(PKG_DIR / "__main__.py")],
    pathex=[str(SRC_DIR)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="iPhoneInspector",
    icon=str(SPEC_DIR / "icon.ico"),
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="iPhoneInspector",
)
