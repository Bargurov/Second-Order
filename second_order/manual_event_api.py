"""The manual events' reads, added to the app by create_app (admin only, like every /api route).

GET /api/events/manual lists every event as the feed and Fuels read it (manual_event_view.summaries), and GET
/api/events/manual/{event_id}?version=N serves one version (manual_event_view.view; the latest without N). There is no
write: any other method is refused (405). An unknown event or version is 404; an event refused at load answers its own
problem with 500, as a plain {"detail"} reply, like chain_api's refusals. No route here writes, fetches or calls a
model; the owner's follow-up reads and writes (follow-up, notes, closings, and the settle read) are event_follow_api's.
"""
from fastapi import FastAPI
from fastapi.responses import JSONResponse

from . import manual_event_view
from .manual_events import EventRefused, Folders


def _refusal(status: int, message: str) -> JSONResponse:
    return JSONResponse({"detail": message}, status_code=status)


def add_routes(app: FastAPI, folders: Folders) -> None:
    @app.get("/api/events/manual")
    def get_manual_events():
        """Every manual event, summarised, and every refused one with its problem. Reads only."""
        try:
            return manual_event_view.summaries(folders)
        except OSError as exc:
            return _refusal(500, f"The manual events could not be read ({type(exc).__name__})")

    @app.get("/api/events/manual/{event_id}")
    def get_manual_event(event_id: str, version: int | None = None):
        """One version of one manual event, verified against what this machine holds. Reads only."""
        try:
            return manual_event_view.view(folders, event_id, version)
        except EventRefused as exc:
            return _refusal(exc.status, exc.message)
        except OSError as exc:
            return _refusal(500, f"The manual event could not be read ({type(exc).__name__})")
