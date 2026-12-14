"""The three bases of a general chain and "Since your reading" (spec 5.5, 5.6).

A basis is what a comparison rests on: the entry, the verified snapshot, the copper documents and thesis, whether each
cited line, and what its link shows beside it, is still held as pinned, and the entries each watched source holds. Three are kept apart. The pinned basis is fixed in
the chain version (pinned_basis; the approved basis while the approval names that version). The reading's basis is what
the page showed when the owner's latest reading was saved. The basis held now moves with each refresh. "Since your
reading" (since) compares the reading's basis with now, and before a first reading the pinned basis with now.

basis_id is the digest a reading's save is bound to: anything the page shows that can change is in the basis, so it
changes the id, with one exception. What chain_served serves under a link's `current` (a fuels item's title, author,
review state and sources, with Rests on's last sentence naming it, CURRENT_ITEM) is shown labelled as current and is
outside the basis, so a change to it changes no id. Pure functions over what chain_compare.held_now returned; nothing
here reads, writes or fetches.
"""
from typing import Literal

from . import event_inbox, fuels_changes, store

EARLIER_GONE = "The snapshot {whose} is not on this machine, so prices cannot be compared with it."
NONE_NOW = "No verified fuels snapshot is held now."
WATCHED_NOTE = "Listed because they come from a source this chain watches. Nothing matched them to it."
COUNTED_CASES = ("new", "revised", "new_and_revised")  # Same data and not comparable are listed, not counted.
CITED_CHANGES = ("changed", "context_changed")  # A cited link's states "Since your reading" lists (chain_compare).
WHOSE = {"reading": "your reading saw", "pin": "this version was pinned on"}


def _chain(version: dict) -> dict:
    return {"id": version["id"], "version": version["version"], "sha256": version.get("sha256")}


def _steps(version: dict) -> dict:
    return {link["id"]: step for step, link in enumerate(version["links"], start=1)}


def basis(version: dict, now: dict, approval_id: str | None) -> dict:
    """The basis held now (``now`` is chain_compare.held_now of ``version``), for the approval ``approval_id``.
    "entry" and "snapshot" are None when the machine holds no such entry or the chain pins no snapshot; an unreadable
    watched source has ids None; unreadable copper records list the pinned documents unread, with no thesis."""
    pin = version["pin"]
    held = now["entry"]
    entry = None if held is None else {"item_id": held["item_id"], "content_sha256": held["content_sha256"],
                                       "version": held["version"], "versions": held["versions"]}
    copper = now["copper"]
    documents, thesis = [], None
    if pin["copper"] is not None and copper is not None:
        if "problem" in copper:
            documents = [{"ref": item["ref"], "acquisition_sha256": None, "state": "unreadable"}
                         for item in pin["copper"]["documents"]]
        else:
            states = copper["document_states"]
            documents = [{"ref": item["ref"], "acquisition_sha256": states[item["ref"]]["acquisition_sha256"],
                          "state": states[item["ref"]]["state"]} for item in pin["copper"]["documents"]]
            if copper["thesis"]["version"] is not None:
                thesis = {"version": copper["thesis"]["version"], "sha256": copper["thesis"]["sha256"]}
    return {"chain": _chain(version), "approval_id": approval_id, "entry": entry,
            "snapshot": now["snapshots"]["latest_id"] if pin["snapshot"] is not None else None,
            "documents": documents, "thesis": thesis, "cited": dict(now["cited"]), "steps": _steps(version),
            "watch": [{"source": source, "ids": now["watch"][source]["ids"]} for source in version["watch"]]}


def basis_id(basis: dict) -> str:
    return store.digest(basis)


def pinned_basis(version: dict) -> dict:
    """The basis the version's pin holds: no approval, every cited line the pinned words."""
    pin = version["pin"]
    event = pin["event"]
    entry = None if event["kind"] != "inbox" else {key: event[key] for key in
                                                    ("item_id", "content_sha256", "version", "versions")}
    copper = pin["copper"]
    return {"chain": _chain(version), "approval_id": None, "entry": entry,
            "snapshot": pin["snapshot"]["id"] if pin["snapshot"] is not None else None,
            "documents": [] if copper is None else [{"ref": item["ref"], "acquisition_sha256": item["acquisition"]["sha256"],
                                                      "state": "verified"} for item in copper["documents"]],
            "thesis": None if copper is None else {"version": copper["thesis"]["version"],
                                                   "sha256": copper["thesis"]["sha256"]},
            "cited": {item["link"]: "same" for item in pin["cited"]}, "steps": _steps(version),
            "watch": [{"source": item["source"], "ids": item["ids"]} for item in pin["watch"]]}


def _prices(then: dict, now: dict, against: str) -> dict | None:
    earlier, held = then["snapshot"], now["snapshots"]
    if earlier is None or earlier == held["latest_id"]:
        return None
    if held["latest_id"] is None:
        return {"kind": "prices", "change": None, "lines": [NONE_NOW], "counted": False}
    if earlier not in held["by_id"]:
        return {"kind": "prices", "change": None, "lines": [EARLIER_GONE.format(whose=WHOSE[against])],
                "counted": False}
    change = fuels_changes.compare_snapshots(held["by_id"][earlier], held["by_id"][held["latest_id"]])
    return {"kind": "prices", "change": change, "lines": fuels_changes.lines(change, against),
            "counted": change["case"] in COUNTED_CASES}


def _watched(then: dict, now_basis: dict, now: dict, pinned: dict | None) -> list[dict]:
    before = {item["source"]: item["ids"] for item in then["watch"]}
    for item in (pinned or {"watch": []})["watch"]:  # A source unreadable when the reading was saved: the pin's ids.
        if before.get(item["source"]) is None:
            before[item["source"]] = item["ids"]
    items = []
    for item in now_basis["watch"]:
        source, ids = item["source"], item["ids"]
        label = event_inbox.SOURCES[source].label
        if ids is None:
            items.append({"kind": "watched", "source": source, "label": label, "state": "unreadable", "entries": [],
                          "counted": False})
        elif before.get(source) is not None:
            new = sorted((now["watch"][source]["entries"][ident] | {"id": ident} for ident in set(ids) - set(before[source])),
                         key=lambda entry: (entry["first_seen_at"], entry["id"]))
            if new:
                items.append({"kind": "watched", "source": source, "label": label, "state": "ok",
                              "entries": [{key: entry[key] for key in ("id", "title", "link", "first_seen_at")}
                                          for entry in new], "counted": True})
    return items


def since(then: dict, now_basis: dict, now: dict, against: Literal["reading", "pin"],
          pinned: dict | None = None) -> dict:
    """{"against", "items", "counted"}: what is new or changed from ``then`` (the reading's basis, or the pinned one
    before a reading) to now, in the order prices, entry, watched, document, thesis, cited. Same data and a source that
    cannot be read are listed and not counted. ``now`` is chain_compare.held_now's dict for the same version. A cited
    item names its link's state, "changed" (its words) or "context_changed" (what it shows beside them), and is listed
    only while that state differs from the link's state in ``then``.

    ``pinned`` is pinned_basis(version); Task 9 passes it whenever ``against == "reading"``. A watched source whose
    archive could not be read when the reading was saved has no earlier ids; its entries are then compared with the
    pinned basis's ids (the pin refuses an unreadable archive), so nothing held since is recorded as seen unshown. Without
    ``pinned`` such a source is skipped."""
    items = []
    prices = _prices(then, now, against)
    if prices is not None:
        items.append(prices)
    before, after = then["entry"], now_basis["entry"]
    if before is not None and after is not None and before["content_sha256"] != after["content_sha256"]:
        items.append({"kind": "entry", "from": before["version"], "to": after["version"], "counted": True})
    items += _watched(then, now_basis, now, pinned)
    held = {item["ref"]: item["acquisition_sha256"] for item in then["documents"]}
    for item in now_basis["documents"]:
        was = held.get(item["ref"])
        if was is not None and item["acquisition_sha256"] is not None and was != item["acquisition_sha256"]:
            items.append({"kind": "document", "ref": item["ref"], "counted": True})
    was, is_now = then["thesis"], now_basis["thesis"]
    if was is not None and is_now is not None and was != is_now:
        items.append({"kind": "thesis", "from": was["version"], "to": is_now["version"], "counted": True})
    for link, state in now_basis["cited"].items():
        if state in CITED_CHANGES and then["cited"].get(link) != state:
            items.append({"kind": "cited", "link": link, "step": now_basis["steps"][link], "state": state,
                          "counted": True})
    return {"against": against, "items": items, "counted": sum(item["counted"] for item in items)}
