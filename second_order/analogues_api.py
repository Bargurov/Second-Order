"""The routes of the historical analogues (plan Tasks 5 and 6).

GET /api/analogues/{series_id}?week=YYYY-MM-DD reads local files only (analogues_view) and never writes or fetches:
nothing on this module's import chain loads httpx, xlrd or a fuels importer. A missing long history is guidance (200,
with the command); a method not frozen, or a file that no longer verifies, gives no report (409, with the words).

POST /api/analogues/{series_id}/reports stores the server's own report for a week, written once
(analogues_records). It runs the caller's checks first (`check_write`: a local host, this server's own page, the
analogues header and JSON), then reads at most MAX_BODY bytes (`read_body`), then the exact body and the week; only
then may anything be written. 201 when written, 200 when an identical record is reused.
With accounts a save must name the administrator this page was opened for.
"""
from typing import Callable

from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse

from . import analogues_records, analogues_view, auth
from .analogues_method import AnaloguesRefused

NO_REPORT = ("method_not_frozen", "changed")


def add_routes(app: FastAPI, folders: analogues_view.AnaloguesFolders, check_write: Callable, read_body: Callable,
               clock: Callable, *, accounts_enabled: bool = False) -> None:
    """The read route and the store route. `check_write`, `read_body` and `clock` are create_app's check_local_write,
    limited_body and the server's clock; the read route uses none of them."""
    def call(action):
        try:
            return action()
        except AnaloguesRefused as exc:
            raise HTTPException(exc.status, str(exc)) from None
        except OSError as exc:
            raise HTTPException(500, f"The local analogue files could not be read or written "
                                     f"({type(exc).__name__})") from None

    @app.get("/api/analogues/{series_id}")
    def get_analogues(series_id: str, week: str | None = None) -> JSONResponse:
        """The analogue view for the week (default: the long history's last week). Reads only."""
        def read():
            analogues_view.known(series_id)
            day = None if week is None else analogues_records.week_of(week)
            return analogues_view.view(series_id, day, folders)
        reply = call(read)
        return JSONResponse(reply, status_code=409 if reply["state"] in NO_REPORT else 200)

    @app.post("/api/analogues/{series_id}/reports")
    async def post_report(series_id: str, request: Request) -> JSONResponse:
        """Store the server's report for the week in the body, once. Every check runs before anything is written."""
        check_write(request, analogues_records.HEADER, "Analogue reports")
        if accounts_enabled and auth.bound_account(request.headers.getlist(auth.ACCOUNT_HEADER)) is None:
            raise auth.ContractError(428, "account_binding_required")
        if folders.records is None:
            raise HTTPException(503, "No analogue reports folder is configured. Nothing was stored.")
        data = await read_body(request, analogues_records.MAX_BODY, "report request")
        result = await run_in_threadpool(call, lambda: analogues_records.store(series_id, data, folders, clock))
        return JSONResponse(result, status_code=201 if result["created"] else 200)
