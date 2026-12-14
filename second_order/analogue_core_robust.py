"""Robustness runs and cross-checks for the period-neutral analogue core.

Core and edge (band sensitivity), leave-one-out, the regime split, and the two cross-checks that can be unavailable:
the standardised distance and the path comparison. The band rule is exact (Fractions); only the cross-check
distances are floats. Nothing is filled: a feature with no spread or a path with a gap withholds the cross-check, and
the caller says why. Pure and offline; the module imports no calendar, fuels or outcome code and never receives an
outcome (ruling R5). Calendars are passed in as objects.
"""
from datetime import date
from decimal import ROUND_HALF_EVEN, Decimal
from fractions import Fraction
import math
import statistics

from second_order.analogue_core_contract import CoreRefused, available_instant
from second_order.analogue_core_match import band_rule, episodes_from, pool_of, verdict_of

OPEN = Fraction(10 ** 12)  # a band that admits everything (leave-one-out)


def _shown(value: Fraction) -> str:
    """Two decimals, rounded half-even, for names only; it never feeds arithmetic."""
    return f"{(Decimal(value.numerator) / Decimal(value.denominator)).quantize(Decimal('0.01'), ROUND_HALF_EVEN):.2f}"


def spreads(computed: list, matched: list) -> dict:
    """The population standard deviation of each matched feature over every computed state (a float)."""
    return {name: statistics.pstdev([float(state["values"][name]) for state in computed]) for name in matched}


def zero_spread(sigma: dict) -> list:
    """The matched features whose spread is zero: a standardised distance cannot be divided by them."""
    return [name for name, value in sigma.items() if value == 0]


def distance_rule(eligible: list, target_values: dict, sigma: dict, method: dict, calendar) -> list:
    """Cross-check B: standardised distance within the cap, the nearest k episodes in date order. The caller checks
    `zero_spread` first; a zero spread here is refused, never divided by."""
    if zero_spread({name: sigma[name] for name in method["matched"]}):
        raise CoreRefused("the distance cross-check needs a spread for every matched feature", 422)
    cross = method["match"]["cross_check"]
    cap = float(cross["distance_cap"])
    qualifying = []
    for state in eligible:
        d = math.sqrt(sum((float(state["values"][n] - target_values[n]) / sigma[n]) ** 2 for n in method["matched"]))
        if d <= cap:
            qualifying.append({"period": state["period"], "key": d, "offset": state["offset"],
                               "season_year": state["season_year"]})
    episodes, _ = episodes_from(qualifying, method, calendar)
    nearest = sorted(episodes, key=lambda item: (item["key"], item["period"]))[:cross["distance_k"]]
    return sorted(nearest, key=lambda item: item["period"])


def _cutoff(states: dict, target: date, method: dict):
    """Under `available` eligibility, the target's own availability: no path reads a state known after it. None under
    the legacy `periods` rule, which reads every state as it stands."""
    if method["match"]["eligibility"] != "available" or target not in states:
        return None
    return available_instant(states[target]["available"])


def _path(states: dict, calendar, period: date, feature: str, length: int,
          cutoff=None) -> tuple[list, tuple | None]:
    """The feature over the `length` periods ending at `period` (partial values count), and the first gap. A state
    known after `cutoff` is a gap: it is not read."""
    out, gap = [], None
    for k in range(-(length - 1), 1):
        day = calendar.shift(period, k)
        entry = states.get(day)
        if entry is None:
            out.append(None)
            gap = gap or (day, "no state is held for this period")
        elif cutoff is not None and available_instant(entry["available"]) > cutoff:
            out.append(None)
            gap = gap or (day, "not known by the target")
        elif feature not in entry["values"]:
            out.append(None)
            gap = gap or (day, entry["problem"] or "the path feature is missing")
        else:
            out.append(entry["values"][feature])
    return out, gap


def target_path_gap(states: dict, calendar, target: date, method: dict) -> tuple[date, str] | None:
    """The first period missing from the target's own path for the path cross-check, with its reason, or None."""
    cross = method["match"]["cross_check"]
    return _path(states, calendar, target, cross["path_feature"], cross["path_periods"],
                 _cutoff(states, target, method))[1]


def path_rule(eligible: list, states: dict, calendar, target: date, method: dict) -> tuple[list, int]:
    """Cross-check C: root mean square difference over the last path_periods of the path feature, within the cap.
    The target's path must be complete (the caller checks `target_path_gap` first). Returns (episodes, candidates
    left out because their own path has a gap): a gap is never filled."""
    cross = method["match"]["cross_check"]
    feature, length, cap = cross["path_feature"], cross["path_periods"], float(cross["path_cap"])
    cutoff = _cutoff(states, target, method)
    target_path, gap = _path(states, calendar, target, feature, length, cutoff)
    if gap is not None:
        raise CoreRefused("the target's path has a gap; the path cross-check is unavailable", 422)
    qualifying, skipped = [], 0
    for state in eligible:
        path, own_gap = _path(states, calendar, state["period"], feature, length, cutoff)
        if own_gap is not None:
            skipped += 1
            continue
        rms = math.sqrt(sum(float(a - b) ** 2 for a, b in zip(path, target_path)) / length)
        if rms <= cap:
            qualifying.append({"period": state["period"], "key": rms, "offset": state["offset"],
                               "season_year": state["season_year"]})
    episodes, _ = episodes_from(qualifying, method, calendar)
    return episodes, skipped


def unit_of(item: dict, base: list):
    """An episode's identity across robustness runs: its season year, or the base run that contains it."""
    if item["season_year"] is not None:
        return item["season_year"]
    for episode in base:
        if episode["run"]["first"] <= item["period"] <= episode["run"]["last"]:
            return episode["period"]
    return item["period"]


def stability(eligible: list, target_values: dict, base: list, method: dict, calendar) -> dict:
    """The episodes found with every band times each sensitivity factor. Core: still found at every factor below 1."""
    base_units = {unit_of(item, base) for item in base}
    out = {"base": sorted(base_units)}
    core = set(base_units)
    for factor in method["match"]["sensitivity"]:
        bands = {name: band * factor for name, band in method["bands"].items()}
        found, _, _ = band_rule(eligible, target_values, bands, method, calendar)
        units = {unit_of(item, base) for item in found}
        out["x" + _shown(factor)] = {
            "units": sorted(units), "entered": sorted(units - base_units), "left": sorted(base_units - units),
            "entered_periods": [calendar.label(item["period"]) for item in found
                                if unit_of(item, base) not in base_units]}
        if factor < 1:
            core &= units
    out["core"] = sorted(core)
    return out


def leave_one_out(eligible: list, target_values: dict, base: list, method: dict, calendar) -> dict:
    """For each matched feature but the primary: the episodes found when that feature is not matched at all. It shows
    how much each feature narrows the set; it never changes the verdict of record."""
    base_units = {unit_of(item, base) for item in base}
    out = {}
    for name in method["matched"]:
        if name == method["primary"]:
            continue
        found, _, _ = band_rule(eligible, target_values, {**method["bands"], name: OPEN}, method, calendar)
        units = {unit_of(item, base) for item in found}
        out[name] = {"episodes": len(found), "entered": sorted(units - base_units)}
    return out


def regime_split(eligible: list, target_values: dict, base: list, method: dict, calendar) -> dict | None:
    """With a declared regime after `pool_from`: the base episodes on each side of the latest one, and the verdict on
    the later regime's pool alone. None when no regime lies after `pool_from`."""
    pool_from = method["match"]["pool_from"]
    regimes = sorted(d for d in method["match"]["regimes"] if pool_from is None or d > pool_from)
    if not regimes:
        return None
    start = regimes[-1]
    later = [state for state in eligible if state["period"] >= start]
    found, _, _ = band_rule(later, target_values, method["bands"], method, calendar)
    pool = pool_of(later, method, calendar)
    before = [calendar.label(item["period"]) for item in base if item["period"] < start]
    after = [calendar.label(item["period"]) for item in base if item["period"] >= start]
    return {"from": start.isoformat(), "label": calendar.label(start), "before": before, "after": after,
            "later_pool": len(pool), "later_verdict": verdict_of(len(found), len(pool), method),
            "later_episodes": [calendar.label(item["period"]) for item in found]}
