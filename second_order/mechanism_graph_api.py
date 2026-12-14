"""Read-only, admin-only graph. A decision about a card never changes the evidence on an edge."""
from pathlib import Path
import re

from fastapi import FastAPI, HTTPException, Response

from . import link_card_reviews as reviews, mechanism_graph as graph

BASE = "/api/mechanism-graph"  # private map


def _decisions(anchor, strands, content, records, transmission):
    for strand in strands:
        strand["review"] = {"state": "unavailable", "revision": strand["provenance"]["version"]}
    try:
        report = reviews.load(content, anchor, transmission)
        past = reviews.history(records, report)
    except (reviews.ReviewRefused, OSError, ValueError, TypeError):
        return
    for strand in strands:
        provenance = strand["provenance"]
        pinned = [card["id"] for card in report["index"]["cards"] if any(
            item["version"] == provenance["version"] and item["sha256"] == provenance["sha256"]
            for item in card["versions"])]
        if len(pinned) != 1:
            continue
        current = next((r for r in reversed(past) if r["card"]["id"] == pinned[0]), None)
        review = strand["review"]
        if current is None:
            review["state"] = "no_decision"
        elif (current["card"]["sha256"] != provenance["sha256"] or
              current["card"]["version"] != provenance["version"]):
            review["state"] = "not_on_revision"
        else:
            review.update(state="decided", decision=current["decision"],
                          public_name=current["reviewer"]["public_name"])


def add_routes(app: FastAPI, mechanism_dir: Path, link_cards_dir: Path, link_card_records: Path, transmission):
    @app.get(BASE + "/{anchor}")
    def one_graph(response: Response, anchor: str):
        response.headers["Cache-Control"] = "private, no-store"
        if (not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,99}", anchor) or
                not (mechanism_dir / anchor / "index.json").is_file()):
            raise HTTPException(404, "Unknown mechanism")
        try:
            view = graph.view(anchor, folder=mechanism_dir, repo=mechanism_dir.parent.parent)
        except graph.GraphRefused as exc:
            stale = "stale" in exc.message.lower()
            return {"state": "redraw_needed" if stale else "unavailable",
                    "detail": "A pinned source changed." if stale else "The projection could not be verified."}
        except (OSError, ValueError, TypeError, KeyError):
            return {"state": "unavailable", "detail": "The projection could not be read."}
        _decisions(anchor, view["strands"], link_cards_dir, link_card_records, transmission)
        return view
