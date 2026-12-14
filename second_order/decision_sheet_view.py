"""The copper decision sheet reply (decision-sheet-0.1): the latest magnitudes version filled from its resolved records,
beside the thesis version it pins and that version's readings and observations. It reads only: no notes, no stance, no
model call, no write. A magnitudes version that cannot be shown (none held, a changed pin, a bad file) is one refusal
that withholds every line of it; the thesis part is still served. A line whose record is withheld is withheld whole
with its problem (see magnitudes.fill)."""
from datetime import date, timezone

from . import event_chain_evidence as evidence, magnitudes, thesis_schema, thesis_view

VIEW_VERSION = "decision-sheet-0.1"
NEWER = "Thesis v{published} is published; this sheet reads v{version}."
THESIS = "copper"


def _line(resolved: dict, ref: str) -> dict:
    sent = resolved["records"].get(ref)
    if sent is None:
        problem = resolved["problem"] or magnitudes.NOT_SHOWN.format(what=f"{ref} is not held")
        return {"ref": ref, "measure": None, "display": None, "unit": None, "period_end": None, "problem": problem}
    return {"ref": ref, "measure": sent["measure"], "display": sent["display"], "unit": sent["unit"],
            "period_end": sent["period_end"], "problem": sent["problem"]}


def _withheld(resolved: dict) -> dict:
    return {"text": None, "problem": resolved["problem"]}


def _grasberg(doc: dict | None, resolved: dict) -> dict:
    texts = ("sentence", "basis", "scale_note", "chain_note", "not_measured")
    if doc is None:
        empty = {"label": _withheld(resolved), "why": _withheld(resolved), "missing": _withheld(resolved),
                 "examples": []}
        return {**{key: _withheld(resolved) for key in texts}, "method": [], "loss": empty}
    block = doc["grasberg"]
    loss = block["loss"]
    return {**{key: magnitudes.fill(block[key], resolved) for key in texts},
            "method": [magnitudes.fill(item, resolved) for item in block["method"]],
            "loss": {**{key: magnitudes.fill(loss[key], resolved) for key in ("label", "why", "missing")},
                     "examples": [magnitudes.fill(item, resolved) for item in loss["examples"]]}}


def _price(doc: dict | None, resolved: dict) -> dict:
    if doc is None:
        none = {"ref": None, "measure": None, "display": None, "unit": None, "period_end": None,
                "problem": resolved["problem"]}
        return {"headline": none, "through": None, "days_old": None, "others": [], "thesis_record": dict(none)}
    block = doc["price"]
    headline = _line(resolved, block["headline"])
    return {"headline": headline, "through": headline["period_end"], "days_old": None,
            "others": [_line(resolved, ref) for ref in block["others"]],
            "thesis_record": _line(resolved, block["thesis_record"])}


def _tc(doc: dict | None, resolved: dict) -> dict:
    if doc is None:
        return {"text": _withheld(resolved), "quotes": []}
    quotes = []
    for ref in doc["tc"]["quotes"]:
        sent = resolved["records"].get(ref)
        quotes.append({"ref": ref, "quote": sent["quote"] if sent else None,
                       "problem": sent["problem"] if sent else resolved["problem"]})
    return {"text": magnitudes.fill(doc["tc"]["text"], resolved), "quotes": quotes}


def _sheet_readings(doc: dict | None, resolved: dict) -> list[dict]:
    if doc is None:
        return []
    return [{"reading": item["reading"],
             "thresholds": [magnitudes.fill(text, resolved) for text in item["thresholds"]],
             "magnitude": magnitudes.fill(item["magnitude"], resolved) if item["magnitude"] is not None else None}
            for item in doc["readings"]]


def _watch(doc: dict | None, resolved: dict) -> list[dict]:
    if doc is None:
        return []
    keys = ("observation", "expected", "expected_basis", "held_now", "against_a", "against_b")
    return [{"id": item["id"], **{key: magnitudes.fill(item[key], resolved) for key in keys}} for item in doc["watch"]]


def view(folders: evidence.Folders, clock) -> dict:
    """The decision-sheet-0.1 reply. Raises thesis_rules.ThesisRefused for an unreadable thesis. Reads only."""
    resolved = magnitudes.resolve(folders)
    available = resolved["state"] == "available"
    doc = resolved["doc"] if available else None
    index = thesis_schema.load_index(THESIS, folders.theses)
    pinned = resolved["thesis"]
    held = {item["version"]: item for item in index["versions"]}
    number = pinned["version"] if pinned is not None and pinned["version"] in held else max(held)
    entry = held[number]
    served = thesis_view.view(THESIS, number, folders.theses, folders.thesis_sources)
    published = evidence.latest_published(folders.theses)
    latest = published["version"] if published else None
    today = clock().astimezone(timezone.utc).date()
    price = _price(doc, resolved)
    try:
        price["days_old"] = (today - date.fromisoformat(price["through"])).days
    except (TypeError, ValueError):  # no end, or not a full ISO date: the line is shown without an age
        price["through"] = price["days_old"] = None
    return {
        "view_version": VIEW_VERSION, "provider_called": False, "today": today.isoformat(),
        "watch_until": doc["watch_until"] if doc else None,
        "thesis": {"id": THESIS, "version": number, "sha256": entry["sha256"], "draft": entry["published_on"] is None,
                   "latest_published": latest,
                   "newer": NEWER.format(published=latest, version=number) if latest is not None and latest > number
                   else None},
        "magnitudes": {key: resolved[key] for key in ("state", "problem", "version", "sha256", "draft")},
        "price": price, "tc": _tc(doc, resolved),
        "readings": served.get("readings"), "sheet_readings": _sheet_readings(doc, resolved),
        "observations": served.get("observations"),
        "grasberg": _grasberg(doc, resolved), "watch": _watch(doc, resolved)}
