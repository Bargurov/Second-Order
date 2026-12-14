"""The private aluminium page's route (aluminum_view), added to the app by create_app.

GET /api/metals/aluminum returns the whole view: the committed research package with its retained files verified on
every read. It is an /api route, so the app's access check keeps it to administrators; there is no write route. Nothing
here fetches, calls a model or costs anything. A refusal keeps its status; a local read error or a record that breaks
while the view is built is a 500 naming the exception type only.
"""
from pathlib import Path

from fastapi import FastAPI, HTTPException

from . import aluminum_view


def _served(call, *args):
    try:
        return call(*args)
    except aluminum_view.AluminumRefused as exc:
        raise HTTPException(exc.status, str(exc)) from None
    except OSError as exc:
        raise HTTPException(500, f"The local research files could not be read ({type(exc).__name__})") from None
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(500, f"The local research files are malformed ({type(exc).__name__})") from None


def add_routes(app: FastAPI, research: Path, data_root: Path, copper_thesis: Path) -> None:
    @app.get("/api/metals/aluminum")
    def metals_aluminum() -> dict:
        """The aluminium page's view (aluminum-page-0.2), read-only."""
        return _served(aluminum_view.view, research, data_root, copper_thesis)
