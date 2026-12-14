"""The Data Hub's two read routes. Both are GET; neither writes or fetches. Registered only by add_routes.

A refused catalog answers 200 with `problems` and no rows; an unknown series or vintage answers 404 with its sentence.
Design: docs/superpowers/specs/2026-12-13-economic-data-hub-design.md (private; not in the public repository),
section 5.5.
"""
from datetime import datetime, timezone
from pathlib import Path

from fastapi import FastAPI, HTTPException

from . import data_hub_catalog, data_hub_view
from .data_hub_sources import Folders
from .data_hub_uses import UseFolders


def add_routes(app: FastAPI, folders: Folders, uses: UseFolders, catalog_dir: Path = data_hub_catalog.CONTENT_DIR,
               clock=lambda: datetime.now(timezone.utc)) -> None:
    @app.get("/api/data")
    def hub_overview(quality: bool = False) -> dict:
        return data_hub_view.overview(catalog_dir, folders, uses, clock(), with_quality=quality)

    @app.get("/api/data/series/{hub_id:path}")
    def hub_series(hub_id: str, vintage: str | None = None, against: str | None = None) -> dict:
        now = clock()
        try:
            return data_hub_view.series_view(hub_id, catalog_dir, folders, uses, now, vintage, against)
        except data_hub_catalog.CatalogRefused as refusal:
            return data_hub_view.refused_body(now, str(refusal))
        except (data_hub_view.SeriesUnknown, data_hub_view.VintageUnknown) as unknown:
            raise HTTPException(status_code=404, detail=str(unknown)) from None
