"""Administrator-only Israel overview, built from the files held when the page is read."""
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException

from . import israel_view


def add_routes(app: FastAPI, *, cbs_root: Path | None, boi_root: Path | None, fuels_content: Path,
               fuels_snapshots: Path | None, content: Path, clock: Callable[[], datetime], synthetic: bool) -> None:
    @app.get("/api/israel")
    def overview() -> dict:
        try:
            return israel_view.view(cbs_root=cbs_root, boi_root=boi_root, fuels_content=fuels_content,
                                    fuels_snapshots=fuels_snapshots, content=content, now=clock(), synthetic=synthetic)
        except Exception as error:
            # Keep private paths and publisher text out of the HTTP response.
            raise HTTPException(status_code=500, detail=type(error).__name__) from None
