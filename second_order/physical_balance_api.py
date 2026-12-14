"""Read-only U.S. distillate balance. All calculations and checks run within one vintage at a time."""
from datetime import date, datetime, timedelta
from fractions import Fraction
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from fastapi.encoders import jsonable_encoder

from . import (balance_definition, balance_fuels, balance_readings, balance_vintages, fuels_standing,
               fuels_trial, fuels_view, fuels_weekly_snapshots, fuels_weekly_sources)
from .fuels_sources import FuelsRefused

VIEW_VERSION = "physical-balance-view-0.1"
NAMES = {"stocks": "Primary stocks", "production": "Production", "imports": "Imports", "exports": "Exports",
         "supplied": "Product supplied", "utilization": "Refinery utilization", "capacity": "Capacity"}


def _problems(problems):
    messages = []
    for problem in problems:
        code, day = problem["code"], problem.get("period")
        role = NAMES.get(problem.get("role"), "Series")
        if code == "period_withheld":
            messages.append(_problems(problem["problems"]))
        elif code == "not_comparable":
            messages.append(f"{day} falls in the EIA export undercount window (exports and product supplied).")
        elif code == "too_few_years":
            messages.append("A seasonal comparison needs at least four complete reference years.")
        elif code == "mixed_vintage":
            dates = problem.get("release_dates") or sorted({d for d in problem.get("latest_weeks", {}).values() if d})
            messages.append("The available series have mixed retrievals or week endings" +
                            (" (" + ", ".join(map(str, dates)) + ")." if dates else "."))
        elif code == "null":
            messages.append(f"{role} has no published value for {day}.")
        else:
            messages.append(f"{role} is missing" + (f" for {day}." if day else " for this comparison."))
    return " ".join(dict.fromkeys(messages)) or None


def window(comparison):
    return {"years": [entry["year"] for entry in comparison["years"]],
            "matches": [entry["weeks"] for entry in comparison["years"]],
            "excluded": [{"year": row["year"], "reason": _problems(row["problems"])}
                         for row in comparison["excluded"]],
            "calendar_flags": comparison.get("calendar_flags", []),
            "problem": _problems(comparison["problems"])}


def _schedule(content: Path, period: date):
    """Use only approved, covered rounds, preserving the local scheduled date and any recorded move."""
    rounds = []
    trial_path, standing_path = content / "expectation-trial.json", content / "standing-round.json"
    if trial_path.is_file():
        trial, _ = fuels_trial.load_trial(trial_path)
        if trial["status"] == "approved":
            rounds.extend(trial["rounds"])
    if standing_path.is_file():
        standing, _ = fuels_standing.load_standing(standing_path)
        for offset in range(4):
            day = period + timedelta(weeks=offset)
            if standing["status"] == "approved" and standing["from_week"] <= day.isoformat() <= standing["until_week"]:
                rounds.append(fuels_standing.round_of(standing, day))
    return {date.fromisoformat(r["week_ending"]): datetime.fromisoformat(
        r["moves"][-1]["to"] if r["moves"] else r["scheduled"]) for r in rounds if not r["not_held"]}


def _vintage(definition, record, entry, vintage, period, scheduled, attribution):
    balance = entry["balance"]
    season = balance_fuels.vintage_season(definition, vintage, period)
    week = season["week"]
    views = {kind: window(season[kind]) for kind in ("week", "four_week", "later")}
    views["week"].update({key: week[key] for key in ("terms", "stock_change", "closure_residual", "shares")})
    views["four_week"]["terms"] = season["four_week"]["terms"]
    views["stock_level_range"] = season["stock_level_range"]
    references = balance_fuels.reference_map([period + timedelta(weeks=i) for i in range(-3, 4)])
    checks = balance_readings.evaluate_readings(definition, record, vintage, period, references, scheduled)
    readings = {item["id"]: item for item in record["readings"]}
    checks["readings"] = [{**readings[item["id"]], **item} for item in checks["readings"]]
    newest = max(vintage["table"]["stocks"])
    return {**entry, "published": entry["release_date"] if newest == period.isoformat() else None,
            "attribution": {role: attribution[sid][role] for role, sid in entry["sources"].items()},
            "balance": {**balance, "problem": _problems(balance["problems"])},
            "season": views, "checks": checks}


def _weeks(vintages, roles):
    # A newer one-series file cannot move the default week. Keep explicit requests for gaps answerable.
    held, observed = set(), set()
    for vintage in vintages:
        table = vintage["table"]
        observed.update(table.get("stocks", {}))
        if vintage["mixed"] is None and roles.keys() <= table.keys():
            common = set.intersection(*(set(table[key]) for key in roles))
            held.update(day for day in common
                        if (date.fromisoformat(day) - timedelta(weeks=1)).isoformat() in table["stocks"])
    return sorted(held or observed, reverse=True)


def view(content: Path, weekly: Path | None, week: str | None = None, synthetic: bool = False):
    if week is not None:
        try:
            requested = date.fromisoformat(week)
            if requested.isoformat() != week or requested.weekday() != 4 or not 7 <= requested.year <= 9998:
                raise ValueError
        except ValueError:
            raise HTTPException(422, "Choose a Friday in YYYY-MM-DD format.") from None
    definition, definition_sha = balance_definition.load_definition("us-distillate-weekly")
    # Pin the checked file. Draft build interpretations are deliberately outside the loader.
    record, _ = balance_readings.load_readings(definition)[0]
    sources, sources_sha = fuels_weekly_sources.load_weekly_sources(content)
    loaded = fuels_weekly_snapshots.load_weekly(weekly)
    found = balance_fuels.vintages_from_weekly(definition, sources, loaded)
    vintages = found["vintages"]
    series = balance_fuels.identity_series(definition)
    weeks = _weeks(vintages, series)
    if week is None and weeks:
        week = weeks[0]
    result = {"view_version": VIEW_VERSION, "provider_called": False,
              "synthetic": synthetic or any(fuels_view._made_up(s) for s in loaded["snapshots"]),
              "week": week, "weeks": weeks, "state": "withheld", "problem": None, "series": series,
              "first_held": None, "later": None, "revisions": [],
              "definition_sha256": definition_sha, "sources_sha256": sources_sha,
              "missing": [item["text"] for item in definition["missing"]],
              "skipped": [{key: row[key] for key in ("snapshot_id", "role", "state")}
                          for row in found["skipped"] + found["context_skipped"]]}
    if loaded["state"] != "verified" or week is None:
        result["problem"] = ("The weekly store failed verification." if loaded["state"] == "changed" else
                             "No weekly U.S. distillate stocks are held here.")
        return result
    period = date.fromisoformat(week)
    chosen = balance_vintages.select(definition, vintages, period)
    result.update(state=chosen["state"], problem=_problems(chosen["problems"]), revisions=chosen["revisions"])
    if chosen["state"] == "selected":
        by_id = {v["id"]: v for v in vintages}
        scheduled = _schedule(content, period)
        known = {row["series_id"]: row for row in sources["series"]}
        used = {sid for key in ("first_held", "later") for sid in chosen[key]["sources"].values()}
        attribution = {}
        for snap in loaded["snapshots"]:
            if snap["snapshot_id"] in used:
                retrieved = datetime.fromisoformat(snap["retrieved_at"]).date()
                attribution[snap["snapshot_id"]] = {
                    role: fuels_weekly_sources.weekly_attribution(known[code], retrieved)
                    for role, code in series.items() if code in snap["series"]}
        for key in ("first_held", "later"):
            entry = chosen[key]
            if key == "later" and entry["vintage"] == chosen["first_held"]["vintage"]:
                result[key] = result["first_held"]
            else:
                result[key] = _vintage(definition, record, entry, by_id[entry["vintage"]], period, scheduled, attribution)
    # All arithmetic, thresholds and state decisions above are exact. Convert only the display values.
    return jsonable_encoder(result, custom_encoder={Fraction: lambda v: int(v) if v.denominator == 1 else float(v)})


def add_routes(app: FastAPI, *, fuels_content: Path, fuels_weekly: Path | None, synthetic: bool = False):
    @app.get("/api/fuels/balance")
    def balance(response: Response, week: str | None = None) -> dict:
        response.headers["Cache-Control"] = "private, no-store"
        try:
            return view(fuels_content, fuels_weekly, week, synthetic)
        except (balance_definition.BalanceRefused, FuelsRefused) as exc:
            raise HTTPException(exc.status, "The local balance records could not be verified.") from None
        except (OSError, ValueError, TypeError, KeyError, OverflowError, fuels_trial.TrialRefused):
            raise HTTPException(500, "The local balance records could not be read.") from None
