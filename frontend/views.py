"""Static Mis propiedades view for the read-only HACK inbox."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse


ASSETS = Path(__file__).resolve().parent


def mount_properties_page(app: FastAPI) -> None:
    @app.get("/mis-propiedades", include_in_schema=False)
    def properties_page():
        return FileResponse(ASSETS / "mis_propiedades.html", headers={
            "Cache-Control": "no-store",
            "Content-Security-Policy": (
                "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
            ),
        })

    @app.get("/mis-propiedades/assets/predial.css", include_in_schema=False)
    def stylesheet():
        return FileResponse(ASSETS / "predial.css", media_type="text/css")

    @app.get("/mis-propiedades/assets/predial.js", include_in_schema=False)
    def javascript():
        return FileResponse(ASSETS / "predial.js", media_type="text/javascript")
