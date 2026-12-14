"""The call record's route, added to the app by create_app right after the round routes.

GET /api/record serves record_view.view (call-record-view-0.1) and writes nothing; like the Desk's routes it is the
admin's alone (a user session is refused by the session check before the route runs). A read that raises is a 500
naming the exception's class only, never its message or a path.
"""
from fastapi import FastAPI
from fastapi.responses import JSONResponse

from . import record_view


def add_routes(app: FastAPI, folders: record_view.RecordFolders, clock) -> None:
    @app.get("/api/record")
    def get_record():
        """The call record: every EIA round with its stage, the counts, the notes' calls and the FOMC pilot."""
        try:
            return record_view.view(folders, clock)
        except Exception as exc:  # the one place a failed read becomes a reply; the message may hold a path
            return JSONResponse({"detail": f"The call record could not be read on this machine ({type(exc).__name__})."},
                                status_code=500)
