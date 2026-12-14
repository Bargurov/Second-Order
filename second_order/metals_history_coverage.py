"""Coverage arithmetic for CU-1, the vintage lanes and the owner's go/no-go rule. Pure functions: no file, clock or network.

Months are "YYYY-MM" text; arithmetic runs on integer indexes (year * 12 + month - 1).
"""
from functools import lru_cache
from typing import Callable, Iterable, Mapping

FULL_MINIMUM = 15
ISOLATED_MINIMUM = 10
NORM_YEARS = 5
HORIZON_MONTHS = 12
SEASON_WINDOW_MONTHS = 1

VERDICT_TEXTS = {
    "full": "At least 15 eligible years at every target month: the full analogue method may run; an analogue-set "
            "summary still needs five distinct qualifying episodes.",
    "isolated_parallels_only": "10 to 14 eligible years at the limiting target month: isolated parallels only, "
                               "without aggregate summaries.",
    "stop": "Fewer than 10 eligible years at a target month: the monthly case stops; annual context only.",
}


def month_index(month: str) -> int:
    return int(month[:4]) * 12 + int(month[5:7]) - 1


def month_text(index: int) -> str:
    return "%04d-%02d" % (index // 12, index % 12 + 1)


def months_between(first: str, last: str) -> list:
    return [month_text(i) for i in range(month_index(first), month_index(last) + 1)]


def _shift(month: str, delta: int) -> str:
    return month_text(month_index(month) + delta)


@lru_cache(maxsize=None)
def required_stock_months(c: str) -> frozenset:
    i = month_index(c)
    return frozenset(month_text(x - 12 * k) for x in (i, i - 3, i - 12) for k in range(NORM_YEARS + 1))


@lru_cache(maxsize=None)
def required_use_months(c: str) -> frozenset:
    indexes = {month_index(r) + d for r in required_stock_months(c) for d in (0, -1, -2)}
    return frozenset(month_text(i) for i in indexes)


def required_months(c: str) -> frozenset:
    return (frozenset(("S", m) for m in required_stock_months(c))
            | frozenset(("U", m) for m in required_use_months(c)))


def _span_broken(c: str, end: str, breaks) -> bool:
    low, high = month_index(min(required_use_months(c))), month_index(end)
    return any(low < month_index(b) <= high for b in breaks)


def state_computable(c: str, stocks, use, breaks) -> bool:
    return (required_stock_months(c) <= stocks and required_use_months(c) <= use
            and not _span_broken(c, c, breaks))


def state_available(c: str, available: Mapping) -> str:
    keys = []
    for m in required_stock_months(c) | required_use_months(c):
        if m not in available:
            raise ValueError("no availability key for input month " + m)
        keys.append(available[m])
    return max(keys)


def candidate_eligible(c: str, target: str, stocks, use, breaks, available=None) -> bool:
    end = _shift(c, HORIZON_MONTHS)
    if month_index(end) > month_index(target):
        return False
    if not state_computable(c, stocks, use, breaks) or _span_broken(c, end, breaks):
        return False
    if available is not None and state_computable(end, stocks, use, breaks):
        if state_available(end, available) > state_available(target, available):
            return False
    return True


def target_for(m: int, last: str) -> str:
    i = month_index(last)
    return month_text(i - (i % 12 - (m - 1)) % 12)


def season_year(c: str, target: str) -> tuple:
    """(offset in months from the nearest anniversary of the target's calendar month, that anniversary's year)."""
    anniversary = month_index(target) % 12
    i = month_index(c)
    year = i // 12
    best = None
    for y in (year - 1, year, year + 1):
        offset = i - (y * 12 + anniversary)
        if best is None or abs(offset) < abs(best[0]):
            best = (offset, y)
    return best


def season_years(candidates: Iterable, target: str) -> set:
    found = set()
    for c in candidates:
        offset, year = season_year(c, target)
        if abs(offset) <= SEASON_WINDOW_MONTHS:
            found.add(year)
    return found


def eligible_years(stocks, use, last: str, breaks=(), available=None) -> dict:
    stocks, use = frozenset(stocks), frozenset(use)
    reference = None
    if available is not None:
        if state_computable(last, stocks, use, breaks):
            reference = state_available(last, available)
        else:
            keys = [k for m, k in available.items() if month_index(m) <= month_index(last)]
            reference = max(keys) if keys else None
    first = min(use) if use else last
    result = {}
    for m in range(1, 13):
        target = target_for(m, last)
        if not state_computable(target, stocks, use, breaks):
            result[m] = 0
            continue
        if available is not None and reference is not None and state_available(target, available) > reference:
            result[m] = 0
            continue
        latest_candidate = month_index(target) - HORIZON_MONTHS
        candidates = [month_text(i) for i in range(month_index(first), latest_candidate + 1)
                      if abs(season_year(month_text(i), target)[0]) <= SEASON_WINDOW_MONTHS]
        eligible = [c for c in candidates if candidate_eligible(c, target, stocks, use, breaks, available)]
        result[m] = len(season_years(eligible, target))
    return result


def go_no_go(pool: Mapping) -> dict:
    limiting = min(sorted(pool), key=lambda m: pool[m])
    low = pool[limiting]
    verdict = "full" if low >= FULL_MINIMUM else "isolated_parallels_only" if low >= ISOLATED_MINIMUM else "stop"
    return {"limiting_month": limiting, "eligible_years": low, "verdict": verdict, "text": VERDICT_TEXTS[verdict]}


# ---- windows and lanes ------------------------------------------------------------------------------------------

def _last_month(issue: dict) -> str:
    return issue["months"][-1]


def _is_combined(issue: dict) -> bool:
    return "/" in issue["issue_id"]


def _monthly_windows(month: str) -> dict:
    consumption_from = _shift(month, -12 if month.endswith("-01") else -11)
    return {"stocks": {"from": _shift(month, -12), "to": month, "basis": "rule-2019"},
            "consumption": {"from": consumption_from, "to": month, "basis": "rule-2019"}}


def expected_windows(issue: dict, assume_combined=None) -> dict:
    read = issue.get("windows_read") or {}
    mode = None
    unknown = False
    if _is_combined(issue):
        mode = issue.get("combined_prints") or assume_combined
    out = {}
    for table in ("stocks", "consumption"):
        window = read.get(table)
        if window:
            out[table] = {"from": window["from"], "to": window["to"], "basis": "read"}
        elif not _is_combined(issue) or mode == "months":
            out[table] = _monthly_windows(_last_month(issue))[table]
        else:
            out[table] = None
            if mode is None:
                unknown = True
    return {"stocks": out["stocks"], "consumption": out["consumption"], "unknown": unknown}


def _span(window) -> list:
    return months_between(window["from"], window["to"]) if window else []


def lane_months(inventory: dict, retrievable: Callable, lane: str, assume_combined=None) -> dict:
    if lane not in ("latest", "first_published"):
        raise ValueError("unknown lane " + str(lane))
    issues = sorted(inventory["issues"], key=_last_month)  # stable: listed order breaks ties
    as_of = _last_month(issues[-1])
    # per table: month -> list of (order key, is_printer, retrievable, basis, last month)
    entries = {"stocks": {}, "consumption": {}}
    unknown_issues = []

    def add(table, window, order, is_printer, ok, last):
        for m in _span(window):
            entries[table].setdefault(m, []).append((order, is_printer, ok, window["basis"], last))

    for position, issue in enumerate(issues):
        windows = expected_windows(issue, assume_combined)
        last = _last_month(issue)
        order = (month_index(last), 0, position)
        ok = bool(retrievable(issue))
        for table in entries:
            add(table, windows[table], order, True, ok, last)
        if windows["unknown"]:
            unknown_issues.append(issue["issue_id"])
            envelope = _monthly_windows(last)
            for table in entries:
                add(table, envelope[table], (month_index(last), 1, position), False, False, last)
    for month in inventory.get("not_established", []):
        envelope = _monthly_windows(month)
        for table in entries:
            add(table, envelope[table], (month_index(month), 1, 0), False, False, month)

    held = {"stocks": set(), "consumption": set()}
    not_established = {"stocks": set(), "consumption": set()}
    deciding_basis = {"stocks": {}, "consumption": {}}
    first_print = {"stocks": {}, "consumption": {}}
    for table, by_month in entries.items():
        for m, items in by_month.items():
            items.sort(key=lambda e: e[0])
            decider = items[-1] if lane == "latest" else items[0]
            if decider[1] and decider[2]:
                held[table].add(m)
                deciding_basis[table][m] = decider[3]
                printers = [e for e in items if e[1]]
                first_print[table][m] = printers[0][4]
            else:
                not_established[table].add(m)
    availability = {}
    for m in held["stocks"] | held["consumption"]:
        availability[m] = max(first_print[t][m] for t in first_print if m in first_print[t])
    rule_2019 = sorted(m for m in availability
                       if any(deciding_basis[t].get(m) == "rule-2019" for t in deciding_basis))
    return {"lane": lane, "as_of": as_of,
            "stocks": {"held": frozenset(held["stocks"]), "not_established": frozenset(not_established["stocks"])},
            "use": {"held": frozenset(held["consumption"]),
                    "not_established": frozenset(not_established["consumption"])},
            "availability": availability, "rule_2019_months": rule_2019,
            "unknown_issues": sorted(unknown_issues)}


def _has_spreadsheet(issue: dict) -> bool:
    return any(f.get("format") in ("xls", "xlsx") for f in issue.get("files", []))


def january_reprint_set(inventory: dict, retrievable: Callable) -> dict:
    """Feasibility only: which retrievable issues would cover the span by the January-reprint rule (inventory 4A)."""
    issues = sorted(inventory["issues"], key=_last_month)
    as_of = _last_month(issues[-1])
    windows = {i["issue_id"]: expected_windows(i) for i in issues}
    known = [w for w in windows.values() if not w["unknown"]]
    starts = [w[t]["from"] for w in known for t in ("stocks", "consumption") if w[t]]
    if not starts:
        return {"issues": [], "uncovered": [], "unknown_windows": []}
    earliest = min(starts)
    ok = [i for i in issues if retrievable(i)]

    def holding(month):
        return [i for i in ok if month in i["months"]]

    chosen, unknown_listed = [], set()
    for year in range(int(earliest[:4]), int(as_of[:4]) + 1):
        for month in ("%04d-01" % (year + 1), "%04d-12" % year):
            found = holding(month)
            unknown_listed.update(i["issue_id"] for i in found if windows[i["issue_id"]]["unknown"])
            usable = [i for i in found if not windows[i["issue_id"]]["unknown"]]
            if usable:
                if usable[0] not in chosen:
                    chosen.append(usable[0])
                break

    def covered(selection):
        stock, use = set(), set()
        for i in selection:
            stock.update(_span(windows[i["issue_id"]]["stocks"]))
            use.update(_span(windows[i["issue_id"]]["consumption"]))
        return stock & use

    span = months_between(earliest, as_of)
    both = covered(chosen)
    while True:
        uncovered = [m for m in span if m not in both]
        best, best_key = None, None
        for i in ok:
            if i in chosen or windows[i["issue_id"]]["unknown"]:
                continue
            gain = len((covered(chosen + [i]) - both) & set(uncovered))
            if gain <= 0:
                continue
            key = (gain, _has_spreadsheet(i), month_index(_last_month(i)))
            if best_key is None or key > best_key:
                best, best_key = i, key
        if best is None:
            break
        chosen.append(best)
        both = covered(chosen)
    return {"issues": sorted(i["issue_id"] for i in chosen),
            "uncovered": [m for m in span if m not in both],
            "unknown_windows": sorted(unknown_listed)}
