"""PyWebView desktop shell, loopback FastAPI server lifecycle, and smoke runner."""

from __future__ import annotations

import argparse
import contextlib
import json
import os
import secrets
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import uvicorn

from iphone_inspector import APP_NAME
from iphone_inspector.api.app import create_app
from iphone_inspector.core.usb_provider import UsbDeviceProvider


def _ensure_std_streams() -> None:
    """Guarantee sys.stdout/sys.stderr are writable streams in windowed builds."""
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115


def resolve_web_out_dir() -> Path:
    """Locate built Vite frontend assets in dev or PyInstaller --onedir bundles."""
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            frozen_web = Path(str(meipass)) / "iphone_inspector" / "web_out"
            if frozen_web.is_dir():
                return frozen_web
        exe_web = (
            Path(sys.executable).resolve().parent
            / "_internal"
            / "iphone_inspector"
            / "web_out"
        )
        if exe_web.is_dir():
            return exe_web
    return Path(__file__).resolve().parent.parent / "web_out"


def resolve_default_reports_dir() -> Path:
    """Resolve the default local reports directory next to the .exe or CWD."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "reports"
    return Path.cwd() / "reports"


class LoopbackServer:
    """Manages an isolated 127.0.0.1 Uvicorn server on a background thread."""

    def __init__(
        self,
        *,
        token: str,
        demo: bool = False,
        port: int = 0,
        reports_dir: Path | None = None,
        web_out_dir: Path | None = None,
    ) -> None:
        self.token = token
        self.demo = demo
        self.requested_port = port
        self.reports_dir = reports_dir or resolve_default_reports_dir()
        self.web_out_dir = web_out_dir or resolve_web_out_dir()
        self._socket: socket.socket | None = None
        self._server: uvicorn.Server | None = None
        self._thread: threading.Thread | None = None
        self.port: int = 0

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def start(self, timeout_s: float = 10.0) -> None:
        """Bind 127.0.0.1 and start the FastAPI loopback server."""
        _ensure_std_streams()
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("127.0.0.1", self.requested_port))
        sock.listen(128)
        self.port = int(sock.getsockname()[1])
        self._socket = sock

        usb_provider = None if self.demo else UsbDeviceProvider()
        app = create_app(
            token=self.token,
            usb_provider=usb_provider,
            reports_dir=self.reports_dir,
            web_out_dir=self.web_out_dir,
        )
        config = uvicorn.Config(
            app,
            host="127.0.0.1",
            port=self.port,
            log_level="warning",
            access_log=False,
            log_config=None,
        )
        server = uvicorn.Server(config)
        self._server = server

        def _serve() -> None:
            server.run(sockets=[sock])

        thread = threading.Thread(
            target=_serve,
            name="iphone-inspector-loopback",
            daemon=True,
        )
        self._thread = thread
        thread.start()

        deadline = time.monotonic() + timeout_s
        while not server.started:
            if not thread.is_alive():
                raise RuntimeError("Loopback server exited prematurely during startup")
            if time.monotonic() >= deadline:
                raise TimeoutError("Timed out waiting for loopback server startup")
            time.sleep(0.02)

    def stop(self) -> None:
        """Gracefully shut down the loopback server and close its socket."""
        if self._server is not None:
            self._server.should_exit = True
        if self._thread is not None and self._thread.is_alive():
            self._thread.join(timeout=5.0)
        if self._socket is not None:
            with contextlib.suppress(OSError):
                self._socket.close()
            self._socket = None


def _http_json(
    url: str,
    *,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    payload: dict[str, Any] | None = None,
) -> tuple[int, dict[str, Any]]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req_headers = dict(headers or {})
    if data is not None:
        req_headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    with urllib.request.urlopen(request, timeout=10) as response:
        body = json.loads(response.read().decode("utf-8"))
        return int(response.status), body


def run_smoke_test(
    base_url: str,
    token: str,
    smoke_out: Path | None = None,
) -> dict[str, Any]:
    """Verify loopback auth, web_out serving, demo scan, and HTML report generation."""
    unauthorized_blocked = False
    try:
        urllib.request.urlopen(f"{base_url}/api/health", timeout=5)
    except urllib.error.HTTPError as exc:
        unauthorized_blocked = exc.code == 401

    with urllib.request.urlopen(f"{base_url}/", timeout=5) as index_resp:
        index_html = index_resp.read().decode("utf-8")
        web_out_served = (
            index_resp.status == 200 and 'name="inspector-token"' in index_html
        )

    auth_headers = {"X-Inspector-Token": token}
    health_status, health_json = _http_json(
        f"{base_url}/api/health", headers=auth_headers
    )
    health_ok = health_status == 200 and health_json.get("read_only") is True

    scan_status, scan_json = _http_json(
        f"{base_url}/api/scan",
        method="POST",
        headers=auth_headers,
        payload={
            "mode": "demo",
            "scenario_id": "clean_au_a3293",
            "settings_health_pct": 94.0,
        },
    )
    scan_verdict = scan_json.get("buyer_score", {}).get("verdict")
    scan_score = scan_json.get("buyer_score", {}).get("score")

    export_status, export_json = _http_json(
        f"{base_url}/api/report/export",
        method="POST",
        headers=auth_headers,
        payload={"notes": "Automated smoke test", "save_to_disk": False},
    )
    report_html_ok = (
        export_status == 200
        and "<!DOCTYPE html>" in str(export_json.get("html", ""))
    )

    summary: dict[str, Any] = {
        "unauthorized_blocked": unauthorized_blocked,
        "web_out_served": web_out_served,
        "health_ok": health_ok,
        "scan_status": scan_status,
        "scan_verdict": scan_verdict,
        "scan_score": scan_score,
        "report_html_ok": report_html_ok,
    }
    if smoke_out is not None:
        smoke_out.parent.mkdir(parents=True, exist_ok=True)
        smoke_out.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    all_passed = (
        unauthorized_blocked
        and web_out_served
        and health_ok
        and scan_status == 200
        and scan_verdict == "BUY"
        and report_html_ok
    )
    if not all_passed:
        raise RuntimeError(f"Smoke test assertions failed: {summary}")
    return summary


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for desktop, demo, headless, and smoke-test modes."""
    parser = argparse.ArgumentParser(
        prog="iphone-inspector",
        description="Strictly read-only Windows 11 pre-purchase iPhone diagnostic tool.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Start in offline demo mode without requiring USB hardware.",
    )
    parser.add_argument(
        "--smoke-test",
        action="store_true",
        help="Verify loopback API, auth token, demo scan, and HTML export then exit.",
    )
    parser.add_argument(
        "--smoke-test-out",
        type=Path,
        default=None,
        help="Optional JSON output path for --smoke-test verification results.",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=0,
        help="Loopback port on 127.0.0.1 (0 selects an ephemeral port).",
    )
    parser.add_argument(
        "--reports-dir",
        type=Path,
        default=None,
        help="Directory where dated HTML inspection reports are saved.",
    )
    parser.add_argument(
        "--no-window",
        action="store_true",
        help="Run the loopback server without opening a PyWebView window.",
    )
    return parser.parse_args(list(argv) if argv is not None else None)


def main(argv: Sequence[str] | None = None) -> int:
    """Application entrypoint starting the loopback server and optional PyWebView UI."""
    _ensure_std_streams()
    args = parse_args(argv)
    if args.smoke_test or args.no_window:
        token = secrets.token_urlsafe(32)
        webview_mod = None
    else:
        import webview as webview_mod

        token = str(getattr(webview_mod, "token", "") or secrets.token_urlsafe(32))

    server = LoopbackServer(
        token=token,
        demo=bool(args.demo),
        port=int(args.port),
        reports_dir=args.reports_dir,
    )
    server.start()
    try:
        if args.smoke_test:
            summary = run_smoke_test(server.base_url, token, args.smoke_test_out)
            if sys.stdout is not None:
                print(json.dumps(summary))
            return 0

        if args.no_window or webview_mod is None:
            if sys.stdout is not None:
                print(f"{APP_NAME} running at {server.base_url} (Ctrl+C to stop)")
            try:
                while True:
                    time.sleep(0.5)
            except KeyboardInterrupt:
                return 0

        webview_mod.create_window(
            f"{APP_NAME} — Read-Only Pre-Purchase Diagnostics",
            url=server.base_url,
            width=1360,
            height=860,
            min_size=(600, 560),
        )
        webview_mod.start(gui="edgechromium", debug=False)
        return 0
    finally:
        server.stop()
