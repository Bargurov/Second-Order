"""The desk's routes, added to the app by create_app.

GET /api/desk serves the Desk (desk_view: new events, follow-ups and data status) and writes nothing; its today is the
server's clock. GET /api/events/inbox/{item_id}/follow-up serves one Inbox entry's notes, closings and thread, and
writes nothing. Two
owner writes each save one append-only record under the follow-ups folder and nothing else: POST
/api/events/inbox/{item_id}/notes and POST /api/desk/follow-ups/closings. GET /api/desk/follow-ups/after settles a
save whose reply was lost: it names the record that follows a parent, or none, and writes nothing. None of these
fetches, calls a model or costs anything. A refusal is a plain {"detail"} reply; a 409 also carries "latest", the id of
the newest record (or null), so a page can reload without guessing. The saving time is the server's clock.

POST /api/desk/refresh is the Desk's one Refresh (desk_refresh, desk-refresh-0.1): an explicit action from this server's
own page with the X-Second-Order-Desk-Refresh header and an empty JSON object, which requests every connected feed once
under one usage reservation and both existing refresh locks, and says when it finished. It is the only route here that
requests anything. With accounts it must name the account the page was opened for (docs/account-binding-contract.md),
as the owner's saves do: a request that names none is refused here (428 account_binding_required) and one that names
another account before any route runs (401 account_changed), so neither reserves or requests anything. A server
without accounts needs no binding. A refresh refused once the request is accepted (one already running, the usage
policy's cooldown or budget, a contact that cannot be sent) replies {"detail", "code"}; no refusal requests anything.
"""
from datetime import timezone
import json
import re

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from . import auth, copper_research_view, desk_refresh, desk_view, follow_ups, research_notes
from .desk_view import DeskFolders
from .event_chain_records import RecordRefused
from .event_chain_schema import ChainRefused

FOLLOW_UP_HEADER = "x-second-order-follow-up"
MAX_BODY = 16_384
SUBJECT = "follow-up request"
SETTLE_VERSION = "follow-up-settle-0.1"
PARENT = re.compile(r"[0-9a-f]{64}")
BAD_PARENT = "parent must be a record id: 64 lower-case hexadecimal characters"
NO_OPTIONS = "A refresh takes no options; send an empty JSON object"


def _refusal(status: int, message: str, latest: str | None = None) -> JSONResponse:
    body = {"detail": message} | ({"latest": latest} if status == 409 else {})
    return JSONResponse(body, status_code=status)


def _refused(exc: RecordRefused) -> JSONResponse:
    return _refusal(exc.status, exc.message, exc.latest)


def _quotes(folders: DeskFolders, about: dict) -> list[str]:
    if about["kind"] == "event":
        return follow_ups.entry_quotes(folders.inbox, about["id"])
    try:
        return copper_research_view.subject(folders.copper, about["kind"], about["id"])["quotes"]
    except (ChainRefused, RecordRefused, OSError):
        return []  # The subject cannot be read on this machine; its follow-up can still be closed.


def add_routes(app: FastAPI, folders: DeskFolders, check_local_write, limited_body, clock, accounts_enabled: bool,
               contact_reader, refresher: desk_refresh.Refresher) -> None:
    def require_binding(request: Request) -> None:
        """With accounts, a write must name the account its page was opened for; a different one never reaches here."""
        if accounts_enabled and auth.bound_account(request.headers.getlist(auth.ACCOUNT_HEADER)) is None:
            raise auth.ContractError(428, "account_binding_required")

    def checked_write(request: Request) -> dict:
        check_local_write(request, FOLLOW_UP_HEADER, SUBJECT)
        require_binding(request)
        identity = auth.identity_of(request)
        return {"user_id": identity.user_id, "username": identity.username}

    @app.get("/api/desk")
    def get_desk():
        """The Desk: new events, follow-ups and data status from local records. Reads only; each area that cannot be
        read says so in the reply."""
        return desk_view.view(folders, clock, contact_reader)

    @app.get("/api/events/inbox/{item_id}/follow-up")
    def get_follow_up(item_id: str):
        """One entry's follow-up: its versions, notes, closings, thread and the ledger's state. Reads only."""
        try:
            today = clock().astimezone(timezone.utc).date().isoformat()
            return follow_ups.entry_view(folders.follow_ups, folders.inbox, item_id, today)
        except OSError as exc:
            return _refusal(500, f"The local records could not be read ({type(exc).__name__})")

    @app.post("/api/events/inbox/{item_id}/notes")
    async def post_event_note(item_id: str, request: Request):
        """Save one note of the owner's about an Inbox entry, once."""
        account = checked_write(request)
        body = await limited_body(request, MAX_BODY, SUBJECT)
        try:
            payload = follow_ups.parse_note(body)
            record = follow_ups.save_event_note(folders.follow_ups, folders.inbox, item_id, payload, account, clock)
            return JSONResponse({"record": record}, status_code=201)
        except RecordRefused as exc:
            return _refused(exc)
        except OSError as exc:
            return _refusal(500, f"The local records could not be written ({type(exc).__name__})")

    @app.post("/api/desk/follow-ups/closings")
    async def post_closing(request: Request):
        """Close the open follow-up about one subject at its latest note, once."""
        account = checked_write(request)
        body = await limited_body(request, MAX_BODY, SUBJECT)
        try:
            payload = follow_ups.parse_closing(body)
            about = payload["about"]
            try:
                notes = research_notes.history(folders.copper_notes)
            except (RecordRefused, OSError):
                notes = []  # A copper closing then finds no open thread and is refused 404.
            try:
                quotes = _quotes(folders, about)
            except OSError as exc:  # The entry's held versions could not be read: nothing is written.
                return _refusal(500, f"The local records could not be read ({type(exc).__name__})")
            record = follow_ups.save_closing(folders.follow_ups, notes, payload, account, clock, quotes)
            return JSONResponse({"record": record}, status_code=201)
        except RecordRefused as exc:
            return _refused(exc)
        except OSError as exc:
            return _refusal(500, f"The local records could not be written ({type(exc).__name__})")

    @app.get("/api/desk/follow-ups/after")
    def get_after(parent: str | None = None):
        """The record that follows ``parent`` (none: the first record), or null: settles a save whose reply was
        lost. Reads only."""
        if parent is not None and PARENT.fullmatch(parent) is None:
            return _refusal(422, BAD_PARENT)
        records, ledger = follow_ups.ledger_of(folders.follow_ups)
        record = follow_ups.record_after(records, parent) if ledger["state"] == "valid" else None
        return {"view_version": SETTLE_VERSION, "ledger": ledger, "record": record}

    @app.post("/api/desk/refresh")
    async def post_refresh(request: Request):
        """Refresh every connected feed once, under one reservation (desk_refresh)."""
        check_local_write(request, desk_refresh.REFRESH_HEADER, "Desk refreshes")
        require_binding(request)  # Before the body is read, and so before any lock, reservation or request.
        body = await limited_body(request, 64, "refresh request")
        try:  # No options: the feeds are fixed at startup, so no address can come from a request.
            options = json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            options = None
        if options != {}:
            return _refusal(422, NO_OPTIONS)
        try:
            result = await run_in_threadpool(desk_refresh.refresh_all, refresher, auth.identity_of(request).user_id)
        except desk_refresh.RefreshRefused as exc:
            return JSONResponse({"detail": exc.message, "code": exc.code}, status_code=exc.status)
        return JSONResponse(result)
