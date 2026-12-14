"""The matching of the analogue engine (design sections 5.5 and 6): runs, episodes, the band rule of record and the
two cross-check approaches. Pure: no file, no network, no clock.

States come from analogues_state; `method` is the checked method dict of analogues_method. Arithmetic on the band rule
is exact (Fraction); only the cross-check distances (approaches B and C) are floats. Nothing shown feeds later arithmetic.
"""
from datetime import date
from fractions import Fraction
import math
import statistics

from .analogues_state import FEATURES, WEEK, day_text, gap_of, pp

OPEN = Fraction(10 ** 12)  # a band that admits everything: the level-only reference matches on the level gap alone


def episodes_from(qualifying: list[dict], method: dict) -> tuple[list[dict], list[dict]]:
    """Group qualifying weeks into runs, keep each run's closest week, then set aside runs that overlap a closer one.

    Each item has "week", "key" (smaller is closer) and "offset". Returns (episodes in date order, set aside).
    """
    runs, current = [], []
    for item in sorted(qualifying, key=lambda item: item["week"]):
        if current and (item["week"] - current[-1]["week"]) > method["run_gap_weeks"] * WEEK:
            runs.append(current)
            current = []
        current.append(item)
    if current:
        runs.append(current)
    chosen = []
    for run in runs:
        best = min(run, key=lambda item: (item["key"], abs(item["offset"]), item["week"]))
        chosen.append({**best, "run": {"first": run[0]["week"], "last": run[-1]["week"], "weeks": len(run)}})
    kept, set_aside = [], []
    for item in sorted(chosen, key=lambda item: (item["key"], abs(item["offset"]), item["week"])):
        clash = next((other for other in kept
                      if abs((item["week"] - other["week"]).days) < method["separation_weeks"] * 7), None)
        if clash is None:
            kept.append(item)
        else:
            set_aside.append({**item, "overlaps": clash["week"]})
    return sorted(kept, key=lambda item: item["week"]), sorted(set_aside, key=lambda item: item["week"])


def verdict_of(count: int, pool: int, method: dict) -> str:
    if pool < method["pool_minimum"]:
        return "history_too_short"
    if count == 0:
        return "no_match"
    if count < method["set_minimum"]:
        return "isolated_parallels"
    return "analogue_set"


def band_ratio(state: dict, target: dict, bands: dict) -> tuple[Fraction, str]:
    ratios = {name: abs(state[name] - target[name]) / bands[name] for name in FEATURES}
    binding = max(FEATURES, key=lambda name: (ratios[name], -FEATURES.index(name)))
    return ratios[binding], binding


def band_rule(eligible: list[dict], target: dict, bands: dict, method: dict) -> tuple[list, list, int]:
    """Approach A, the engine of record: every feature within its band (the edge counts). Returns (episodes, set aside,
    qualifying weeks)."""
    qualifying = []
    for state in eligible:
        ratio, binding = band_ratio(state, target, bands)
        if ratio <= 1:
            qualifying.append({"week": state["week"], "key": ratio, "offset": state["offset"], "binding": binding,
                               "season_year": state["season_year"]})
    episodes, set_aside = episodes_from(qualifying, method)
    return episodes, set_aside, len(qualifying)


def spreads(states: list[dict]) -> dict:
    return {name: statistics.pstdev([float(state[name]) for state in states]) for name in FEATURES}


def zero_spread(sigma: dict) -> list[str]:
    """The features approach B cannot divide by: their spread over the computed states is zero."""
    return [name for name in FEATURES if sigma[name] == 0]


def distance_rule(eligible: list[dict], target: dict, sigma: dict, method: dict) -> tuple[list, list]:
    """Approach B: the standardised distance within the cap, the nearest k separate episodes."""
    cap = float(method["cross_check"]["distance_cap"])
    qualifying = []
    for state in eligible:
        d = math.sqrt(sum((float(state[name] - target[name]) / sigma[name]) ** 2 for name in FEATURES))
        if d <= cap:
            qualifying.append({"week": state["week"], "key": d, "offset": state["offset"],
                               "season_year": state["season_year"]})
    episodes, set_aside = episodes_from(qualifying, method)
    nearest = sorted(episodes, key=lambda item: (item["key"], item["week"]))[:method["cross_check"]["distance_k"]]
    beyond = [item for item in episodes if item not in nearest]
    return sorted(nearest, key=lambda item: item["week"]), set_aside + [{**item, "overlaps": None} for item in beyond]


def path_of(table: dict, week: date, before: int, after: int) -> list[Fraction | None]:
    return [gap_of(table, week + k * WEEK) for k in range(-before, after + 1)]


def gap_problem(table: dict, day: date) -> str:
    """Why `day` has no gap: the table's own problem, or that no figure is held for it."""
    return table[day]["problem"] if day in table else f"no figure is held for the week ending {day_text(day)}"


def path_gap(table: dict, week: date, method: dict) -> tuple[date, str] | None:
    """The earliest week of the path_weeks ending at `week` with no gap, and the exact input it lacks; None if whole."""
    span = method["cross_check"]["path_weeks"] - 1
    for k in range(-span, 1):
        day = week + k * WEEK
        if gap_of(table, day) is None:
            return day, gap_problem(table, day)
    return None


def path_rule(eligible: list[dict], table: dict, target_week: date, method: dict) -> tuple[list, list, int]:
    """Approach C: the root-mean-square gap between the last path_weeks of gaps, within the cap.

    The target's path must be whole (the caller checks path_gap first). A candidate whose own path has a gap is counted
    and left out, never filled. Returns (episodes, set aside, candidates without a full path).
    """
    span = method["cross_check"]["path_weeks"] - 1
    cap = float(method["cross_check"]["path_cap_pp"])
    target_path = path_of(table, target_week, span, 0)
    if any(value is None for value in target_path):
        raise ValueError("the target's path has a gap: check path_gap before the path rule")
    qualifying, skipped = [], 0
    for state in eligible:
        path = path_of(table, state["week"], span, 0)
        if any(value is None for value in path):
            skipped += 1
            continue
        rms = math.sqrt(sum(float(a - b) ** 2 for a, b in zip(path, target_path)) / len(path))
        if rms <= cap:
            qualifying.append({"week": state["week"], "key": rms, "offset": state["offset"],
                               "season_year": state["season_year"]})
    episodes, set_aside = episodes_from(qualifying, method)
    return episodes, set_aside, skipped


def stability(eligible: list, tstate: dict, base: list, method: dict) -> dict:
    """The episodes found with every band x0.75 and x1.25. The core is the base episodes still found at x0.75.

    No flag is raised: three bands at x0.75 keep about 42 % of the band volume, so a shrinking set is expected.
    """
    base_years = {item["season_year"] for item in base}
    out = {"base": sorted(base_years)}
    core = set(base_years)
    for factor in method["sensitivity"]:
        bands = {name: band * factor for name, band in method["bands_pp"].items()}
        found, _, _ = band_rule(eligible, tstate, bands, method)
        years = {item["season_year"] for item in found}
        out["x" + pp(factor, signed=False)] = {"years": sorted(years), "entered": sorted(years - base_years),
                                                "left": sorted(base_years - years),
                                                "entered_weeks": [day_text(item["week"]) for item in found
                                                                  if item["season_year"] not in base_years]}
        if factor < 1:
            core &= years
    out["core"] = sorted(core)
    return out


def cross_check(a_eps: list, b_eps: list | None, c_eps: list | None, pool: int, sigma: dict, method: dict,
                reasons: dict | None = None, skipped: int | None = None) -> dict:
    """Approaches B and C beside A: which years each finds. They never change the verdict of A.

    An approach that cannot be computed is passed as None with its reason in `reasons` ("distance" or "path"): it is
    marked unavailable, finds nothing and agrees with nothing (None, not False). `skipped` counts the candidates C left
    out because their own path has a gap.
    """
    reasons = reasons or {}
    found = {"band": {item["season_year"] for item in a_eps}}
    found.update({name: {item["season_year"] for item in eps}
                  for name, eps in (("distance", b_eps), ("path", c_eps)) if eps is not None})
    years = sorted(set().union(*found.values()))

    def approach(name: str, eps: list | None, key: str) -> dict:
        if eps is None:
            return {"available": False, "verdict": None, "episodes": [], "reason": reasons[name]}
        return {"available": True, "verdict": verdict_of(len(eps), pool, method),
                "episodes": [{"week": item["week"].isoformat(), "season_year": item["season_year"],
                              key: pp(item["key"], signed=False)} for item in eps], "reason": None}
    path = approach("path", c_eps, "rms_pp")
    path["candidates_without_full_path"] = skipped if c_eps is not None else None
    return {"sigma": {name: pp(value, signed=False) for name, value in sigma.items()},
            "distance": approach("distance", b_eps, "d"), "path": path,
            "agreement": [{"season_year": year,
                           **{name: (year in found[name] if name in found else None)
                              for name in ("band", "distance", "path")},
                           "weeks": {name: (None if eps is None else
                                            next((day_text(item["week"]) for item in eps
                                                  if item["season_year"] == year), None))
                                     for name, eps in (("band", a_eps), ("distance", b_eps), ("path", c_eps))}}
                          for year in years]}
