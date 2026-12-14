"""SYNTHETIC thesis-0.2 parts for the supply chain tests (thesis_chain, thesis_chain_view): every value is made up.

chain_v2(v1, root) is the synthetic version 1 (tests/thesis_fakes.py) moved to thesis-0.2 as version 2: one note
appended to the log and the four parts a 0.2 file adds, citing only version 1's synthetic figures and passages. Five
cells are covered, each drawing on one source (so removing that source withholds that cell alone): mining quantity
(usgs-2026, CSV), mining control (sec-producer-2025, HTML), smelting and refining price (worldbank, XLSX), end-use
quantity (iea-2026, XLSX) and end-use control (iea-2021, PDF); one is partial, end-use price (sec-maker-2025, HTML: one
company's price, with what is missing); the other nineteen are not covered. Two readings, a together statement, one
observation with the line saying how far the observations reach, and three references: a checked link with a note and
a contrast (also shown apart from the observations), an unchecked link and a source not used.
"""
import copy
from pathlib import Path

import thesis_fakes

STAGES = ("mining", "concentrate", "smelting-refining", "semis", "end-use")  # Stated here, not imported.
QUESTIONS = ("quantity", "price", "control", "rigidity", "inventories")
V2_ON = thesis_fakes.V2_ON
NOT_COVERED = "Synthetic: no retained source states this for the stage."
COVERED = {  # (stage, question) -> (status, text, period, scope, cites)
    ("mining", "quantity"): ("stated", "Synthetic world mine production was 23,300 kt in 2025.", "2025",
                             "Synthetic world", ["usgs26-mine-2025"]),
    ("mining", "control"): ("stated", "Synthetic Producer Corp. states copper sales of 4,120 million pounds in 2025.",
                            "Fiscal 2025", "One synthetic producer", ["producer-sales-2025"]),
    ("smelting-refining", "price"): ("stated", "The synthetic monthly copper price was 9,500 USD per tonne in October "
                                               "2026.", "October 2026", "Synthetic monthly series",
                                     ["wb-copper-2026m10"]),
    ("end-use", "quantity"): ("interpretation", "Synthetic reading: total demand reaches 29,500 kt in 2030 in the "
                                                "projection.", "2030, Synthetic STEPS", "Synthetic world",
                              ["iea26-demand-2030"]),
    ("end-use", "control"): ("stated", "Synthetic: building construction remains the largest single use of copper.",
                             "As of the synthetic 2021 report", "Synthetic world", ["iea21-construction"]),
}
PARTIAL = {  # (stage, question) -> (status, text, period, scope, missing, cites)
    ("end-use", "price"): ("stated", "Synthetic Maker states an average selling price of $45,000 per vehicle in 2025.",
                           "2025", "One synthetic maker: the price of its vehicles, not of the copper in them",
                           "Synthetic: what end users pay for the copper in goods, for the stage as a whole.",
                           ["maker-price-2025"]),
}
MISSING = PARTIAL[("end-use", "price")][4]
THROUGH = ("Synthetic: the saved observations reach 2 November 2026; the price is the monthly average of October "
           "2026.")
CHECKED_SHA = "a" * 64


def statement(status: str, text: str, *cites: str) -> dict:
    return {"status": status, "text": text, "cites": list(cites)}


def cell(stage: str, question: str) -> dict:
    if (stage, question) in COVERED:
        status, text, period, scope, cites = COVERED[(stage, question)]
        return {"stage": stage, "question": question, "coverage": "covered",
                "statement": statement(status, text, *cites), "period": period, "scope": scope, "reason": None,
                "missing": None}
    if (stage, question) in PARTIAL:
        status, text, period, scope, missing, cites = PARTIAL[(stage, question)]
        return {"stage": stage, "question": question, "coverage": "partial",
                "statement": statement(status, text, *cites), "period": period, "scope": scope, "reason": None,
                "missing": missing}
    return {"stage": stage, "question": question, "coverage": "not_covered", "statement": None, "period": None,
            "scope": None, "reason": NOT_COVERED, "missing": None}


def parts() -> dict:
    """The four thesis-0.2 parts, synthetic."""
    return {
        "chain": {"plain": "Synthetic: each row is a stage and each column a question; an empty cell says why.",
                  "cells": [cell(stage, question) for stage in STAGES for question in QUESTIONS]},
        "readings": {
            "plain": "Synthetic: two readings of one observation, side by side.",
            "together": statement("interpretation", "Synthetic: both readings can hold at once; demand of 29,500 kt "
                                                    "in 2030 does not decide between them.", "iea26-demand-2030"),
            "items": [
                {"id": "reading-mine-supply", "title": "Synthetic constrained mine supply",
                 "statement": statement("interpretation", "Synthetic reading: mines added little, with world mine "
                                                          "production at 23,300 kt in 2025.", "usgs26-mine-2025"),
                 "logic": [{"topic": "supply-rigidity", "text": "Synthetic: output that cannot respond quickly."},
                           {"topic": "scarcity-rent", "text": "Synthetic: a scarce input earns more than its cost."}],
                 "weakened_by": [{"text": "Synthetic: mine output rising faster.", "refs": ["mine-output-rising"]},
                                 {"text": "Synthetic: projected supply above the threshold.",
                                  "refs": ["supply-above"]}]},
                {"id": "reading-smelting-capacity", "title": "Synthetic excess smelting capacity",
                 "statement": statement("interpretation", "Synthetic reading: one producer's sales reached 4,120 "
                                                          "million pounds in 2025.", "producer-sales-2025"),
                 "logic": [{"topic": "shutdown-conditions", "text": "Synthetic: a plant runs while revenue covers "
                                                                    "its variable costs."}],
                 "weakened_by": [{"text": "Synthetic: capacity cut with fees still low.", "refs": []}]}]},
        "observations": {
            "plain": "Synthetic: dated observations, kept apart from the structural view.",
            "items": [{"id": "obs-price", "as_of": "October 2026",
                       "statement": statement("stated", "The synthetic monthly price was 9,500 USD per tonne in "
                                                        "October 2026.", "wb-copper-2026m10")}],
            "through": statement("interpretation", THROUGH, "wb-copper-2026m10"),
            "separate": ["synthetic-balance-link"]},
        "references": [
            {"id": "synthetic-balance-link", "use": "link", "publisher": "Synthetic Study Group",
             "title": "Synthetic Forecast 2026/2027", "url": "https://example.org/synthetic/forecast.pdf",
             "published_on": "2026-10-14", "cells": ["smelting-refining.quantity"],
             "scope": "Synthetic refined balance for 2026 and 2027", "reason": "Synthetic: linked, not retained.",
             "years": ["2026", "2027"], "note": "Synthetic Study Group forecasts a surplus in 2026 and in 2027.",
             "checked": {"on": V2_ON, "what": "Synthetic: the original, read from its text layer",
                         "sha256": CHECKED_SHA},
             "contrast": statement("interpretation", "Synthetic: the dataset looks to 2030 instead.",
                                   "iea26-demand-2030")},
            {"id": "synthetic-unchecked-link", "use": "link", "publisher": "Synthetic Miner",
             "title": "Synthetic insight article", "url": "https://example.org/synthetic/insight",
             "published_on": None, "cells": ["mining.rigidity"], "scope": "Synthetic estimate of ore grades",
             "reason": "Synthetic: the site refused an automated read.", "years": [], "note": None, "checked": None,
             "contrast": None},
            {"id": "synthetic-not-used", "use": "not_used", "publisher": "Synthetic Research Ltd",
             "title": "Synthetic discoveries research", "url": "https://example.org/synthetic/discoveries",
             "published_on": None, "cells": ["mining.rigidity"], "scope": "Synthetic discovery statistic",
             "reason": "Synthetic: no permission to retain it was given.", "years": [], "note": None,
             "checked": None, "contrast": None}],
    }


def chain_v2(v1: dict, root: Path) -> dict:
    """The SYNTHETIC version 1 as a thesis-0.2 version 2, its source entries re-read from the records under
    ``root``."""
    v2 = copy.deepcopy(v1)
    v2.update({"thesis_version": "thesis-0.2", "version": 2, "previous_version": 1, "prepared_on": V2_ON,
               "sources": thesis_fakes.source_entries(root), **parts()})
    v2["log"].append({"date": V2_ON, "kind": "note", "refs": [],
                      "text": "Synthetic: the supply chain table, two readings and dated observations were added."})
    return v2
