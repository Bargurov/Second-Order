"""thesis-view-0.2: a thesis-0.2 version's own parts as served (thesis_chain), built with thesis_view's element
record so a cell, a reading or an observation is checked exactly as every other element is.

Elements: each covered or partial cell (cell-<stage>-<question>), each reading, the readings' together statement
(readings-together), each observation, the line saying how far the observations reach (observations-through) and each
reference's contrast (reference-<id>), in that order. Each lists its items, sources and not_found and has a state; one
that is not available shows its frame only (a cell's id, stage, question, coverage and, for a partial cell, what is
missing; a reading's id, its title unless it holds a digit, its economic logic and what would weaken it, none of which
states a figure), with every content field null. A cell that is not covered is not an element: it shows its reason,
always. A reference is served as written, since the app never reads it: its note, scope and check are the author's
record, and its contrast is an element like any other; the observations name the links shown apart from them.

Reads only: nothing here reads a file, writes, fetches or calls a model.
"""
from . import thesis_chain

VIEW_VERSION = "thesis-view-0.2"
COVERAGE_LABELS = {
    "covered": "Covered: answered for the whole stage from the retained sources it cites, at the places cited",
    "partial": "Partial: answered only for one company, one country or part of the question; the cell says what was "
               "measured and what is missing",
    "not_covered": "Not covered: no retained source answers this question for this stage; the reason says why"}
USE_LABELS = {
    "link": "Linked, not retained: the app never reads it, and only what its note states, attributed, is shown",
    "not_used": "Not used: a source decision, with its reason; nothing from it appears in a cell"}
LOGIC_LABEL = "Economic logic: reasoning, not a statement any source makes"


def _cells(e, thesis: dict) -> tuple[list[dict], list[dict]]:
    cells, elements = [], []
    for cell in thesis["chain"]["cells"]:
        frame = {"id": thesis_chain.cell_id(cell["stage"], cell["question"]), "stage": cell["stage"],
                 "question": cell["question"], "coverage": cell["coverage"], "missing": cell["missing"]}
        if cell["coverage"] == "not_covered":
            cells.append({**frame, "reason": cell["reason"]})
            continue
        shown = e.element({**frame, "reason": None}, cell["statement"]["cites"],
                          {"statement": e.statement(cell["statement"]), "period": cell["period"],
                           "scope": cell["scope"]})
        cells.append(shown)
        elements.append(shown)
    return cells, elements


def _readings(e, thesis: dict) -> tuple[dict, list[dict]]:
    readings = thesis["readings"]
    items = [e.element({"id": item["id"], "title": item["title"], "logic": item["logic"],
                        "weakened_by": item["weakened_by"]}, item["statement"]["cites"],
                       {"statement": e.statement(item["statement"])}) for item in readings["items"]]
    together = e.element({"id": thesis_chain.TOGETHER_ID}, readings["together"]["cites"],
                         {"statement": e.statement(readings["together"])})
    return {"plain": readings["plain"], "logic_label": LOGIC_LABEL, "topics": dict(thesis_chain.TOPICS),
            "items": items, "together": together}, [*items, together]


def _observations(e, thesis: dict) -> tuple[dict, list[dict]]:
    observations = thesis["observations"]
    items = [e.element({"id": item["id"]}, item["statement"]["cites"],
                       {"as_of": item["as_of"], "statement": e.statement(item["statement"])})
             for item in observations["items"]]
    through = e.element({"id": thesis_chain.THROUGH_ID}, observations["through"]["cites"],
                        {"statement": e.statement(observations["through"])})
    return ({"plain": observations["plain"], "items": items, "through": through,
             "separate": list(observations["separate"])}, [*items, through])


def _references(e, thesis: dict) -> tuple[list[dict], list[dict]]:
    shown, elements = [], []
    for item in thesis["references"]:
        contrast = None
        if item["contrast"] is not None:
            contrast = e.element({"id": f"reference-{item['id']}"}, item["contrast"]["cites"],
                                 {"statement": e.statement(item["contrast"])})
            elements.append(contrast)
        shown.append({**{key: item[key] for key in ("id", "use", "publisher", "title", "url", "published_on", "cells",
                                                    "scope", "reason", "years", "note", "checked")},
                      "contrast": contrast})
    return shown, elements


def shown(e, thesis: dict) -> tuple[dict, list[dict]]:
    """({"chain", "readings", "observations", "references"}, the elements among them in reply order) for a thesis-0.2
    version; ``e`` is thesis_view's element record for that version."""
    cells, cell_elements = _cells(e, thesis)
    readings, reading_elements = _readings(e, thesis)
    observations, observation_elements = _observations(e, thesis)
    references, reference_elements = _references(e, thesis)
    chain = {"plain": thesis["chain"]["plain"], "stages": [{"id": key, "label": label} for key, label in
                                                           thesis_chain.STAGES],
             "questions": [{"id": key, "label": label} for key, label in thesis_chain.QUESTIONS],
             "coverage_labels": dict(COVERAGE_LABELS), "use_labels": dict(USE_LABELS), "cells": cells}
    return ({"chain": chain, "readings": readings, "observations": observations, "references": references},
            [*cell_elements, *reading_elements, *observation_elements, *reference_elements])
