"""Local Israel headline CPI comparisons for the administrator."""
from pathlib import Path

from fastapi import FastAPI, Query, Response

from . import israel_analogues


def add_routes(app: FastAPI, *, cbs_root: Path | None) -> None:
    @app.get("/api/israel/analogues")
    def analogues(response: Response, month: str | None = Query(None, pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")) -> dict:
        response.headers["Cache-Control"] = "private, no-store"
        try:
            return israel_analogues.read(cbs_root, month)
        except Exception:
            # A damaged archive or invalid draft must never disclose local paths or provider text.
            return {"state": "unavailable", "message": israel_analogues.INVALID}
