"""Matching for the period-neutral analogue core: eligibility, the pool, complete blocks, episodes, the domain's
verdict policy and per-season coverage.

Pure and offline. The module imports no calendar module, no fuels module and no outcome table: it works through the
calendar object it is given, and matching never sees an outcome. Arithmetic on the band rule is exact (Fractions).
A state table is a dict from period to the entry shape of analogue_core_contract.
"""
from datetime import date
from fractions import Fraction

from second_order.analogue_core_contract import CoreRefused, available_instant


def _full(entry) -> bool:
    return entry is not None and entry["problem"] is None


def scan(states: dict, calendar, target: date, method: dict, season_of: date | None = None) -> tuple[list, list]:
    """(eligible candidates, every computed state up to the target).

    A candidate has a full state, lies at or before the target and at or after `pool_from`. Under `available`
    eligibility the candidate itself must have been available by the target's availability, its longest horizon must
    end by the target and, when that period has a state, that state must have been available by then too; outcome
    months are never required. Under `periods` it needs
    `separation` periods before the target. With a season window it lies within the window of the season of
    `season_of` (default: the target). A target without a state judges no availability, so nothing is eligible.
    The computed states (they set the spread of the distance cross-check) are the full states in the same range;
    under `available` eligibility only those known by the target's availability."""
    match, longest = method["match"], method["followed"]["horizons"][-1]
    pool_from, window = match["pool_from"], match["season_window"]
    cutoff = available_instant(states[target]["available"]) if target in states else None
    eligible, computed = [], []
    for period in sorted(states):
        if period > target or (pool_from is not None and period < pool_from) or not _full(states[period]):
            continue
        values = states[period]["values"]
        if match["eligibility"] == "periods":
            computed.append({"period": period, "values": values})
            if calendar.shift(period, match["separation"]) > target:
                continue
        else:
            if cutoff is None or available_instant(states[period]["available"]) > cutoff:
                continue  # a state printed after the target is never known to it: no candidate, no spread
            computed.append({"period": period, "values": values})
            end = calendar.shift(period, longest)
            if end > target:
                continue
            if end in states and available_instant(states[end]["available"]) > cutoff:
                continue
        if window is None:
            offset, season_year = 0, None
        else:
            distance = calendar.season_distance(period, season_of or target)
            if distance is None:
                raise CoreRefused("the method has a season window but its calendar has no seasons", 422)
            offset, season_year = distance
            if abs(offset) > window:
                continue
        eligible.append({"period": period, "values": values, "offset": offset, "season_year": season_year})
    return eligible, computed


def pool_of(eligible: list, method: dict, calendar) -> list:
    """The units a match can come from. With a season window: the distinct season years (already normalised across
    the year end by the calendar). Without: the most periods that can be picked at least `separation` apart, greedily
    from the earliest."""
    if method["match"]["season_window"] is not None:
        return sorted({state["season_year"] for state in eligible})
    units, last = [], None
    for state in sorted(eligible, key=lambda s: s["period"]):
        if last is None or calendar.steps(last, state["period"]) >= method["match"]["separation"]:
            units.append(state["period"])
            last = state["period"]
    return units


def blocks_of(eligible: list, method: dict, calendar) -> int:
    """Complete blocks of `separation` consecutive eligible periods, counted within each unbroken run and summed. It is
    reported beside the pool of a method without a season window, and never used as the pool."""
    size = method["match"]["separation"]
    total, run, last = 0, 0, None
    for period in sorted(state["period"] for state in eligible):
        run = run + 1 if last is not None and calendar.steps(last, period) == 1 else 1
        if run == size:
            total, run = total + 1, 0
        last = period
    return total


def _order(item: dict) -> tuple:
    """Equal keys are ordered by the smaller absolute season offset, then the earlier period."""
    return item["key"], abs(item["offset"]), item["period"]


def episodes_from(qualifying: list, method: dict, calendar) -> tuple[list, list]:
    """Runs of qualifying periods at most run_gap apart; each run's closest period; then runs whose closest periods lie
    closer than `separation` to a closer one are set aside. Returns (episodes in date order, set aside)."""
    run_gap, separation = method["match"]["run_gap"], method["match"]["separation"]
    runs, current = [], []
    for item in sorted(qualifying, key=lambda item: item["period"]):
        if current and calendar.steps(current[-1]["period"], item["period"]) > run_gap:
            runs.append(current)
            current = []
        current.append(item)
    if current:
        runs.append(current)
    chosen = []
    for run in runs:
        best = min(run, key=_order)
        chosen.append({**best, "run": {"first": run[0]["period"], "last": run[-1]["period"], "periods": len(run)}})
    kept, set_aside = [], []
    for item in sorted(chosen, key=_order):
        clash = next((other for other in kept
                      if abs(calendar.steps(other["period"], item["period"])) < separation), None)
        if clash is None:
            kept.append(item)
        else:
            set_aside.append({**item, "overlaps": clash["period"]})
    return sorted(kept, key=lambda item: item["period"]), sorted(set_aside, key=lambda item: item["period"])


def verdict_of(count: int, pool: int, method: dict, limiting: int | None = None) -> str:
    """The verdict from the domain-supplied policy in `method["match"]`. `pool` is the current target's eligible pool;
    `limiting` is the smallest pool over every season the method requires (coverage_scope every_season), or None when
    only the target counts. A set needs both pools at set_pool_minimum or more."""
    rule = method["match"]
    if pool < rule["pool_minimum"]:
        return "history_too_short"
    if limiting is not None and limiting < rule["pool_minimum"]:
        return "coverage_too_short"  # the method is unavailable at some season, whatever this season's pool
    if count == 0:
        return "no_match"
    allowed = pool >= rule["set_pool_minimum"] and (limiting is None or limiting >= rule["set_pool_minimum"])
    if count < rule["set_minimum"] or not allowed:
        return "isolated_parallels"
    return "analogue_set"


def coverage(states: dict, calendar, target: date, method: dict) -> dict | None:
    """With coverage_scope every_season: for each season of the cycle ending at the target, the pool of a report whose
    target is that season's latest period T = shift(target, -k). A T without a full state counts 0, and so does a T
    whose state was not available by the target's own availability: coverage never looks ahead and never falls back
    to an earlier year. None when only the target's pool counts."""
    if method["match"]["coverage_scope"] != "every_season":
        return None
    cutoff = available_instant(states[target]["available"]) if target in states else None
    pools = {}
    for k in range(calendar.cycle):
        season = calendar.shift(target, -k)
        usable = cutoff is not None and _full(states.get(season)) \
            and available_instant(states[season]["available"]) <= cutoff
        pools[season] = len(pool_of(scan(states, calendar, season, method)[0], method, calendar)) if usable else 0
    ordered = sorted(pools.items())
    season, pool = min(ordered, key=lambda item: (item[1], item[0]))
    return {"scope": "every_season", "pools": {calendar.label(day): n for day, n in ordered},
            "limiting": {"season": season, "label": calendar.label(season), "pool": pool}}


def band_ratio(values: dict, target: dict, bands: dict, matched: list) -> tuple[Fraction, str]:
    """The largest deviation-to-band ratio over the matched features and the feature that sets it. Equal ratios go to
    the earlier feature in `matched`."""
    ratios = {name: abs(values[name] - target[name]) / bands[name] for name in matched}
    binding = max(matched, key=lambda name: (ratios[name], -matched.index(name)))
    return ratios[binding], binding


def band_rule(eligible: list, target_values: dict, bands: dict, method: dict, calendar) -> tuple[list, list, int]:
    """The engine of record: every matched feature within its band (the edge counts). Returns (episodes, set aside,
    qualifying periods before runs are collapsed)."""
    qualifying = []
    for state in eligible:
        ratio, binding = band_ratio(state["values"], target_values, bands, method["matched"])
        if ratio <= 1:
            qualifying.append({"period": state["period"], "key": ratio, "offset": state["offset"],
                               "binding": binding, "season_year": state["season_year"]})
    episodes, set_aside = episodes_from(qualifying, method, calendar)
    return episodes, set_aside, len(qualifying)
