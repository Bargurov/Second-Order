"""The analogue report (design sections 5.5 to 7): what resembled the target week, what differs, and what followed, as
history and never as a forecast. Pure: no file, no network, no clock. Shown numbers are text, rounded half-even, and
never feed later arithmetic. The same inputs give the same report.
"""
from datetime import date
from fractions import Fraction
import re

from .analogues_match import (OPEN, band_ratio, band_rule, cross_check, distance_rule, gap_problem, path_gap, path_of,
                              path_rule, spreads, stability, verdict_of, zero_spread)
from .analogues_method import AnaloguesRefused
from .analogues_state import (FEATURES, FEATURE_WORDS, WEEK, anniversary, break_problem, day_text, gap_of, gap_table,
                              inputs_of_state, kb, pp, season_offset, spanned_break, state_at)
from .fuels_weekly_range import nearest_friday

NOT_COMPARED = (
    "prices and crack spreads", "demand (product supplied)", "refinery runs and utilisation", "imports and exports",
    "weather", "the futures curve", "policy", "the macro cycle",
)
REFUSED = re.compile(r"\b(will|expect\w*|forecast\w*|predict\w*|likely|probabilit\w*|signal\w*|bullish|bearish|buy|"
                     r"sell)\b", re.IGNORECASE)
SAFE_PHRASES = ("not a forecast",)  # a caption may name what the result is not
NOT_FROZEN = "the bands are not frozen yet: run python -m second_order analogues calibrate"


def signed_kb(value: Fraction) -> str:
    return f"{round(Fraction(value)):+,}"


def check_words(lines: list[str]) -> list[str]:
    """Refuse report text that names the future (design 7.6)."""
    for line in lines:
        text = line
        for phrase in SAFE_PHRASES:
            text = text.replace(phrase, "")
        found = REFUSED.search(text)
        if found:
            raise ValueError(f"report text uses the refused word {found.group(0)!r}: {line}")
    return lines


def break_dates(method: dict) -> list[date]:
    return [item["date"] for item in method["breaks"]]


# ---------- what followed (design 7.3, 7.4) ----------

def subsequent(table: dict, week: date, horizons, breaks=()) -> dict:
    start = table[week]
    out = {}
    for h in horizons:
        later = week + h * WEEK
        row = table.get(later)
        crossed = spanned_break(week, later, breaks)
        if crossed is not None:
            out[str(h)] = {"week": later.isoformat(), "held": False,
                           "reason": f"spans the declared definition break of {day_text(crossed)}"}
        elif row is None or row["A"] is None:  # the exact missing input, never filled
            reason = row["problem"] if row else f"no figure is held for the week ending {day_text(later)}"
            out[str(h)] = {"week": later.isoformat(), "held": False, "reason": reason}
        else:
            out[str(h)] = {"week": later.isoformat(), "held": True, "gap": pp(row["A"]),
                           "gap_change": pp(row["A"] - start["A"]), "stock_change_kb": kb(row["S"] - start["S"]),
                           "_gap_change": row["A"] - start["A"]}
    return out


def median(values: list[Fraction]) -> Fraction:
    ordered = sorted(values)
    middle = len(ordered) // 2
    return ordered[middle] if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) / 2


def horizon_summary(followed: list[dict], horizons, with_median: bool) -> dict:
    summary = {}
    for h in horizons:
        values = [item[str(h)]["_gap_change"] for item in followed if item[str(h)]["held"]]
        entry = {"n": len(values), "values": [pp(value) for value in values],
                 "not_held": [{"week": item[str(h)]["week"], "reason": item[str(h)]["reason"]}
                              for item in followed if not item[str(h)]["held"]]}
        if values:
            entry.update(min=pp(min(values)), max=pp(max(values)))
            if with_median:
                entry["median"] = pp(median(values))
        summary[str(h)] = entry
    return summary


def strip_private(followed: dict) -> dict:
    return {h: {key: value for key, value in item.items() if not key.startswith("_")} for h, item in followed.items()}


# ---------- differences (design 7.1) ----------

def momentum_split_line(state: dict) -> str:
    return (f"Of the 13-week momentum, {pp(state['C13_stock'])} pp is the stock's own change and "
            f"{pp(state['C13_norm'])} pp the five-year average moving.")


def differences(state: dict, target: dict, table: dict, target_week: date, method: dict) -> list[str]:
    lines = []
    offset = state["offset"]
    if offset == 0:
        lines.append("Same week of the year.")
    else:
        lines.append(f"Matched {abs(offset)} days {'earlier' if offset < 0 else 'later'} in the year.")
    scale = (state["N"] / target["N"] - 1) * 100
    lines.append(f"The five-year average then was {pp(abs(scale), signed=False)} % {'larger' if scale > 0 else 'smaller'} "
                 f"than now ({kb(state['N'], True)} kb against {kb(target['N'], True)} kb), so one point of gap was "
                 f"{'a larger' if scale > 0 else 'a smaller'} volume." if scale != 0 else
                 "The five-year average was the same size then as now.")
    lines.append(f"Gap in kb: {signed_kb(state['S'] - state['N'])} then, {signed_kb(target['S'] - target['N'])} now.")
    if state["position"] != target["position"]:
        lines.append(f"Against its five-year range the stock was {state['position']} then and is {target['position']} "
                     f"now.")
    lines.append(momentum_split_line(state))
    lines.append(path_before_line(table, state["week"], target_week, method))
    return check_words(lines)


def path_before_line(table: dict, week: date, target_week: date, method: dict) -> str:
    """The path before week 0 (7.1): the first week the two level-gap paths were more than one level band apart.

    A week either path lacks is not compared, never counted as within the band: it is named with the path that lacks
    it and the exact missing input. A separation seen after such a week is reported, but not as the first.
    """
    before, band = method["path_before"], method["bands_pp"]["A"]
    weeks = range(-before, 1)
    apart, missing = None, []
    for k, a, b in zip(weeks, path_of(table, week, before, 0), path_of(table, target_week, before, 0)):
        if a is None or b is None:
            missing.append((k, a is None, b is None))
        elif apart is None and abs(a - b) > band:
            apart = k
    if not missing:
        return ("The 13 weeks before stayed within one level band of each other." if apart is None else
                f"The paths before were more than one level band apart at week {apart}.")

    def lacked(k: int, episode: bool, target: bool) -> str:
        then, now = gap_problem(table, week + k * WEEK), gap_problem(table, target_week + k * WEEK)
        if episode and target:
            return f"week {k}, which both paths lack (the episode's: {then}; the target's: {now})"
        return f"week {k}, which the {'episode' if episode else 'target'}'s path lacks ({then if episode else now})"
    named = " Weeks not compared: " + "; ".join(lacked(*item) for item in missing) + "."
    if apart is None:
        held = len(weeks) - len(missing)
        return (f"The paths before are not shown to have stayed within one level band of each other: they did so in "
                f"the {held} of the {len(weeks)} weeks from -{before} to 0 that both hold." + named)
    if missing[0][0] < apart:
        return (f"The paths before were more than one level band apart at week {apart}, the earliest compared week at "
                f"which they were apart; an earlier week is not compared, so an earlier separation is not ruled out."
                + named)
    return f"The paths before were more than one level band apart at week {apart}." + named


# ---------- shared inputs, computed date by date (owner's correction, 2026-12-13) ----------

def shared_inputs(week: date, target: date) -> dict:
    """The input weeks the state at `week` shares with the target's state, exactly.

    "dates" are the weeks both states read; "by_feature" the weeks both read for the same feature (the comparison the
    band makes). "years_in_common" is calendar proximity only: a shared year is not a shared observation.
    """
    own, theirs = inputs_of_state(week), inputs_of_state(target)
    return {"count": len(own["all"] & theirs["all"]),
            "dates": [day.isoformat() for day in sorted(own["all"] & theirs["all"])],
            "by_feature": {name: [day.isoformat() for day in sorted(own[name] & theirs[name])] for name in FEATURES},
            "years_in_common": sorted({day.year for day in own["all"]} & {day.year for day in theirs["all"]}),
            "checked": len(own["all"]), "target_checked": len(theirs["all"])}


def shared_inputs_line(records: list[dict]) -> str:
    sharing = [record for record in records if record["shared_inputs"]["count"]]
    if sharing:
        found = (f"{len(sharing)} of {len(records)} episodes {'shares' if len(sharing) == 1 else 'share'} input weeks "
                 f"with the target's state: " +
                 "; ".join(f"{record['label']} ({record['shared_inputs']['count']} of "
                           f"{record['shared_inputs']['checked']})" for record in sharing) + ".")
    elif len(records) == 1:
        found = "the one episode shares no input week with the target's state."
    else:
        found = f"none of the {len(records)} episodes shares an input week with the target's state."
    return ("Shared input observations, checked exactly, date by date, for the level gap, the 4-week change and the "
            "13-week momentum: " + found + " Years in common are calendar proximity, not shared data; separate "
            "episodes are not shown to be independent either, since persistence and regimes are not measured here. "
            "The weeks that followed an episode are not part of this check: they can be among the target's input "
            "weeks.")


def shared_between_episodes(weeks: list[date]) -> list[dict]:
    """Every pair of episodes whose states read a common input week, with those weeks."""
    pairs = []
    for i, first in enumerate(weeks):
        for second in weeks[i + 1:]:
            common = sorted(inputs_of_state(first)["all"] & inputs_of_state(second)["all"])
            if common:
                pairs.append({"weeks": [first.isoformat(), second.isoformat()],
                              "labels": [day_text(first), day_text(second)], "count": len(common),
                              "dates": [day.isoformat() for day in common]})
    return pairs


def shared_between_line(pairs: list[dict]) -> str:
    if not pairs:
        return "Between episodes, checked the same way, no two share an input week."
    return ("Between episodes, checked the same way: " +
            "; ".join(f"{pair['labels'][0]} and {pair['labels'][1]} share {pair['count']} input "
                      f"{'week' if pair['count'] == 1 else 'weeks'}" for pair in pairs) + ".")


def zero_spread_reason(flat: list[str], computed: int) -> str:
    """Why approach B is unavailable: it divides by each feature's spread, and `flat` had none."""
    if computed < 2:
        return (f"it divides by each feature's spread, which needs at least two computed states, and only {computed:,} "
                f"is held")
    names = [FEATURE_WORDS[name] for name in flat]
    named = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
    return f"it divides by each feature's spread, and the {named} had zero spread over the {computed:,} computed states"


# ---------- time lanes (design 7.5) ----------

def lanes(history: dict, target: date, data: dict, first_held: dict | None, latest: date | None = None) -> dict:
    out = {"reconstruction": f"Every past state and what followed it is reconstructed from EIA's file as retrieved "
                             f"{data['retrieved_on']}, as if at each date.",
           "published_at_time": "What was first published for past weeks is not held here, and is never inferred.",
           "held_at_time": None}
    past = latest is not None and target < latest
    lines = [out["reconstruction"], out["published_at_time"],
             "An analogue is a reconstruction: at the time, an analyst saw first-published figures and an earlier "
             "five-year average, so an episode may not have looked as close then.",
             "The target is itself a past week here: its state is reconstructed from the same file, like the analogues."
             if past else
             "The target is the only state near its own time; it rests on the latest held week, and a revision of that "
             "week can change the analogues."]
    if first_held is None:
        lines.append("The target week's first-held value is not part of this report.")
    else:
        entry = first_held.get(target)
        if entry is None:
            lines.append("No first-held value is recorded for the target week.")
        else:
            now = history.get(target)
            out["held_at_time"] = {"week": target.isoformat(), "first_value_kb": str(entry["value"]),
                                   "held_at": entry["held_at"], "value_now_kb": None if now is None else str(now),
                                   "revised": entry["value"] != now}
            held = out["held_at_time"]
            if held["revised"]:
                lines.append(f"The target week was first held here at {held['held_at']} as {held['first_value_kb']} kb; "
                             f"the history now holds {held['value_now_kb']} kb. The figure was revised after it was "
                             f"first held.")
            else:
                lines.append(f"The target week was first held here at {held['held_at']} with the value used now.")
    out["lines"] = check_words(lines)
    return out


# ---------- the report ----------

def state_text(state: dict) -> dict:
    return {"S_kb": kb(state["S"]), "N_kb": kb(state["N"]), "low_kb": kb(state["low"]), "high_kb": kb(state["high"]),
            "A": pp(state["A"]), "C4": pp(state["C4"]), "C13": pp(state["C13"]), "C13_stock": pp(state["C13_stock"]),
            "C13_norm": pp(state["C13_norm"]), "position": state["position"]}


def params_text(method: dict) -> dict:
    def text(item):
        if isinstance(item, Fraction):
            return pp(item, signed=False)
        return item.isoformat() if isinstance(item, date) else item
    out = {}
    for key in ("norm_years", "season_days", "bands_pp", "horizons", "path_before", "path_after", "run_gap_weeks",
                "separation_weeks", "pool_minimum", "set_minimum", "sensitivity", "cross_check"):
        value = method[key]
        if isinstance(value, dict):
            out[key] = {name: text(item) for name, item in value.items()}
        elif isinstance(value, list):
            out[key] = [text(item) for item in value]
        else:
            out[key] = value
    out["breaks"] = [{"date": item["date"].isoformat(), "source": item["source"], "note": item["note"]}
                     for item in method["breaks"]]
    out["frozen_on"] = None if method["frozen_on"] is None else method["frozen_on"].isoformat()
    return out


def path_rows(values: list, before: int, after: int) -> list:
    return [[k, pp(value)] for k, value in zip(range(-before, after + 1), values)]


def episode_record(state: dict, item: dict, target: dict, table: dict, target_week: date, method: dict) -> dict:
    gaps = {}
    for name in FEATURES:
        gap = state[name] - target[name]
        band = method["bands_pp"][name]
        gaps[name] = {"target": pp(target[name]), "episode": pp(state[name]), "gap": pp(gap),
                      "band": pp(band, signed=False), "mark": "close" if abs(gap) * 2 <= band else "within"}
    followed = subsequent(table, state["week"], method["horizons"], break_dates(method))
    run = item["run"]
    line = (f"Week ending {day_text(state['week'])} (run {day_text(run['first'])} to {day_text(run['last'])}, "
            f"{run['weeks']} qualifying weeks): level gap {pp(state['A'])} pp against {pp(target['A'])} pp now; "
            f"binding feature: {FEATURE_WORDS[item['binding']]}.")
    path = path_of(table, state["week"], method["path_before"], method["path_after"])
    return {"week": state["week"].isoformat(), "label": day_text(state["week"]), "season_year": state["season_year"],
            "run": {"first": run["first"].isoformat(), "last": run["last"].isoformat(), "weeks": run["weeks"]},
            "season_offset_days": state["offset"], "state": state_text(state), "gaps": gaps,
            "binding": item["binding"], "binding_ratio": pp(item["key"], signed=False),
            "differences": differences(state, target, table, target_week, method),
            "subsequent": strip_private(followed), "_followed": followed,
            "path": path_rows(path, method["path_before"], method["path_after"]),
            "shared_inputs": shared_inputs(state["week"], target_week), "lane": "reconstruction", "line": line}


def nearest_outside(eligible: list, tstate: dict, method: dict) -> dict:
    bands = method["bands_pp"]
    best = min(eligible, key=lambda state: (band_ratio(state, tstate, bands)[0], abs(state["offset"]), state["week"]))
    missed = [name for name in FEATURES if abs(best[name] - tstate[name]) > bands[name]]
    words = "; ".join(f"{FEATURE_WORDS[name]} {pp(best[name] - tstate[name])} pp apart (band "
                      f"{pp(bands[name], signed=False)})" for name in missed)
    return {"week": best["week"].isoformat(), "label": day_text(best["week"]), "missed": missed,
            "missed_words": words, "ratio": pp(band_ratio(best, tstate, bands)[0], signed=False)}


def verdict_words(verdict: str, count: int, pool: int, eligible: list, tstate: dict, method: dict) -> str:
    if verdict == "history_too_short":
        if pool == 0:
            return (f"No credible analogue: the history is too short. No past week at this season has a full state "
                    f"and {method['separation_weeks']} weeks held after it; {method['pool_minimum']} years are "
                    f"required.")
        return (f"No credible analogue: the history is too short. Only {pool} years at this season have a full state "
                f"and {method['separation_weeks']} weeks held after it, fewer than the {method['pool_minimum']} "
                f"required. A match among so few is only the nearest of {pool}.")
    if verdict == "no_match":
        near = nearest_outside(eligible, tstate, method)
        return (f"No credible analogue: no past week at this season had a level gap, change and momentum all within "
                f"the bands. The closest, the week ending {near['label']}, missed on {near['missed_words']}.")
    if verdict == "isolated_parallels":
        return (f"Isolated parallels: only {count} separate past episodes out of {pool} years at this season were "
                f"within the bands. Each is shown alone, without a summary.")
    return f"Analogue set: {count} separate episodes out of {pool} years at this season."


def reference_rows(table: dict, weeks: list[tuple[int, date]], method: dict) -> dict:
    rows = []
    for year, week in weeks:
        if gap_of(table, week) is None:
            continue
        rows.append({"season_year": year, "week": week.isoformat(),
                     "_followed": subsequent(table, week, method["horizons"], break_dates(method)),
                     "path": path_rows(path_of(table, week, method["path_before"], method["path_after"]),
                                       method["path_before"], method["path_after"])})
    summary = horizon_summary([row["_followed"] for row in rows], method["horizons"], with_median=True)
    for row in rows:
        row.pop("_followed")
    return {"years": [row["season_year"] for row in rows], "horizons": summary, "paths": rows}


def season_reference(table: dict, pool: list, target: date, method: dict) -> dict:
    """Every pool year at the Friday nearest the target's month and day: what followed this time of year."""
    return reference_rows(table, [(year, nearest_friday(anniversary(year, target))) for year in pool], method)


def level_reference(table: dict, level_episodes: list, method: dict) -> dict:
    """The years whose level gap alone was within its band (runs and separation as for the engine of record): what
    followed a similar level, whatever the change and momentum. Set beside the analogues, it shows what the change and
    momentum add beyond the level, which is persistent and mean-reverting."""
    return reference_rows(table, [(item["season_year"], item["week"]) for item in level_episodes], method)


def analyse(history: dict, target: date, method: dict, data: dict, first_held: dict | None = None) -> dict:
    """The analogue report for `target` (design sections 5 to 7). `data` is {"kind", "series_id", "long_id",
    "retrieved_on", "label", "vintage"}; `first_held` is optional {week: {"value", "held_at"}} (the held-at-the-time lane).
    """
    if method["status"] != "frozen":
        raise AnaloguesRefused(409, NOT_FROZEN)
    breaks = break_dates(method)
    latest = max(history) if history else None
    history = {week: value for week, value in history.items() if week <= target}
    table = gap_table(history)
    report = {"method": method["method_version"], "data": data, "parameters": params_text(method),
              "engine_of_record": "band", "not_compared": list(NOT_COMPARED),
              "target": {"week": target.isoformat(), "label": day_text(target)}}
    lines = [f"History: {data['label']}."]
    tstate = state_at(table, target)
    if not tstate["problem"] and break_problem(target, method):
        tstate = {"week": target, "problem": break_problem(target, method)}
    report["lanes"] = lanes(history, target, data, first_held, latest)
    lines += report["lanes"]["lines"]
    if tstate["problem"]:
        report.update(result={"verdict": "target_not_computable", "episodes": [], "set_aside": [],
                              "words": f"The state for the week ending {day_text(target)} cannot be computed: "
                                       f"{tstate['problem']}. Nothing is matched."},
                      pool={"years": [], "count": 0, "eligible_weeks": 0}, cross_check=None, references=None)
        report["lines"] = check_words(lines + [report["result"]["words"]])
        return report
    report["target"]["state"] = state_text(tstate)

    eligible, computed = [], []
    for week in sorted(history):
        state = state_at(table, week)
        if state["problem"] or break_problem(week, method):
            continue
        computed.append(state)
        if week + method["separation_weeks"] * WEEK > target:
            continue
        offset, season_year = season_offset(week, target)
        if abs(offset) <= method["season_days"]:
            eligible.append({**state, "offset": offset, "season_year": season_year})
    pool = sorted({state["season_year"] for state in eligible})
    report["pool"] = {"years": pool, "count": len(pool), "eligible_weeks": len(eligible)}
    by_week = {state["week"]: state for state in eligible}

    # A, the engine of record
    episodes, set_aside, qualifying = band_rule(eligible, tstate, method["bands_pp"], method)
    verdict = verdict_of(len(episodes), len(pool), method)
    shown = [] if verdict == "history_too_short" else episodes
    result = {"verdict": verdict, "qualifying_weeks": qualifying,
              "episodes": [episode_record(by_week[item["week"]], item, tstate, table, target, method)
                           for item in shown],
              "set_aside": [{"week": item["week"].isoformat(), "label": day_text(item["week"]),
                             "overlaps": item["overlaps"].isoformat()} for item in set_aside]}
    result["words"] = verdict_words(verdict, len(shown), len(pool), eligible, tstate, method)
    result["shared_between_episodes"] = shared_between_episodes([item["week"] for item in shown])
    followed = [episode["_followed"] for episode in result["episodes"]]
    result["summary"] = (horizon_summary(followed, method["horizons"], with_median=True)
                         if verdict == "analogue_set" else None)
    for episode in result["episodes"]:
        episode.pop("_followed")
    result["stability"] = (stability(eligible, tstate, episodes, method)
                           if verdict in ("analogue_set", "isolated_parallels") else None)
    for episode in result["episodes"]:
        episode["core"] = episode["season_year"] in result["stability"]["core"]
        episode["line"] += (" Core: still within the bands x0.75." if episode["core"] else
                            " Edge: within the full bands only.")
    result["nearest"] = nearest_outside(eligible, tstate, method) if verdict == "no_match" else None
    if result["nearest"]:
        week = date.fromisoformat(result["nearest"]["week"])
        result["nearest"]["path"] = path_rows(path_of(table, week, method["path_before"], method["path_after"]),
                                              method["path_before"], method["path_after"])
    report["target"]["path"] = path_rows(path_of(table, target, method["path_before"], 0), method["path_before"], 0)
    report["result"] = result

    # B and C, the cross-check. One that cannot be computed is unavailable with the exact missing input; the band
    # result of record and the other comparisons stand, and nothing is filled to make it computable.
    sigma = spreads(computed)
    reasons, b_eps, c_eps, skipped = {}, None, None, None
    flat = zero_spread(sigma)
    if flat:
        reasons["distance"] = zero_spread_reason(flat, len(computed))
    else:
        b_eps, _ = distance_rule(eligible, tstate, sigma, method)
    gap = path_gap(table, target, method)
    if gap:
        reasons["path"] = (f"the target's {method['cross_check']['path_weeks']}-week path of the level gap lacks the "
                           f"week ending {day_text(gap[0])}: {gap[1]}")
    else:
        c_eps, _, skipped = path_rule(eligible, table, target, method)
    report["cross_check"] = cross_check(episodes, b_eps, c_eps, len(pool), sigma, method, reasons, skipped)
    level_bands = {"A": method["bands_pp"]["A"], "C4": OPEN, "C13": OPEN}
    level_eps, _, _ = band_rule(eligible, tstate, level_bands, method)
    report["references"] = {"season": season_reference(table, pool, target, method),
                            "level": level_reference(table, level_eps, method)}

    lines.append(result["words"])
    refs = report["references"]
    lines.append(f"Beside them: what followed every one of the {len(refs['season']['years'])} years at this season, and "
                 f"the {len(refs['level']['years'])} years whose level gap alone was within its band, in any direction.")
    for name, words in (("distance", "B, the standardised distance"), ("path", "C, the path match")):
        if name in reasons:
            lines.append(f"Cross-check {words}, is unavailable: {reasons[name]}. The band result of record and the "
                         f"other comparisons stand.")
    if result["episodes"]:
        lines.append(shared_inputs_line(result["episodes"]))
        if len(result["episodes"]) > 1:
            lines.append(shared_between_line(result["shared_between_episodes"]))
    lines.append(f"The target's 13-week momentum is {pp(tstate['C13'])} pp: {pp(tstate['C13_stock'])} pp the stock's own "
                 f"change and {pp(tstate['C13_norm'])} pp the five-year average moving.")
    for episode in result["episodes"]:
        lines.append(episode["line"])
        lines += episode["differences"]
    lines.append("No definition break has been declared for this series." if not breaks else
                 "Declared definition breaks: " + ", ".join(day_text(b) for b in breaks) + ".")
    lines.append("Not compared: " + ", ".join(NOT_COMPARED) + ". The engine sees inventories only.")
    report["lines"] = check_words(lines)
    return report
