"""Loopback-only FastAPI application with per-launch X-Inspector-Token security."""

from __future__ import annotations

import hmac
import html
import secrets
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from iphone_inspector import APP_NAME, __version__
from iphone_inspector.api.routes import InspectorService, build_api_router
from iphone_inspector.core.mock_provider import MockDeviceProvider
from iphone_inspector.core.provider import ReadOnlyDeviceProvider

DEFAULT_WEB_OUT_DIR = Path(__file__).resolve().parent.parent / "web_out"


def create_app(
    *,
    token: str | None = None,
    mock_provider: MockDeviceProvider | None = None,
    usb_provider: ReadOnlyDeviceProvider | None = None,
    reports_dir: Path | None = None,
    web_out_dir: Path | None = None,
) -> FastAPI:
    """Create the loopback FastAPI app enforcing X-Inspector-Token on all /api/* routes."""
    launch_token = token or secrets.token_urlsafe(32)
    resolved_web_out = web_out_dir or DEFAULT_WEB_OUT_DIR

    app = FastAPI(
        title=APP_NAME,
        version=__version__,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.state.inspector_token = launch_token
    app.state.inspector_service = InspectorService(
        mock_provider=mock_provider,
        usb_provider=usb_provider,
        reports_dir=reports_dir,
    )

    @app.middleware("http")
    async def token_and_security_headers(request: Request, call_next) -> Response:  # type: ignore[no-untyped-def]
        if request.url.path.startswith("/api/"):
            supplied = request.headers.get("X-Inspector-Token", "")
            if (
                not supplied
                and request.method == "GET"
                and request.url.path == "/api/telemetry/stream"
            ):
                supplied = request.query_params.get("token", "")

            if not supplied or not hmac.compare_digest(supplied, launch_token):
                return JSONResponse(
                    status_code=401,
                    content={"detail": "Missing or invalid X-Inspector-Token"},
                    headers={
                        "Cache-Control": "no-store",
                        "X-Content-Type-Options": "nosniff",
                    },
                )

        response: Response = await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    app.include_router(build_api_router())

    assets_dir = resolved_web_out / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/icon.png", include_in_schema=False)
    async def serve_icon() -> Response:
        icon_path = resolved_web_out / "icon.png"
        if icon_path.is_file():
            return FileResponse(str(icon_path), media_type="image/png")
        return Response(status_code=204)

    @app.get("/favicon.ico", include_in_schema=False)
    async def serve_favicon() -> Response:
        fav_path = resolved_web_out / "favicon.ico"
        if fav_path.is_file():
            return FileResponse(str(fav_path), media_type="image/x-icon")
        return Response(status_code=204)

    @app.get("/", include_in_schema=False)
    async def serve_index() -> HTMLResponse:
        index_path = resolved_web_out / "index.html"
        escaped_token = html.escape(launch_token, quote=True)
        meta_tag = f'<meta name="inspector-token" content="{escaped_token}" />'
        if index_path.is_file():
            raw_html = index_path.read_text(encoding="utf-8")
            if "</head>" in raw_html:
                injected = raw_html.replace("</head>", f"  {meta_tag}\n</head>", 1)
            else:
                injected = f"{meta_tag}\n{raw_html}"
            return HTMLResponse(
                content=injected,
                headers={"Cache-Control": "no-store"},
            )
        fallback = (
            "<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8' />"
            f"{meta_tag}<title>{APP_NAME}</title></head>"
            "<body><h1>iPhone Inspector API Running</h1>"
            "<p>Build the frontend assets into <code>src/iphone_inspector/web_out</code> "
            "to load the full diagnostic UI.</p></body></html>"
        )
        return HTMLResponse(content=fallback, headers={"Cache-Control": "no-store"})

    return app
