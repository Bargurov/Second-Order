"""The manual event's follow-up routes, added to the app by create_app right after the event's reads.

GET /api/events/manual/{event_id}/follow-up serves the event page's follow-up read (event_follow_view,
event-follow-up-view-0.1) and writes nothing; an unknown event with no record is a 404. Two owner writes each save one
append-only record in the event ledger (event_follow_ups) and nothing else, never in the follow-ups or rounds folders:
POST /api/events/manual/{event_id}/notes and POST /api/events/manual/{event_id}/closings. They take the follow-up
routes' write header, body limit, account binding (with accounts, a write that names no account is refused here, 428
account_binding_required, and one that names another account before any route runs) and refusal shapes: {"detail"},
and on a 409 also "latest", the id of the newest record (or null). GET /api/events/manual/follow-ups/after settles a
save whose reply was lost (event-follow-up-settle-0.1): it carries the record after a parent and the caller's account,
as the server knows it, so the page can confirm the record by its request id and its account. None of these fetches,
calls a model or costs anything; the saving time is the server's clock. A read that cannot be served is a 500 naming the
exception's class only."""
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from . import auth, event_follow_ups, event_follow_view, follow_ups, manual_event_view
from .desk_api import BAD_PARENT, FOLLOW_UP_HEADER, MAX_BODY, PARENT, _refusal, _refused
from .event_chain_records import RecordRefused
from .event_follow_ups import EVENTS
from .event_follow_view import EventFollowFolders

SUBJECT = "event follow-up request"
SETTLE_VERSION = "event-follow-up-settle-0.1"


def add_routes(app: FastAPI, folders: EventFollowFolders, check_local_write, limited_body, clock,
               accounts_enabled: bool) -> None:
    def checked_write(request: Request) -> dict:
        """The follow-up routes' checks; with accounts, a write must name the account its page was opened for."""
        check_local_write(request, FOLLOW_UP_HEADER, SUBJECT)
        if accounts_enabled and auth.bound_account(request.headers.getlist(auth.ACCOUNT_HEADER)) is None:
            raise auth.ContractError(428, "account_binding_required")
        identity = auth.identity_of(request)
        return {"user_id": identity.user_id, "username": identity.username}

    @app.get("/api/events/manual/follow-ups/after")
    def get_after(request: Request, parent: str | None = None):
        """The event record that follows ``parent`` (none: the first record), or null, and the caller's account."""
        if parent is not None and PARENT.fullmatch(parent) is None:
            return _refusal(422, BAD_PARENT)
        identity = auth.identity_of(request)
        account = {"user_id": identity.user_id, "username": identity.username}
        try:
            records, ledger = follow_ups.ledger_of(folders.ledger, EVENTS)
        except OSError as exc:
            return _refusal(500, f"The local records could not be read ({type(exc).__name__})")
        record = follow_ups.record_after(records, parent) if ledger["state"] == "valid" else None
        return {"view_version": SETTLE_VERSION, "ledger": ledger, "record": record, "account": account}

    @app.get("/api/events/manual/{event_id}/follow-up")
    def get_follow_up(event_id: str):
        """One event's follow-up read: its records, its thread's line and the latest version. Reads only."""
        try:
            read = event_follow_view.event_follow_up(folders, event_id, clock())
        except OSError as exc:
            return _refusal(500, f"The local records could not be read ({type(exc).__name__})")
        except (ValueError, KeyError, TypeError) as exc:
            return _refusal(500, f"The local records are malformed ({type(exc).__name__})")
        return _refusal(404, manual_event_view.NO_EVENT) if read is None else read

    @app.post("/api/events/manual/{event_id}/notes")
    async def post_note(event_id: str, request: Request):
        """Save one note of the owner's about a manual event, bound to the version on screen, once."""
        account = checked_write(request)
        body = await limited_body(request, MAX_BODY, SUBJECT)
        try:
            payload = event_follow_ups.parse_note(body)
            record = event_follow_ups.save_note(folders.ledger, folders.events, event_id, payload, account, clock)
            return JSONResponse({"record": record}, status_code=201)
        except RecordRefused as exc:
            return _refused(exc)
        except OSError as exc:
            return _refusal(500, f"The local records could not be written ({type(exc).__name__})")

    @app.post("/api/events/manual/{event_id}/closings")
    async def post_closing(event_id: str, request: Request):
        """Close the event's open thread at its latest note, bound to the version on screen, once."""
        account = checked_write(request)
        body = await limited_body(request, MAX_BODY, SUBJECT)
        try:
            payload = event_follow_ups.parse_closing(body)
            record = event_follow_ups.save_closing(folders.ledger, folders.events, event_id, payload, account, clock)
            return JSONResponse({"record": record}, status_code=201)
        except RecordRefused as exc:
            return _refused(exc)
        except OSError as exc:
            return _refusal(500, f"The local records could not be written ({type(exc).__name__})")
