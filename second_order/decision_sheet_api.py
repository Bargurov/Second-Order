"""The copper decision sheet route: GET /api/theses/copper/decision-sheet (decision_sheet_view). It reads only; no write
route exists, no model is called and nothing is fetched. A refusal is a plain {"detail"} reply."""
from fastapi import FastAPI
from fastapi.responses import JSONResponse

from . import decision_sheet_view as sheet
from .event_chain_evidence import Folders
from .event_chain_schema import ChainRefused
from .thesis_rules import ThesisRefused

PATH = "/api/theses/copper/decision-sheet"


def _refusal(status: int, message: str) -> JSONResponse:
    return JSONResponse({"detail": message}, status_code=status)


def add_routes(app: FastAPI, folders: Folders, clock) -> None:
    @app.get(PATH)
    def get_decision_sheet():
        """The magnitudes filled from held records beside the thesis readings. Reads only."""
        try:
            return sheet.view(folders, clock)
        except (ChainRefused, ThesisRefused) as exc:
            return _refusal(exc.status, str(exc))
        except OSError as exc:
            return _refusal(500, f"The local records could not be read ({type(exc).__name__})")
