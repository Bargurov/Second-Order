"""Read rules for the Economic Mechanism Graph: what the field of a pinned source says, and the state its kind gives it.

Code, never the projection, decides what a source field says and its evidence state. The state comes from the field's
kind: a cited and located step is supported, a step with no evidence is missing, reasoning, flips and exposures that
may be affected are hypotheses, a pointer to another object is a reference. Nothing raises a state.
Stage 1 reads link cards, the link-card index and (for provenance) the fuels transmission file.
"""
from __future__ import annotations

import re

from second_order.mechanism_graph import GraphRefused, Source, pointer_get

CARD_PART = re.compile(r"/(path|conditional_reasoning|exposures|transmission_refs|figures|open_questions)/(\d+)"
                       r"(/flip_condition)?")


def object_label(source: Source) -> str:
    doc, kind = source.doc, source.kind
    if kind == "link_card":
        return f"Link card \u00b7 {doc['title']}"
    if kind == "link_card_index":
        return f"Link card index \u00b7 {doc['anchor']['title']}"
    if kind == "fuels_transmission":
        return "Fuels transmission channels"
    return kind


def provenance(source: Source) -> dict:
    """The source object's identity, version, dates and review status, as the object itself records them."""
    doc, kind = source.doc, source.kind
    info = {"object": object_label(source), "kind": kind, "path": source.path, "sha256": source.sha256,
            "version": source.version, "published_on": source.published_on, "route": source.route}
    if kind == "link_card":
        info.update(prepared_by=doc["prepared_by"], prepared_on=doc["prepared_on"],
                    review=f"{doc['status']} \u00b7 {doc['effect_state']}",
                    review_text="AI draft, proposed by the assistant. Owner decisions are read from the review "
                                "ledger, not from the card.",
                    research_use=doc["research_use"])
    elif kind == "fuels_transmission":  # the review fields are read live (they are never pinned)
        review = doc.get("review") if isinstance(doc.get("review"), dict) else {}
        state, on = review.get("state"), review.get("reviewed_on")
        text = "AI-drafted general channels; " + (
            f"marked {state} in the file" + (f", on {on}" if isinstance(on, str) and on else "") + "."
            if isinstance(state, str) and state else "the file records no review state.")
        info.update(prepared_by=doc.get("author"), prepared_on=doc.get("prepared_on"),
                    review=state if isinstance(state, str) else None, review_text=text)
    elif kind == "link_card_index":
        info.update(review="index", review_text="The report the cards hang on; an anchor, not evidence of an effect.")
    return info


# ---------- evidence ----------

def source_meta(src: dict) -> dict:
    return {"publisher": src.get("publisher"), "title": src.get("title"), "date": src.get("date"),
            "url": src.get("url"), "locator": src.get("locator"), "checked_on": src.get("checked_on")}


def card_evidence(card: dict, ids: list[str]) -> list[dict]:
    figures = {f["id"]: f for f in card["figures"]}
    passages = {p["id"]: p for p in card["passages"]}
    out = []
    for eid in ids:
        if eid in passages:
            p = passages[eid]
            out.append({"kind": "passage", "id": eid, "says": p["states"], **source_meta(p["source"])})
        elif eid in figures:
            f = figures[eid]
            if f.get("basis") == "share":
                whole = (f.get("denominator") or {}).get("label")
            else:
                whole = f"{f['label']} {f['scope']}" if f.get("scope") else f["label"]
            item = {"kind": "figure" if f["kind"] == "reported" else "computed figure", "id": eid, "whole": whole,
                    "says": f"{f['label']}: {f['value']} {f['unit']}"
                            + (f" \u00b7 {f['period']}" if f.get("period") else ""),
                    "period": f.get("period"), "scope": f.get("scope")}
            if f.get("source"):
                item.update(source_meta(f["source"]))
            if f.get("calculation"):
                calc = f["calculation"]
                ins = [i for i in (calc.get("numerator"), (f.get("denominator") or {}).get("figure")) if i]
                item.update(calculation=calc["note"], inputs=ins, publisher="This project (computed)",
                            title=calc["formula"],
                            inputs_located=all(i in figures and figures[i]["kind"] == "reported"
                                               and (figures[i].get("source") or {}).get("locator") for i in ins))
            out.append(item)
        else:
            raise GraphRefused(f"card {card['id']}: evidence id {eid} resolves to nothing")
    return out


def located(item: dict) -> bool:
    """A cited place: a locator, or, for a figure this project computed, located reported inputs."""
    if item.get("kind") == "computed figure":
        return bool(item.get("inputs")) and bool(item.get("inputs_located"))
    return bool(item.get("locator"))


def card_questions(card: dict, ids: set[str]) -> list[dict]:
    return [{"id": q["id"], "text": q["question"]} for q in card["open_questions"] if ids & set(q["about"])]


# ---------- record ----------

def record(sources: dict[str, Source], ref: str, pointer: str) -> dict:
    """What the field at ref+pointer says, with the state its kind gives it. ``search`` defaults to ``text``."""
    rec = _record(sources, ref, pointer)
    rec.setdefault("search", rec["text"])
    return rec


def _record(sources: dict[str, Source], ref: str, pointer: str) -> dict:
    source = sources[ref]
    doc, kind = source.doc, source.kind
    value = pointer_get(doc, pointer)
    rec = {"pointer": pointer, "source": ref, "qualifiers": [], "reasoning": [], "conditions": [], "evidence": [],
           "questions": [], "gaps": [], "refs": [], "direction": None, "role": None, "dates": []}

    if kind == "link_card_index" and pointer == "/anchor/title":
        anchor = doc["anchor"]
        rec.update(kind="anchor", state="anchor", text=value, structure={"anchor": True}, evidence=[{
            "kind": "report", "id": anchor["id"], "says": anchor["title"], "publisher": anchor["publisher"],
            "title": anchor["title"], "date": anchor["date"], "url": anchor["url"], "locator": "the whole report"}])
        rec["dates"].append(f"Report dated {anchor['date']}")
        return rec

    if kind == "link_card":
        m = CARD_PART.fullmatch(pointer)
        if not m:
            raise GraphRefused(f"link card: no rule reads {pointer}")
        _card_record(rec, doc, value, m.group(1), int(m.group(2)), bool(m.group(3)))
        for e in rec["evidence"]:
            if e.get("period"):
                rec["dates"].append(f"Figure period: {e['period']}")
            if e.get("date"):
                rec["dates"].append(f"{e.get('publisher')}: dated {e['date']}")
        return rec

    raise GraphRefused(f"{kind}: no rule reads {pointer}")


def _card_record(rec: dict, doc: dict, value, part: str, index: int, flip: bool) -> None:
    if part == "path":
        ev = card_evidence(doc, value["evidence"])
        state = "supported" if ev and all(located(e) for e in ev) else "missing"
        rec.update(kind="step", state=state, text=value["step"], evidence=ev)
        if any(e["kind"] == "computed figure" for e in ev):
            rec["qualifiers"].append("computed")
        rec["questions"] = card_questions(doc, {value["id"], *value["evidence"]})
        if state == "missing":
            rec["gaps"].append({"kind": "missing", "text": "The card cites evidence that is not located at a place in "
                                                           "its source." if ev else
                                "The card cites no evidence for this step."})
    elif part == "conditional_reasoning":
        rec.update(kind="conditional", state="hypothesis", text=value)
        rec["gaps"].append({"kind": "note", "text": "Conditional reasoning: the card cites no source for it."})
    elif part == "exposures" and flip:
        rec.update(kind="flip", state="hypothesis", text=value, bind_text=value,
                   structure={"to_name": doc["exposures"][index]["name"]})
    elif part == "open_questions":
        rec.update(kind="question", state="missing", text=value["question"],
                   questions=[{"id": value["id"], "text": value["question"]}])
        rec["gaps"].append({"kind": "missing", "text": "The card asks this and cannot answer it: no held source "
                                                       "states it."})
    elif part == "exposures":
        ev = card_evidence(doc, value["evidence"])
        # affected passes the card validator only on direct evidence, so it is supported when that evidence is
        # located; may_be_affected is always a hypothesis.
        state = "supported" if value["effect_state"] == "affected" and ev and all(located(e) for e in ev) \
            else "hypothesis"
        rec.update(kind="exposure", state=state, direction=value["direction"], role=value["role"],
                   text=value["reason"], search=f"{value['name']} {value['direction']}: {value['reason']}",
                   bind_text=value["reason"], conditions=[value["flip_condition"]], evidence=ev,
                   structure={"to_name": value["name"]})
        rec["qualifiers"].append("background evidence" if ev else "no evidence cited")
        rec["questions"] = card_questions(doc, {value["id"]})
        if value["exposure_figure"] is None:
            rec["gaps"].append({"kind": "note", "text": "No exposure figure: nothing held measures how much of "
                                                        "this exposure the disruption reaches."})
    elif part == "transmission_refs":
        rec.update(kind="reference", state="reference", text=f"transmission:{value}", refs=[f"transmission:{value}"])
    elif part == "figures":
        ev = card_evidence(doc, [value["id"]])
        ok = located(ev[0])
        state = ("supported" if value["kind"] == "reported" else "computed") if ok else "missing"
        rec.update(kind="observation", state=state, text=ev[0]["says"], evidence=ev)
        if not ok:
            rec["gaps"].append({"kind": "missing", "text": "The figure cites no located source."})
