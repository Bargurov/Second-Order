"""Exact base linking of CBS price-index months and the reproduction check against CBS's printed changes.

Pure functions over exact `Fraction`s: no file, no network, no float. CBS re-bases its index from time to time; a month
served on a newer base is brought onto the oldest base by the chain's links, and a segment served on a rescaled base
is first multiplied by 1/scale. Nothing is ever given a factor it was not derived from: a month whose base has no
factor is `unlinked` and is left out of every check.

Entry shapes of `reproduction` (the view copies them as they are; every number is text):
  checked entry (in `ties` and `mismatches`):
    {"period": "YYYY-MM", "field": "percent" | "percent_year", "printed": "<text as served>",
     "other": "YYYY-MM" (the month compared with: the month before, or twelve months before),
     "exact": "<the exact change in percent as a Fraction's text, e.g. '5/4' or '-3/8'>",
     "link": {"from": <base id of `other`>, "to": <base id of `period`>}}
  not_reproducible entry (the other month is not served; never a mismatch):
    {"period", "field", "printed", "other"}
Result: {"verified": no mismatch, "checked": equal + tie + differ, "ties": [...], "mismatches": [...],
         "not_reproducible": [...]}. Entries are in period order, `percent` before `percent_year`."""
import math
from fractions import Fraction

from second_order import cbs_history_rules as rules_file

_FIELDS = ("percent", "percent_year")


def factors(rules: dict, code: int, links: list[dict], newest_base_label: str) -> dict[str, Fraction]:
    """Base identity id -> factor taking that identity's served value onto the oldest base: the product of the link
    coefficients of the entries older than the identity's label, divided by the identity's scale. Identities on labels
    newer than `newest_base_label` are absent. `links` (newest first) must name exactly the labels older than it."""
    bases = rules_file.series_rules(rules, code)["bases"]
    labels = []
    for base in bases:
        if base["label"] not in labels:
            labels.append(base["label"])  # oldest first
    if newest_base_label not in labels:
        raise ValueError("the chain's newest base is not a base of the series")
    if [link["base_label"] for link in links] != rules_file.older_labels(rules, code, newest_base_label):
        raise ValueError("the chain's links do not name the bases older than its newest base, newest first")
    coeffs = [Fraction(link["coeff"]) for link in links]
    newest = labels.index(newest_base_label)
    out = {}
    for base in bases:
        index = labels.index(base["label"])
        if index > newest:
            continue
        product = Fraction(1)
        # entry k names the label at position newest - 1 - k, so the entries older than this label are coeffs[newest - index:]
        for coeff in coeffs[newest - index:]:
            product *= coeff
        out[base["id"]] = product / Fraction(base["scale"])
    return out


def linked(rows: dict[str, dict], factors: dict[str, Fraction]) -> tuple[dict[str, Fraction], list[dict]]:
    """(period -> level on the oldest base, unlinked). A row whose `base_id` is None or has no factor is listed as
    {"period", "base_id"} and gets no level."""
    levels = {}
    unlinked = []
    for period in sorted(rows):
        base_id = rows[period].get("base_id")
        if base_id is None or base_id not in factors:
            unlinked.append({"period": period, "base_id": base_id})
        else:
            levels[period] = Fraction(rows[period]["value"]) * factors[base_id]
    return levels, unlinked


def judge(exact: Fraction, printed: str) -> str:
    """"equal" when the printed one-decimal figure is the exact percent rounded to one decimal; "tie" when the exact
    percent lies exactly halfway between two one-decimal figures and the printed one is either; else "differ"."""
    tenths = Fraction(exact) * 10
    low = math.floor(tenths)
    shown = Fraction(printed) * 10
    if tenths - low == Fraction(1, 2):
        return "tie" if shown in (low, low + 1) else "differ"
    return "equal" if shown == round(tenths) else "differ"


def _shift(period: str, months: int) -> str:
    index = int(period[:4]) * 12 + int(period[5:]) - 1 - months
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


def reproduction(rows: dict[str, dict], levels: dict[str, Fraction], through: str | None = None) -> dict:
    """Check every printed monthly and 12-month change of the months up to `through` (all when None) against the
    linked levels. See the module docstring for the entries."""
    ties, mismatches, not_reproducible = [], [], []
    checked = 0
    for period in sorted(rows):
        if through is not None and period > through:
            continue
        for field, back in (("percent", 1), ("percent_year", 12)):
            printed = rows[period].get(field)
            if printed is None:
                continue
            other = _shift(period, back)
            if other not in rows:
                not_reproducible.append({"period": period, "field": field, "printed": printed, "other": other})
                continue
            if period not in levels or other not in levels:
                continue
            if levels[other] == 0:
                verdict, exact = "differ", None
            else:
                exact = (levels[period] / levels[other] - 1) * 100
                verdict = judge(exact, printed)
            checked += 1
            entry = {"period": period, "field": field, "printed": printed, "other": other,
                     "exact": "undefined" if exact is None else str(exact),
                     "link": {"from": rows[other]["base_id"], "to": rows[period]["base_id"]}}
            if verdict == "tie":
                ties.append(entry)
            elif verdict == "differ":
                mismatches.append(entry)
    return {"verified": not mismatches, "checked": checked, "ties": ties, "mismatches": mismatches,
            "not_reproducible": not_reproducible}
