import json
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from iphone_inspector.desktop.launcher import LoopbackServer, main, parse_args


def test_parse_args_flags() -> None:
    args = parse_args(["--demo", "--smoke-test", "--port", "0"])
    assert args.demo is True
    assert args.smoke_test is True
    assert args.port == 0


def test_loopback_server_enforces_token_and_stops(tmp_path: Path) -> None:
    token = "launcher-test-token-456"
    server = LoopbackServer(
        token=token,
        demo=True,
        port=0,
        reports_dir=tmp_path,
    )
    server.start()
    try:
        assert server.port > 0
        assert server.base_url.startswith("http://127.0.0.1:")

        with pytest.raises(urllib.error.HTTPError) as exc_info:
            urllib.request.urlopen(f"{server.base_url}/api/health", timeout=5)
        assert exc_info.value.code == 401

        req = urllib.request.Request(
            f"{server.base_url}/api/health",
            headers={"X-Inspector-Token": token},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            assert resp.status == 200
            payload = json.loads(resp.read().decode("utf-8"))
            assert payload["read_only"] is True
    finally:
        server.stop()


def test_main_demo_smoke_test_end_to_end(tmp_path: Path) -> None:
    smoke_out = tmp_path / "smoke.json"
    exit_code = main(
        [
            "--demo",
            "--smoke-test",
            "--reports-dir",
            str(tmp_path),
            "--smoke-test-out",
            str(smoke_out),
        ]
    )
    assert exit_code == 0
    assert smoke_out.exists()
    summary = json.loads(smoke_out.read_text(encoding="utf-8"))
    assert summary["unauthorized_blocked"] is True
    assert summary["health_ok"] is True
    assert summary["web_out_served"] is True
    assert summary["scan_verdict"] == "BUY"
    assert summary["scan_score"] == 100
    assert summary["report_html_ok"] is True


def test_windowed_mode_with_none_std_streams(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr("sys.stdout", None)
    monkeypatch.setattr("sys.stderr", None)
    smoke_out = tmp_path / "windowed_smoke.json"
    exit_code = main(
        [
            "--demo",
            "--smoke-test",
            "--reports-dir",
            str(tmp_path),
            "--smoke-test-out",
            str(smoke_out),
        ]
    )
    assert exit_code == 0
    assert smoke_out.exists()
