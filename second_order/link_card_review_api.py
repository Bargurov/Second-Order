"""The link-card review routes (link_card_reviews), added to the app by create_app.

GET /api/link-cards/<anchor id> serves the page's view of one report's cards and decisions; it reads and writes
nothing. POST /api/link-cards/<anchor id>/cards/<card id>/decisions appends one decision of the owner and nothing else.
Like every /api route but the session routes, both are for administrators only once the server has accounts; the save
also needs this server's own page (check_local_write), the account binding, and the signed-in account to be the owner
the owner file names. A server without accounts serves the read and refuses every save (503). No route fetches, calls a
model or costs anything. A refusal is a plain {"detail"} reply; a 409 also carries "latest", the card's latest decision
id (or null), so a page can reload without guessing.
"""
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from . import auth, link_card_reviews as lcr

HEADER = "x-second-order-link-card-review"
SUBJECT = "Review decisions"
BASE = "/api/link-cards"


def _refusal(exc: lcr.ReviewRefused) -> JSONResponse:
    if exc.status == 409:
        return JSONResponse({"detail": exc.message, "latest": exc.latest}, status_code=409)
    return JSONResponse({"detail": exc.message}, status_code=exc.status)


def add_routes(app: FastAPI, content, records, transmission, check_local_write, limited_body, clock,
               accounts_enabled: bool) -> None:
    def owner_state(request: Request) -> dict:
        """Whether the reader may save, and the public name decisions are saved under; never an account id."""
        try:
            owner = lcr.check_owner(records, auth.identity_of(request), accounts_enabled)
            return {"can_save": True, "public_name": owner.public_name, "problem": None}
        except lcr.ReviewRefused as exc:
            try:
                name = lcr.read_owner(records).public_name
            except lcr.ReviewRefused:
                name = None
            return {"can_save": False, "public_name": name, "problem": exc.message}

    @app.get(BASE + "/{anchor}")
    def get_review(anchor: str, request: Request):
        """One report's cards, each with its current revision, decisions and the binding a save must name."""
        try:
            return lcr.view(lcr.load(content, anchor, transmission), records, owner_state(request))
        except lcr.ReviewRefused as exc:
            return _refusal(exc)
        except Exception as exc:  # A transmission file or folder that cannot be read: nothing is served.
            return JSONResponse({"detail": f"The link cards could not be read ({type(exc).__name__})"},
                                status_code=500)

    @app.post(BASE + "/{anchor}/cards/{card_id}/decisions")
    async def post_decision(anchor: str, card_id: str, request: Request):
        """Append the owner's decision on the card's current revision, once."""
        check_local_write(request, HEADER, SUBJECT)
        if accounts_enabled and auth.bound_account(request.headers.getlist(auth.ACCOUNT_HEADER)) is None:
            raise auth.ContractError(428, "account_binding_required")
        body = await limited_body(request, lcr.MAX_BODY, "decision")
        identity = auth.identity_of(request)
        try:
            owner = lcr.check_owner(records, identity, accounts_enabled)
            report = lcr.load(content, anchor, transmission)
            record = lcr.save_decision(records, report, card_id, body, owner,
                                      {"user_id": identity.user_id, "username": identity.username}, clock)
            return JSONResponse({"decision": lcr.public(record, report, lcr.history(records, report))},
                                status_code=201)
        except lcr.ReviewRefused as exc:
            return _refusal(exc)
        except OSError as exc:
            return JSONResponse({"detail": f"The decision could not be written ({type(exc).__name__}); reload "
                                           "before saving again"}, status_code=500)
