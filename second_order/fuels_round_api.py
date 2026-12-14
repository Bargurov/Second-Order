"""The expectation trial's round routes, added to the app by create_app right after the desk's.

GET /api/watch/rounds/{round_id} serves the one read of a round (fuels_round_view, fuels-round-view-0.1) and writes
nothing; an id that is not a round id, or names no round in the trial file and no record, is a 404. Two owner writes
each save one append-only record in the round ledger (fuels_round_notes) and nothing else, never in the follow-ups
folder: POST /api/watch/rounds/{round_id}/notes and POST /api/watch/rounds/{round_id}/closings. They take the follow-up
routes' write header, body limit, account binding (with accounts, a write that names no account is refused here, 428
account_binding_required, and one that names another account before any route runs) and refusal shapes: {"detail"},
and on a 409 also "latest", the id of the newest record (or null). GET /api/watch/rounds/after settles a save whose
reply was lost (round-settle-0.1), as /api/desk/follow-ups/after does for the follow-ups. None of these fetches, calls a
model or costs anything; the saving time is the server's clock. A read that cannot be served keeps its status (a fuels
refusal) or is a 500 naming the exception's class only: a local read error, or a malformed record that fails while the
read is built (ValueError, KeyError or TypeError), as fuels_api answers them."""
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from . import auth, follow_ups, fuels_round_notes, fuels_trial
from .desk_api import BAD_PARENT, FOLLOW_UP_HEADER, MAX_BODY, PARENT, _refusal, _refused
from .event_chain_records import RecordRefused
from .fuels_round_notes import ROUNDS
from .fuels_round_view import RoundFolders, round_view
from .fuels_sources import FuelsRefused

SUBJECT = "round request"
SETTLE_VERSION = "round-settle-0.1"
NO_ROUND = "No round with that id"


def add_routes(app: FastAPI, folders: RoundFolders, check_local_write, limited_body, clock,
               accounts_enabled: bool) -> None:
    def checked_write(request: Request) -> dict:
        """The follow-up routes' checks; with accounts, a write must name the account its page was opened for."""
        check_local_write(request, FOLLOW_UP_HEADER, SUBJECT)
        if accounts_enabled and auth.bound_account(request.headers.getlist(auth.ACCOUNT_HEADER)) is None:
            raise auth.ContractError(428, "account_binding_required")
        identity = auth.identity_of(request)
        return {"user_id": identity.user_id, "username": identity.username}

    @app.get("/api/watch/rounds/after")
    def get_after(parent: str | None = None):
        """The round record that follows ``parent`` (none: the first record), or null. Reads only."""
        if parent is not None and PARENT.fullmatch(parent) is None:
            return _refusal(422, BAD_PARENT)
        records, ledger = follow_ups.ledger_of(folders.ledger, ROUNDS)
        record = follow_ups.record_after(records, parent) if ledger["state"] == "valid" else None
        return {"view_version": SETTLE_VERSION, "ledger": ledger, "record": record}

    @app.get("/api/watch/rounds/{round_id}")
    def get_round(round_id: str):
        """One round: its schedule, state, thread and figure (fuels_round_view.round_view). Reads only."""
        if fuels_trial.ROUND_ID.fullmatch(round_id) is None:
            return _refusal(404, NO_ROUND)
        try:
            read = round_view(folders, round_id, clock())
        except FuelsRefused as exc:
            return _refusal(exc.status, str(exc))
        except OSError as exc:
            return _refusal(500, f"The local records could not be read ({type(exc).__name__})")
        except (ValueError, KeyError, TypeError) as exc:
            return _refusal(500, f"The local records are malformed ({type(exc).__name__})")
        return _refusal(404, NO_ROUND) if read is None else read

    @app.post("/api/watch/rounds/{round_id}/notes")
    async def post_note(round_id: str, request: Request):
        """Save one note of the owner's about a round, with or without an expectation, once. The request echoes the
        digest of the evidence the page showed: 409 when the weekly snapshots held here changed since."""
        account = checked_write(request)
        body = await limited_body(request, MAX_BODY, SUBJECT)
        try:
            payload = fuels_round_notes.parse_note(body)
            record = fuels_round_notes.save_note(folders.ledger, folders.trial, folders.weekly, round_id, payload,
                                                 account, clock, standing_path=folders.standing,
                                                 content=folders.content)
            return JSONResponse({"record": record}, status_code=201)
        except RecordRefused as exc:
            return _refused(exc)
        except OSError as exc:
            return _refusal(500, f"The local records could not be written ({type(exc).__name__})")

    @app.post("/api/watch/rounds/{round_id}/closings")
    async def post_closing(round_id: str, request: Request):
        """Close the round's open thread at its latest note, once, with the owner's verdict on the figure held now or
        with the words only while none is held. The verdict is checked against the read of the round as of this
        request (the read's verdict_terms). A read that cannot be served is answered as GET does: a fuels
        refusal keeps its status; a local read error or a malformed record is a 500 naming the class only."""
        account = checked_write(request)
        body = await limited_body(request, MAX_BODY, SUBJECT)
        try:
            payload = fuels_round_notes.parse_closing(body)
        except RecordRefused as exc:
            return _refused(exc)
        subject = fuels_trial.ROUND_ID.fullmatch(round_id)
        try:
            read = round_view(folders, round_id, clock()) if subject else None
        except FuelsRefused as exc:
            return _refusal(exc.status, str(exc))
        except OSError as exc:
            return _refusal(500, f"The local records could not be read ({type(exc).__name__})")
        except (ValueError, KeyError, TypeError) as exc:
            return _refusal(500, f"The local records are malformed ({type(exc).__name__})")
        terms = {"words": [], "against": None} if read is None else read["verdict_terms"]
        try:
            record = fuels_round_notes.save_closing(folders.ledger, round_id, payload, account, clock, terms)
            return JSONResponse({"record": record}, status_code=201)
        except RecordRefused as exc:
            return _refused(exc)
        except OSError as exc:
            return _refusal(500, f"The local records could not be written ({type(exc).__name__})")
