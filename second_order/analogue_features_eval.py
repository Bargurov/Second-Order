"""The operator evaluator of the feature helper, and the core's state and outcome tables built from it.

Ported from the design prototype's cda_state.py. Every feature at period t reads t and earlier periods only; a missing
figure, a missing reference period or a declared break withholds what depends on it, with the reason; nothing is
filled. Arithmetic is exact (Fraction). Each state lists its exact input observations (series, figure, period), so
shared data between two states is an intersection of input sets, never a guess from calendar proximity.

Rulings: R2, every held outcome entry states the periods it measures, from the definition's spans alone; R3, a followed
series' change is forward cumulative, value(c+h) / value(c) - 1; R4, `use_scope_of` collects the use scope of every
series the tables read.
"""
from datetime import date
from fractions import Fraction

from second_order.analogue_core_contract import CoreRefused
from second_order.analogue_features import available_at, calendar_of

GAP_BREAKS = ("definition", "coverage", "base")  # a regime break never withholds a state or an outcome
BEFORE = "BEFORE_HISTORY: "  # marks a problem caused by the history's start; never shown
BASIS = "scheduled or declared lag, not an observed publication"


def _clean(problem: str | None) -> str | None:
    return None if problem is None else problem.replace(BEFORE, "")


def _merge(*reaches: dict) -> dict:
    out: dict = {}
    for reach in reaches:
        for sid, period in reach.items():
            out[sid] = period if sid not in out else min(out[sid], period)
    return out


def _ref(quantity) -> dict:
    """{"kind", "id"} from {"series": id}, {"feature": id} or {"kind", "id"}."""
    if isinstance(quantity, dict) and set(quantity) == {"kind", "id"}:
        return quantity
    if isinstance(quantity, dict) and len(quantity) == 1 and set(quantity) <= {"series", "feature"}:
        kind, name = next(iter(quantity.items()))
        return {"kind": kind, "id": name}
    raise CoreRefused(f"expected {{\"series\": id}} or {{\"feature\": id}}, not {quantity!r}", 422)


class Evaluator:
    """The features of one definition over one set of prepared series. Results are memoised per (feature, period)."""

    def __init__(self, definition: dict, values: dict, problems: dict | None = None):
        self.d = definition
        self.calendar = calendar_of(definition)
        self.kind = definition["calendar"]["kind"]
        self.values = values
        self.problems = problems or {}
        self.first = {sid: min(series) if series else None for sid, series in values.items()}
        self.memo: dict = {}
        self.read: dict = {}

    def lab(self, period: date) -> str:
        return self.calendar.label(period)

    def series_label(self, sid: str) -> str:
        spec = self.d["series"].get(sid) or self.d["derived"][sid]
        return spec["label"] if "label" in spec else spec["words"]

    def figure(self, sid: str) -> str:
        """What an input observation of `sid` is: its value as printed, or the aggregate of finer figures."""
        spec = self.d["series"][sid]
        return "value" if spec["aggregate"] is None else spec["aggregate"]["how"]

    # ----- one series, one period -----
    def get(self, sid: str, period: date):
        if sid in self.d["derived"]:
            total = Fraction(0)
            for term in self.d["derived"][sid]["terms"]:
                value, problem = self.get(term["series"], period)
                if problem:
                    return None, problem
                total += term["sign"] * value
            return total, None
        series = self.values.get(sid, {})
        if period not in series:
            first = self.first.get(sid)
            if first is None or period < first:
                return None, (f"{BEFORE}no {self.series_label(sid)} figure is held before {self.lab(first)}"
                              if first else f"{BEFORE}no {self.series_label(sid)} figure is held")
            return None, f"no {self.series_label(sid)} figure is held for {self.lab(period)}"
        if series[period] is None:
            reason = self.problems.get(sid, {}).get(period)
            return None, reason or f"the {self.series_label(sid)} figure for {self.lab(period)} has no value"
        return series[period], None

    def operand(self, ref: dict, period: date):
        return self.get(ref["id"], period) if ref["kind"] == "series" else self.feature(ref["id"], period)

    # ----- the norm -----
    def norm_periods(self, t: date) -> list:
        """[(year or None, period)]: the same season in each earlier year, or the trailing periods."""
        rule = self.d["norm"]
        if rule["kind"] == "same_season_trailing_mean":
            return self.calendar.season_references(t, rule["years"])
        return [(None, self.calendar.shift(t, -k)) for k in range(1, rule["periods"] + 1)]

    def norm(self, sid: str, period: date):
        levels = []
        for year, ref in self.norm_periods(period):
            value, problem = self.get(sid, ref)
            if problem:
                which = f"its reference for {year}" if year is not None else "a period of its trailing norm"
                return None, f"no norm for {self.lab(period)}: {which}: {problem}"
            levels.append(value)
        return {"mean": sum(levels) / len(levels), "low": min(levels), "high": max(levels)}, None

    # ----- the features -----
    def feature(self, fid: str, period: date):
        key = (fid, period)
        if key not in self.memo:
            self.memo[key] = self._feature(self.d["features"][fid], period)
        return self.memo[key]

    def _feature(self, spec: dict, t: date):
        op, of, k = spec["op"], spec["of"], spec["k"]
        if op == "value":
            return self.operand(of, t)
        if op in ("norm_gap_pct", "norm_gap"):
            x, problem = self.get(of["id"], t)
            if problem:
                return None, problem
            norm, problem = self.norm(of["id"], t)
            if problem:
                return None, problem
            if op == "norm_gap":
                return x - norm["mean"], None
            if norm["mean"] == 0:
                return None, f"the norm for {self.lab(t)} is zero"
            return (x - norm["mean"]) * 100 / norm["mean"], None
        if op in ("change", "pct_change"):
            now, problem = self.operand(of, t)
            if problem:
                return None, problem
            earlier_period = self.calendar.shift(t, -k)
            earlier, problem = self.operand(of, earlier_period)
            if problem:
                return None, f"the {spec['words']} needs {self.lab(earlier_period)}: {problem}"
            if op == "change":
                return now - earlier, None
            if earlier == 0:
                return None, f"the {spec['words']} divides by zero at {self.lab(earlier_period)}"
            return (now / earlier - 1) * 100, None
        if op == "mean":
            total = Fraction(0)
            for j in range(k):
                value, problem = self.operand(of, self.calendar.shift(t, -j))
                if problem:
                    return None, problem
                total += value
            return total / k, None
        raise CoreRefused(f"unknown operator {op}", 422)

    # ----- reach, inputs and breaks -----
    def reach(self, ref: dict, t: date) -> dict:
        """{series id: the earliest period the operand reads at t}: what a declared break is checked against."""
        if ref["kind"] == "series":
            if ref["id"] in self.d["derived"]:
                return {term["series"]: t for term in self.d["derived"][ref["id"]]["terms"]}
            return {ref["id"]: t}
        spec = self.d["features"][ref["id"]]
        op, of, k = spec["op"], spec["of"], spec["k"]
        if op == "value":
            return self.reach(of, t)
        if op in ("norm_gap_pct", "norm_gap"):
            earliest = min(p for _, p in self.norm_periods(t))
            return _merge(self.reach(of, t), {sid: earliest for sid in self.reach(of, t)})
        if op in ("change", "pct_change"):
            return _merge(self.reach(of, t), self.reach(of, self.calendar.shift(t, -k)))
        return _merge(*[self.reach(of, self.calendar.shift(t, -j)) for j in range(k)])  # mean

    def inputs(self, ref: dict, t: date) -> frozenset:
        """Every (series id, figure, period) the operand reads at t: its exact input observations."""
        key = (ref["kind"], ref["id"], t)
        if key not in self.read:
            self.read[key] = self._inputs(ref, t)
        return self.read[key]

    def _inputs(self, ref: dict, t: date) -> frozenset:
        if ref["kind"] == "series":
            if ref["id"] in self.d["derived"]:
                return frozenset((term["series"], self.figure(term["series"]), t)
                                 for term in self.d["derived"][ref["id"]]["terms"])
            return frozenset({(ref["id"], self.figure(ref["id"]), t)})
        spec = self.d["features"][ref["id"]]
        op, of, k = spec["op"], spec["of"], spec["k"]
        if op == "value":
            return self.inputs(of, t)
        if op in ("norm_gap_pct", "norm_gap"):
            return self.inputs(of, t).union(*[self.inputs(of, p) for _, p in self.norm_periods(t)])
        if op in ("change", "pct_change"):
            return self.inputs(of, t) | self.inputs(of, self.calendar.shift(t, -k))
        return frozenset().union(*[self.inputs(of, self.calendar.shift(t, -j)) for j in range(k)])  # mean

    def series_of(self, ref: dict) -> set:
        """The base series an operand reads (a derived series is its terms)."""
        if ref["kind"] == "series":
            if ref["id"] in self.d["derived"]:
                return {term["series"] for term in self.d["derived"][ref["id"]]["terms"]}
            return {ref["id"]}
        return self.series_of(self.d["features"][ref["id"]]["of"])

    def break_problem(self, matched: list, t: date) -> str | None:
        """A state is not computed when a definition, coverage or base break lies inside what its features read."""
        breaks = sorted((b for b in self.d["breaks"] if b["kind"] in GAP_BREAKS), key=lambda b: b["period"])
        if not breaks:
            return None
        reach = _merge(*[self.reach({"kind": "feature", "id": fid}, t) for fid in matched])
        for item in breaks:
            for sid, earliest in reach.items():
                if (not item["series"] or sid in item["series"]) and earliest < item["period"] <= t:
                    return (f"its state spans the declared {item['kind']} break of {self.lab(item['period'])} "
                            f"({self.series_label(sid)})")
        return None

    def spanned_break(self, start: date, end: date, sids) -> dict | None:
        """The first gap-making break B with start < B <= end that applies to one of `sids`."""
        for item in sorted(self.d["breaks"], key=lambda b: b["period"]):
            if item["kind"] in GAP_BREAKS and start < item["period"] <= end and \
                    (not item["series"] or set(item["series"]) & set(sids)):
                return item
        return None

    # ----- one state, one outcome -----
    def state(self, t: date, matched: list, dated_by: list) -> dict:
        """The core's state entry at t. Every matched feature that computes is in `values` (partial values serve paths
        and references, never matching); the first matched feature that does not, or then a spanned break, is the
        problem. It is available on the latest day the rules of the series `dated_by` give for t."""
        values, problem, cause = {}, None, None
        for fid in matched:
            value, why = self.feature(fid, t)
            if why is None:
                values[fid] = value
            elif problem is None:
                problem, cause = why, ("before_history" if BEFORE in why else "gap")
        if problem is None:
            problem = self.break_problem(matched, t)
            cause = None if problem is None else "break"
        inputs = frozenset().union(*[self.inputs({"kind": "feature", "id": fid}, t) for fid in matched])
        known = max(available_at(self.d["series"][sid]["availability"], self.kind, t) for sid in dated_by)
        return {"values": values, "problem": _clean(problem), "cause": cause, "inputs": inputs,
                "available": {"at": known, "precision": "day", "basis": BASIS}}

    def outcome(self, c: date, h: int, followed_sids: list, measures: dict) -> dict:
        """What followed c at horizon h: held with exact levels, changes and forward series changes, or not held
        naming what is missing. Nothing is filled."""
        later = self.calendar.shift(c, h)
        crossed = self.spanned_break(c, later, followed_sids)
        if crossed is not None:
            return {"held": False, "reason": f"spans the declared {crossed['kind']} break of "
                                             f"{self.lab(crossed['period'])}"}
        followed = self.d["outcomes"]
        levels, changes, series_changes, inputs = {}, {}, {}, set()
        for fid in followed["features"]:
            then, p0 = self.feature(fid, c)
            now, p1 = self.feature(fid, later)
            if p0 or p1:
                return {"held": False, "reason": _clean(p1 or p0)}
            levels[fid], changes[fid] = now, now - then
            ref = {"kind": "feature", "id": fid}
            inputs |= self.inputs(ref, c) | self.inputs(ref, later)
        for sid in followed["series"]:
            then, p0 = self.get(sid, c)
            now, p1 = self.get(sid, later)
            if p0 or p1:
                return {"held": False, "reason": _clean(p1 or p0)}
            if then == 0:
                return {"held": False, "reason": f"the {self.series_label(sid)} figure for {self.lab(c)} is zero: "
                                                 f"its forward change divides by zero"}
            series_changes[sid] = now / then - 1
            ref = {"kind": "series", "id": sid}
            inputs |= self.inputs(ref, c) | self.inputs(ref, later)
        # A reference (e.g. a five-year norm) may reach back over a break even
        # when the episode and horizon both fall after it. Use each series'
        # actual inputs, not the oldest reference of an unrelated series.
        if self.d["breaks"]:
            first = {}
            for sid, _, day in inputs:
                first[sid] = min(day, first.get(sid, day))
            for item in sorted(self.d["breaks"], key=lambda b: b["period"]):
                if item["kind"] not in GAP_BREAKS:
                    continue
                for sid, start in sorted(first.items()):
                    if (not item["series"] or sid in item["series"]) and start < item["period"] <= later:
                        return {"held": False, "reason": f"inputs span the declared {item['kind']} break of "
                                f"{self.lab(item['period'])} ({self.series_label(sid)})"}
        return {"held": True, "levels": levels, "changes": changes, "series_changes": series_changes,
                "inputs": frozenset(inputs), "measures": dict(measures)}

    def periods(self) -> list[date]:
        """Every period at which any series of the definition is held, in order."""
        found = set()
        for series in self.values.values():
            found.update(series)
        return sorted(found)


# ---------- spans and measured windows (R2) ----------

def span_of(definition: dict, quantity) -> int:
    """The total span of a quantity: how many of the calendar's periods its value at one period measures.

    `value` of a series is the series' span (a derived sum: its widest term); `change` or `pct_change` by k is k plus
    the inner span; `mean` over k is k - 1 plus the inner span; `norm_gap` and `norm_gap_pct` are the inner span (the
    norm's reference periods are exact shared inputs, not the outcome window); a series change is the series' span."""
    ref = _ref(quantity)
    if ref["kind"] == "series":
        if ref["id"] in definition["derived"]:
            return max(span_of(definition, {"series": term["series"]})
                       for term in definition["derived"][ref["id"]]["terms"])
        if ref["id"] not in definition["series"]:
            raise CoreRefused(f"{ref['id']} is not a series of the definition", 422)
        return definition["series"][ref["id"]]["span"]
    if ref["id"] not in definition["features"]:
        raise CoreRefused(f"{ref['id']} is not a feature of the definition", 422)
    spec = definition["features"][ref["id"]]
    inner = span_of(definition, spec["of"])
    if spec["op"] in ("change", "pct_change"):
        return spec["k"] + inner
    if spec["op"] == "mean":
        return spec["k"] - 1 + inner
    return inner  # value, norm_gap, norm_gap_pct


def measured(definition: dict, h: int) -> dict:
    """{first, last}: the periods, as offsets from c, that an outcome at horizon h measures. Each followed quantity
    with total span s measures min(1, h - s + 1) .. h; the entry measures their union."""
    followed = definition["outcomes"]
    quantities = [{"feature": f} for f in followed["features"]] + [{"series": s} for s in followed["series"]]
    return {"first": min(min(1, h - span_of(definition, q) + 1) for q in quantities), "last": h}


# ---------- the tables ----------

def _check_request(definition: dict, matched, horizons) -> None:
    if not isinstance(matched, list) or not matched:
        raise CoreRefused("matched: expected at least one feature of the definition", 422)
    unknown = [fid for fid in matched if fid not in definition["features"]]
    if unknown or len(set(matched)) != len(matched):
        raise CoreRefused(f"matched: {', '.join(unknown) or 'a repeated id'} is not a distinct feature of the "
                          f"definition", 422)
    if not (isinstance(horizons, list) and horizons and all(
            isinstance(h, int) and not isinstance(h, bool) and h >= 1 for h in horizons)
            and horizons == sorted(set(horizons))):
        raise CoreRefused("horizons: expected increasing whole periods of 1 or more", 422)


def build_tables(definition: dict, values: dict, problems: dict, matched: list[str],
                 horizons: list[int]) -> tuple[dict, dict]:
    """(states, outcomes) in the shapes of analogue_core_contract, keyed by every held period.

    A state's inputs are the exact observations its matched features read. It is available on the latest day the
    rules give across the series it reads and every series the outcomes follow (precision "day": the core takes the
    day's last instant, in UTC), because the core counts an outcome at (c, h) as known when the state at c+h is. An
    outcome entry at horizon h follows the definition's outcome features and series from c to c+h."""
    _check_request(definition, matched, horizons)
    ev = Evaluator(definition, values, problems)
    read = set().union(*[ev.series_of({"kind": "feature", "id": fid}) for fid in matched])
    followed = definition["outcomes"]
    followed_sids = sorted(set().union(*[ev.series_of({"kind": "feature", "id": fid}) for fid in followed["features"]],
                                       *[ev.series_of({"kind": "series", "id": sid}) for sid in followed["series"]]))
    dated_by = sorted(read | set(followed_sids))
    windows = {h: measured(definition, h) for h in horizons}
    periods = ev.periods()
    states = {t: ev.state(t, matched, dated_by) for t in periods}
    outcomes = {c: {str(h): ev.outcome(c, h, followed_sids, windows[h]) for h in horizons} for c in periods}
    return states, outcomes


def split_of(definition: dict, values: dict, display: dict, period: date) -> dict:
    """gap_change_split: the k-period change in a gap to the norm, as the series' own move and the norm moving
    (own + norm = the change in the gap), or not held with the reason. A definition, coverage or base break inside
    what the split reads (the gap at `period` and at `period` - k, each with its norm) withholds it, as it withholds
    a state."""
    if display not in definition["display"]:
        raise CoreRefused("display: expected one of the definition's display items", 422)
    ev = Evaluator(definition, values)
    fid, k = display["of"], display["k"]
    sid = definition["features"][fid]["of"]["id"]
    earlier = ev.calendar.shift(period, -k)
    gap_now, p1 = ev.feature(fid, period)
    gap_then, p2 = ev.feature(fid, earlier)
    if p1 or p2:
        return {"id": display["id"], "held": False, "reason": _clean(p1 or p2)}
    ref = {"kind": "feature", "id": fid}
    reach = _merge(ev.reach(ref, period), ev.reach(ref, earlier))
    crossed = [item for item in (ev.spanned_break(start, period, [s]) for s, start in reach.items()) if item]
    if crossed:
        item = min(crossed, key=lambda b: b["period"])
        return {"id": display["id"], "held": False,
                "reason": f"its split spans the declared {item['kind']} break of {ev.lab(item['period'])}"}
    x_now, _ = ev.get(sid, period)
    x_then, _ = ev.get(sid, earlier)
    norm, _ = ev.norm(sid, period)
    own = 100 * (x_now - x_then) / norm["mean"]
    return {"id": display["id"], "held": True, "own": own, "norm": (gap_now - gap_then) - own}


def use_scope_of(definition: dict, states: dict, outcomes: dict) -> frozenset:
    """The use scope of every series that any state or held outcome entry reads (R4), and of no other."""
    read = {series for entry in states.values() for series, _, _ in entry["inputs"]}
    read |= {series for by_horizon in outcomes.values() for entry in by_horizon.values() if entry.get("held")
             for series, _, _ in entry["inputs"]}
    unknown = sorted(read - set(definition["series"]))
    if unknown:
        raise CoreRefused(f"the tables read {', '.join(unknown)}, which the definition does not declare", 422)
    return frozenset(definition["series"][series]["use_scope"] for series in read)
