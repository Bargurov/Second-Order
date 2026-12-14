"""The general chains' routes, added to the app by create_app (admin only, like every /api route).

GET /api/chains serves the Chains index, GET /api/chains/{chain_id} one chain's view, and GET
/api/events/inbox/{item_id}/chains the event page's chain block; none of them writes. Two owner writes each save one
append-only record under the chain records folder (data/chains) and nothing else: POST /api/chains/{chain_id}/reviews
and POST /api/chains/{chain_id}/readings. GET /api/chains/{chain_id}/after settles a save whose reply was lost: it
serves the stored record that follows a parent, or none, with the state of the history, and writes nothing. No route
fetches, calls a model or costs anything. A refusal is a plain {"detail"} reply; a 409 also carries "latest", the id of
the newest record (or null), so a page can reload without guessing. The saving time is the server's clock.
"""
from pathlib import Path
import re

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from . import auth, chain_records, chain_view
from .chain_pin import ChainFolders
from .event_chain_records import RecordRefused
from .event_chain_schema import ChainRefused

CHAIN_HEADER = "x-second-order-chain"
MAX_BODY = 16_384
SUBJECT = "chain action"
SETTLE_VERSION = "chain-settle-0.1"
CHAIN_ID = re.compile(r"[a-z0-9][a-z0-9-]*")
PARENT = re.compile(r"[0-9a-f]{64}")
BAD_PARENT = "parent must be a record id: 64 lower-case hexadecimal characters"
BAD_KIND = "kind must be reviews or readings"
NO_CHAIN = "No general chain has this id"
SAVERS = {"reviews": chain_records.save_review, "readings": chain_records.save_reading}


def _refusal(status: int, message: str, latest: str | None = None) -> JSONResponse:
    body = {"detail": message} | ({"latest": latest} if status == 409 else {})
    return JSONResponse(body, status_code=status)


def _refused(exc: RecordRefused | ChainRefused) -> JSONResponse:
    return _refusal(exc.status, exc.message, getattr(exc, "latest", None))


def add_routes(app: FastAPI, folders: ChainFolders, check_local_write, limited_body, clock,
               accounts_enabled: bool) -> None:
    records: Path = folders.records

    def checked_write(request: Request) -> dict:
        check_local_write(request, CHAIN_HEADER, SUBJECT)
        if accounts_enabled and auth.bound_account(request.headers.getlist(auth.ACCOUNT_HEADER)) is None:
            raise auth.ContractError(428, "account_binding_required")
        identity = auth.identity_of(request)
        return {"user_id": identity.user_id, "username": identity.username}

    async def save(kind: str, chain_id: str, request: Request):
        account = checked_write(request)
        body = await limited_body(request, MAX_BODY, SUBJECT)
        try:
            current = chain_view.current(folders, chain_id)
            record = SAVERS[kind](records, current, body, account, clock)
            return JSONResponse({"record": record}, status_code=201)
        except (RecordRefused, ChainRefused) as exc:
            return _refused(exc)
        except OSError as exc:
            return _refusal(500, f"The local records could not be written ({type(exc).__name__})")

    @app.get("/api/chains")
    def get_index():
        """The Chains index: the general chains by domain and the copper chains. Reads only."""
        return chain_view.index(folders)

    @app.get("/api/chains/{chain_id}")
    def get_chain(chain_id: str, request: Request):
        """One chain's view for the signed-in administrator. Reads only."""
        identity = auth.identity_of(request)
        viewer = {"user_id": identity.user_id, "username": identity.username, "role": identity.role}
        try:
            return chain_view.view(folders, chain_id, viewer)
        except ChainRefused as exc:
            return _refused(exc)
        except OSError as exc:
            return _refusal(500, f"The local records could not be read ({type(exc).__name__})")

    @app.post("/api/chains/{chain_id}/reviews")
    async def post_review(chain_id: str, request: Request):
        """Save one review of the chain's latest version, once."""
        return await save("reviews", chain_id, request)

    @app.post("/api/chains/{chain_id}/readings")
    async def post_reading(chain_id: str, request: Request):
        """Save one reading of the chain's exposures, once."""
        return await save("readings", chain_id, request)

    @app.get("/api/chains/{chain_id}/after")
    def get_after(chain_id: str, kind: str | None = None, parent: str | None = None):
        """The stored record that follows ``parent`` (none: the first record), or null: settles a save whose reply
        was lost. Reads only."""
        if kind not in chain_records.KINDS:
            return _refusal(422, BAD_KIND)
        if parent is not None and PARENT.fullmatch(parent) is None:
            return _refusal(422, BAD_PARENT)
        if CHAIN_ID.fullmatch(chain_id) is None:
            return _refusal(404, NO_CHAIN)
        try:
            record, history = chain_records.record_after(records, kind, chain_id, parent)
        except OSError as exc:
            return _refusal(500, f"The local records could not be read ({type(exc).__name__})")
        return {"view_version": SETTLE_VERSION, "history": history, "record": record}

    @app.get("/api/events/inbox/{item_id}/chains")
    def get_entry_chains(item_id: str):
        """The chains that start from one Inbox entry. Reads only."""
        try:
            return chain_view.for_entry(folders, item_id)
        except OSError as exc:
            return _refusal(500, f"The local records could not be read ({type(exc).__name__})")
