"""Loopback-only FIA-053 demo with the CN-00 prototype as the initial scene."""

import argparse
from datetime import timedelta
from html import escape
from pathlib import Path
from threading import Event, Thread

import uvicorn
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .fixture import tracking_fixture
from .source import SimulatedValuations
from .store import run_scheduler

WEB = Path(__file__).resolve().parents[1] / "web" / "property-demo"


def install_demo(app, bearer, prototype_html=None, platform_dir=None):
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    shell = (WEB / "index.html").read_text(encoding="utf-8").replace("__DEMO_BEARER__", escape(bearer, quote=True))

    @app.get("/", include_in_schema=False)
    @app.get("/mis-propiedades", include_in_schema=False)
    def shell_page():
        return HTMLResponse(shell, headers={"Content-Security-Policy": (
            "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
            "frame-src 'self'; frame-ancestors 'none'; base-uri 'none'"
        )})

    @app.get("/cn-00", include_in_schema=False)
    def cn00():
        if platform_dir is not None:
            return RedirectResponse("/cn-00/")
        return HTMLResponse(prototype_html, headers={"Content-Security-Policy": (
            "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; "
            "frame-ancestors 'self'; base-uri 'none'"
        )})

    if platform_dir is not None:
        headers = {"Content-Security-Policy": (
            "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "frame-ancestors 'self'; base-uri 'none'; form-action 'none'"
        )}

        @app.get("/cn-00/", include_in_schema=False)
        def platform_index():
            return FileResponse(platform_dir / "index.html", headers=headers)

        app.mount("/cn-00", StaticFiles(directory=platform_dir), name="cn00-assets")

    app.mount("/demo-assets", StaticFiles(directory=WEB), name="property-demo-assets")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--cn00-html", type=Path)
    source.add_argument("--cn00-platform", type=Path)
    parser.add_argument("--port", default=18082, type=int)
    parser.add_argument("--interval", default=12, type=int, help="Segundos entre revisiones de servidor")
    args = parser.parse_args()
    if args.interval < 1 or not 1024 <= args.port <= 65535:
        parser.error("usa un intervalo positivo y un puerto entre 1024 y 65535")
    prototype_html = args.cn00_html.read_text(encoding="utf-8") if args.cn00_html else None

    with tracking_fixture(interval=timedelta(seconds=args.interval)) as (sandbox, store, _):
        install_demo(sandbox.app, sandbox.tokens["owner"], prototype_html, args.cn00_platform)
        stop = Event()
        worker = Thread(target=run_scheduler, args=(store, SimulatedValuations(), stop), name="property-tracking")
        worker.start()
        try:
            print(f"Demo FojasIA disponible en http://127.0.0.1:{args.port}/", flush=True)
            uvicorn.run(sandbox.app, host="127.0.0.1", port=args.port, access_log=False)
        finally:
            stop.set()
            worker.join()


if __name__ == "__main__":
    main()
