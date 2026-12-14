"""A company's page.json checked and resolved against the records and passages as sent (company_core).

Every text block ({kind, text, passages?}) is sent in segments, with the state of what it names: a block that names a
withheld figure or passage sends no words, only what it names. Every other string under a text key is the page's own
words and keeps the prose rule (company_core.prose); record keys name known records, passage lists known passages, and
a page holds no numbers. company_research_view walks FCX's page (company-page-0.2) with the defaults;
company_valero_view walks a company-page-0.3 page with more text keys, rules for its own keys and a check on every
record a part names.
"""
from decimal import Decimal

from .company_core import CompanyRefused, _check, prose, segments, unverified_text

BLOCK_KINDS = ("observation", "computed", "estimate", "company_reason", "reading", "note")
LINKS = ("stated", "conditional", "not_measured")
TEXT_KEYS = {"text", "title", "label", "teaser", "question", "measure", "per", "period_text", "effect_on",
             "conditions", "caption", "compare_label", "heading", "kicker", "name", "short", "place", "what",
             "reported", "note_label"}
REF_KEYS = {"record", "value", "compare"}


def one_of(allowed: tuple):
    """A rule for a key whose value is one of a fixed list."""
    def rule(value, here: str, root: str):
        _check(value in allowed, here, f"expected one of {', '.join(allowed)}")
        return value
    return rule


def walker(records: dict, passages: dict, sources: dict, company, *, text_keys=frozenset(TEXT_KEYS), rules=None,
           on_ref=None, block_fields=False):
    """walk(node, where, root) -> the node resolved. ``rules`` maps a key to rule(value, here, root) -> value (by
    default only "link", one of LINKS); ``on_ref(record id, here, root, block)`` sees every record a part names,
    ``root`` being the page part it sits in and ``block`` the text block naming it (in its words or its own keys), or
    None; with ``block_fields`` a block's other keys are checked as any part's keys are."""
    rules = {"link": one_of(LINKS), **(rules or {})}

    def ref(value, where: str, root: str, named_in=None):
        _check(isinstance(value, str) and value in records, where, "names an unknown record")
        if on_ref is not None:
            on_ref(value, where, root, named_in)

    def block(item: dict, where: str, root: str) -> dict:
        _check(item.get("kind") in BLOCK_KINDS, f"{where}.kind", f"expected one of {', '.join(BLOCK_KINDS)}")
        prose(item.get("text"), f"{where}.text", placeholders=True)
        cited = item.get("passages", [])
        _check(isinstance(cited, list) and all(isinstance(p, str) and p in passages for p in cited),
               f"{where}.passages", "names an unknown passage")
        parts = segments(item["text"])
        refs = [piece["ref"] for piece in parts if "ref" in piece]
        for name in refs:
            ref(name, f"{where}.text", root, item)
        blocked = sorted({name for name in refs if records[name]["state"] != "available"}
                         | {name for name in cited if passages[name]["state"] != "available"})
        bad = {sid for name in refs for sid in records[name].get("rests_on", [])
               if sources[sid]["state"] != "verified"} | {passages[name]["source"] for name in cited
                                                          if passages[name]["state"] != "available"}
        others = {key: value for key, value in item.items() if key not in ("kind", "text", "passages")}
        extra = fields(others, where, root, item) if block_fields else \
            {key: walk(value, f"{where}.{key}", root) for key, value in others.items()}
        # A withheld line sends no words, only what it names: its words may say what the unverified document says.
        return {**extra, "kind": item["kind"], "segments": None if blocked else parts, "refs": refs, "passages": cited,
                "state": "withheld" if blocked else "available",
                "problem": None if not blocked else unverified_text("this line", bad, company) if bad else
                f"Not shown: this line uses {', '.join(blocked)}, which is not shown."}

    def fields(node: dict, where: str, root: str, named_in=None) -> dict:
        out = {}
        for key, value in node.items():
            here, part = f"{where}.{key}", root or key  # a top-level key names the page part below it
            if key in text_keys:
                prose(value, here, placeholders=False)
                out[key] = value
            elif key in REF_KEYS:
                if value is not None:
                    ref(value, here, part, named_in)
                out[key] = value
            elif key == "ids":
                _check(isinstance(value, list), here, "expected a list")
                for at, item in enumerate(value):
                    if item is not None:
                        ref(item, f"{here}[{at}]", part, named_in)
                out[key] = value
            elif key == "passages":
                _check(isinstance(value, list) and all(isinstance(p, str) and p in passages for p in value), here,
                       "names an unknown passage")
                out[key] = value
            elif key in rules:
                out[key] = rules[key](value, here, part)
            else:
                out[key] = walk(value, here, part)
        return out

    def walk(node, where: str, root: str = ""):
        if isinstance(node, dict):
            if "kind" in node and "text" in node:
                return block(node, where, root)
            return fields(node, where, root)
        if isinstance(node, list):
            return [walk(item, f"{where}[{at}]", root) for at, item in enumerate(node)]
        if isinstance(node, (Decimal, bool, int, float)):
            raise CompanyRefused(500, f"{where}: page.json holds no numbers; figures come from the records")
        return node

    return walk
