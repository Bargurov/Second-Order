"""Exploratory headline CPI comparison. Read only, no prospective record and no method freeze."""
from datetime import date, datetime
from fractions import Fraction
import json
from pathlib import Path
from statistics import median

from . import analogue_core_calibrate as calibration
from . import analogue_core_match as match
from . import analogue_core_method as methods
from . import analogue_core_robust as robust
from . import cbs_history_link as link
from . import cbs_cpi, cbs_history_checks, cbs_history_rules, cbs_history_view, israel_history_content
from .analogue_calendars import MonthlyCalendar

CONTENT = Path(__file__).resolve().parent.parent / "content" / "israel-analogues"
CAL = MonthlyCalendar(seasonal=True)
FIRST = date(1999, 1, 1)
MISSING = "This comparison needs the local CBS headline CPI history and its index links."
INVALID = "The stored CPI history could not be verified. Check the headline series and its base links."


def _draft() -> dict:
    method = methods.load(CONTENT / "headline.method.json")
    state = json.loads((CONTENT / "headline.state.json").read_text(encoding="utf-8"))
    if (method["status"] != "draft" or methods.canonical_sha256(state) != method["state_definition"]["sha256"]
            or method["match"]["pool_from"] != FIRST or method["followed"]["summarised_horizons"] != [12]
            or method["followed"]["horizons"] != [3, 6, 12] or not method["followed"]["season_benchmark"]):
        raise ValueError("Unexpected CPI method")
    return method


def _key(period: date) -> str:
    return period.isoformat()[:7]


def _period(month: str) -> date:
    return date.fromisoformat(month + "-01")


def split(old, old_end, recent, recent_end, printed_delta):
    """Old and new quarters. Exact entering and leaving terms, plus CBS's rounding residual in pp."""
    entering = 100 * (recent_end - recent) / old_end
    leaving = 100 * recent * (1 / old_end - 1 / old)
    return entering, leaving, printed_delta - entering - leaving


def _states(rows: dict, first: date) -> dict:
    """Include partial states for H paths up to the boundary. A full state reads t-15..t."""
    states = {}
    for t in rows:
        age = CAL.steps(first, t)
        if age < 12:
            continue
        published = rows[t]["published"]
        # For an unverified release use only the following month, never an invented holiday or release instant.
        available = ({"precision": "instant", "at": datetime.fromisoformat(published)} if published else
                     {"precision": "month", "at": CAL.shift(t, 1)})
        values = {"H": rows[t]["rate"]}
        inputs = {("120010", "percent_year", t), ("120010", "value", t), ("120010", "value", CAL.shift(t, -12))}
        if age >= 15:
            prior = CAL.shift(t, -3)
            values["M"] = values["H"] - rows[prior]["rate"]
            inputs.update({("120010", "percent_year", prior), ("120010", "value", prior),
                           ("120010", "value", CAL.shift(t, -15))})
        states[t] = {"values": values, "inputs": frozenset(inputs), "available": available,
                     "problem": "Crosses era start" if age < 15 else None, "cause": "break" if age < 15 else None}
    return states


def _features(states: dict, rows: dict, t: date) -> dict:
    values = states[t]["values"]
    parts = split(*(rows[CAL.shift(t, i)]["level"] for i in (-15, -12, -3, 0)), values["M"])
    path = [float(states[p]["values"]["H"]) if p in states else None
            for p in (CAL.shift(t, i) for i in range(-12, 13))]
    return {"month": _key(t), "headline": float(values["H"]), "momentum": float(values["M"]), "path": path,
            "entering": float(parts[0]), "leaving": float(parts[1]), "rounding": float(parts[2])}


def _change(rows: dict, t: date, h: int) -> Fraction:
    end = rows[CAL.shift(t, h)]
    return end["rate"] if h == 12 else 100 * (end["level"] / rows[t]["level"] - 1)


def _forward(rows: dict, t: date, h: int, first: date, target: date) -> dict:
    end = CAL.shift(t, h)
    base = rows[CAL.shift(end, -12)]["level"]
    scheduled = 100 * (rows[t]["level"] / base - 1)
    new = 100 * (rows[end]["level"] - rows[t]["level"]) / base
    rate = rows[end]["rate"]
    out = {"change": float(_change(rows, t, h)), "rate": float(rate), "scheduled": float(scheduled),
           "new": float(new), "rounding": float(rate - scheduled - new)}
    if h != 12:
        anchors = (CAL.season_anchor(year, t) for year in range(first.year, target.year + 1))
        out["season"] = [{"month": _key(a), "change": float(_change(rows, a, h))}
                         for a in anchors if first <= a != t and CAL.shift(a, h) <= target]
    return out


def _annual(rows: dict, periods: list) -> dict:
    values = [_change(rows, t, 12) for t in periods]
    return {"n": len(values), "median": float(median(values)), "low": float(min(values)), "high": float(max(values))}


def _checks(method: dict, states: dict, eligible: list, computed: list, target: date, kept: list) -> dict:
    values = states[target]["values"]
    sigma = robust.spreads(computed, method["matched"])
    distance = None
    if not robust.zero_spread(sigma):
        distance = [_key(item["period"]) for item in robust.distance_rule(eligible, values, sigma, method, CAL)]
    path, skipped = None, 0
    if not robust.target_path_gap(states, CAL, target, method):
        found, skipped = robust.path_rule(eligible, states, CAL, target, method)
        path = [_key(item["period"]) for item in found]
    stability = robust.stability(eligible, values, kept, method, CAL)
    return {"distance": distance, "path": path, "skipped": skipped,
            "core": [_key(t) for t in stability["core"]], "wider": stability["x1.25"]["entered_periods"]}


def _era(rows: dict, states: dict, method: dict, first: date, target: date) -> dict | None:
    if target not in states or states[target]["problem"]:
        return None
    method = {**method, "match": {**method["match"], "pool_from": first}}
    eligible, computed = match.scan(states, CAL, target, method)
    pool = len(match.pool_of(eligible, method, CAL))
    values = states[target]["values"]
    kept, aside, hits = match.band_rule(eligible, values, method["bands"], method, CAL)
    verdict = match.verdict_of(len(kept), pool, method)
    level, _, _ = match.band_rule(eligible, values, {**method["bands"], "M": robust.OPEN}, method, CAL)
    checks = _checks(method, states, eligible, computed, target, kept)

    # Selection, episode spacing and every cross-check are final before the first forward change is read.
    episodes = []
    for item in kept if verdict != "history_too_short" else []:
        t = item["period"]
        episodes.append({**_features(states, rows, t), "binding": item["binding"],
                         "shared": sorted({_key(p) for _, _, p in states[t]["inputs"] & states[target]["inputs"]}),
                         "forward": {str(h): _forward(rows, t, h, first, target)
                                     for h in method["followed"]["horizons"]}})
    summary, references = None, None
    if verdict == "analogue_set":
        summary = _annual(rows, [item["period"] for item in kept])
        references = {"all": _annual(rows, [item["period"] for item in eligible]),
                      "level": _annual(rows, [item["period"] for item in level])
                      if match.verdict_of(len(level), pool, method) == "analogue_set" else None}
    return {"first": _key(first), "eligible": len(eligible), "pool": pool,
            "blocks": match.blocks_of(eligible, method, CAL), "qualified": hits, "checks": checks,
            "aside": [{"month": _key(a["period"]), "overlaps": _key(a["overlaps"])} for a in aside],
            "verdict": verdict, "episodes": episodes, "summary": summary, "references": references}


def _unavailable(message: str) -> dict:
    return {"state": "unavailable", "message": message}


def compare(history: dict, rules: dict, month: str | None = None) -> dict:
    draft = _draft()
    if history["state"] == "unreadable":
        return _unavailable(INVALID)
    latest = history["coverage"]["last"]
    if not latest or not history["chain"]["versions"]:
        return _unavailable(MISSING)
    through = month or latest
    if through > latest or through < "2000-05":
        return _unavailable("Select a stored month from May 2000 onward.")
    target = _period(through)
    chain = history["chain"]["versions"][-1]
    factors = link.factors(rules, 120010, chain["coefficients"], chain["base_label"])
    selected = {m["period"]: m for m in history["months"] if _key(FIRST) <= m["period"] <= through}
    if (len(selected) != CAL.steps(FIRST, target) + 1
            or any(m["condition"] not in ("held", "revised") or not m["versions"] for m in selected.values())):
        return _unavailable("A complete monthly CPI history from January 1999 through the selected month is required.")
    if any(x["period"] in selected for x in history["base_conflicts"]):
        return _unavailable(INVALID)
    figures = {k: {**m["versions"][-1], "base_id": m["base_id"]} for k, m in selected.items()}
    levels, unlinked = link.linked(figures, factors)
    if (unlinked or any(v <= 0 for v in levels.values()) or not link.reproduction(figures, levels)["verified"]
            or any(k >= "2000-01" and row["percent_year"] is None for k, row in figures.items())):
        return _unavailable(INVALID)
    rows = {_period(k): {"level": levels[k], "rate": Fraction(row["percent_year"]) if k >= "2000-01" else None,
                         "published": selected[k]["published"]} for k, row in sorted(figures.items())}
    # This screen only supports the regular next-month publication sequence. A delayed or
    # inconsistent release needs its own availability policy before entering calibration or a benchmark.
    if any(row["published"] and datetime.fromisoformat(row["published"]).date().replace(day=1) != CAL.shift(t, 1)
           for t, row in rows.items()):
        return _unavailable("A stored release falls outside the regular CPI publication month.")
    states = _states(rows, FIRST)
    spread = calibration.spread(states, draft)
    bands = {name: methods.band_of(sd, draft["features"][name]["band_step"]) for name, sd in spread["sd"].items()}
    cross = dict(draft["match"]["cross_check"])
    cross["path_cap"] *= bands["H"]
    method = {**draft, "bands": bands, "match": {**draft["match"], "cross_check": cross}}
    later = method["match"]["regimes"][1]
    credit = {"product": f"{cbs_cpi.SERIES_NAME_HE} (קוד 120010)", "info": figures[through]["request_url"],
              "licence": cbs_cpi.LICENCE_URL, "date": figures[through]["retrieved_at"][:10]}
    return {"state": "ready", "latest": latest, "target": _features(states, rows, target), "credit": credit,
            "bands": {name: float(band) for name, band in bands.items()},
            "primary": _era(rows, states, method, FIRST, target),
            "sensitivity": _era(rows, _states(rows, later), method, later, target),
            "method": draft["sha256"], "lane": "reconstruction", "chain": chain["version"],
            "retrieved": max(row["retrieved_at"] for row in figures.values()),
            "published": rows[target]["published"],
            "inputs": methods.canonical_sha256({"chain": chain, "rules": rules,
                                                "months": {k: row["body_sha256"] for k, row in figures.items()}})}


def read(cbs_root: Path | None, month: str | None = None) -> dict:
    if cbs_root is None or Path(cbs_root).name != "cbs":
        return _unavailable(MISSING)
    history = Path(cbs_root).parent / "cbs-history"
    series = history / "120010"
    for path in (history, series):
        if not path.is_dir() or path.is_symlink() or path.is_junction():
            return _unavailable(MISSING)
    rules = cbs_history_rules.load_rules()
    releases = israel_history_content.load_releases()
    held = cbs_history_view.view(series, 120010, rules, releases)
    result = compare(held, rules, month)
    if result["state"] == "ready":
        printing = {"releases": {k: v for k, v in releases["releases"].items()
                                  if _key(FIRST) <= k <= result["target"]["month"]}}
        check = cbs_history_checks.printing_agreement(printing, {120010: held})
        result["printing"] = {"checked": check["checked"], "agree": check["agree"],
                              "differences": sorted({x["period"] for x in check["differ"]})}
        result["inputs"] = methods.canonical_sha256({"history": result["inputs"], "releases": releases["sha256"]})
    return result
