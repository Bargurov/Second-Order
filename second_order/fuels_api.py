"""The fuels page's read route, added to the app by create_app: GET /api/fuels returns the whole view
(fuels_view); GET /api/fuels/weekly returns the weekly supply view (fuels_weekly_view), read the same way. ``manual_events`` gives the manual events' summaries (manual_event_view) for the events part. It reads the committed source record, the verified snapshots and the committed notes, and never fetches,
calls a model or writes. Admin only (the app's access check). A refusal keeps its status; a local read error is a 500
naming the exception type only, and so is a malformed record that fails while the view is built (ValueError,
KeyError or TypeError): the message never carries the exception's text. With the expectation trial's folders
(``rounds``), GET /api/fuels also carries the rounds part, read at ``clock()``, the server's clock (the real time when none is given)."""
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Callable

from fastapi import FastAPI, HTTPException

from . import fuels_sources, fuels_view, fuels_weekly_view

if TYPE_CHECKING:  # Named only: the round read's imports are loaded when the rounds part is read, not with this route.
    from .fuels_round_view import RoundFolders


def add_routes(app: FastAPI, content: Path, snapshots: Path | None, synthetic: bool = False,
               weekly: Path | None = None, manual_events: Callable[[], list[dict]] | None = None,
               rounds: "RoundFolders | None" = None, clock=None) -> None:
    if rounds is not None and clock is None:
        clock = lambda: datetime.now(timezone.utc)  # noqa: E731 - the real time, when the caller gave rounds only

    @app.get("/api/fuels")
    def fuels() -> dict:
        try:
            events, unreadable = None, False
            if manual_events is not None:
                try:  # An optional part: a malformed event never takes the page down, and its text is never shown.
                    events = manual_events()
                except Exception:
                    unreadable = True
            page = fuels_view.view(content, snapshots, synthetic, events, rounds,
                                   clock() if rounds is not None else None)
            if unreadable:
                page["events"] = {**fuels_view.EVENTS, "items": [], "text": fuels_view.UNREADABLE_TEXT}
            return page
        except fuels_sources.FuelsRefused as exc:
            raise HTTPException(exc.status, str(exc)) from None
        except OSError as exc:
            raise HTTPException(500, f"The local fuels records could not be read ({type(exc).__name__})") from None
        except (ValueError, KeyError, TypeError) as exc:
            raise HTTPException(500, f"The local fuels records are malformed ({type(exc).__name__})") from None

    @app.get("/api/fuels/weekly")
    def fuels_weekly() -> dict:
        try:
            return fuels_weekly_view.view(content, weekly, synthetic)
        except fuels_sources.FuelsRefused as exc:
            raise HTTPException(exc.status, str(exc)) from None
        except OSError as exc:
            raise HTTPException(500, f"The local weekly fuels records could not be read ({type(exc).__name__})") from None
        except (ValueError, KeyError, TypeError) as exc:
            raise HTTPException(500, f"The local weekly fuels records are malformed ({type(exc).__name__})") from None
