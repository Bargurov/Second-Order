"""The `cbs-history` operator commands (python -m second_order cbs-history ...). `refresh` is the only command that
requests CBS (one GET at a time); `status` reads only. The hidden `--rules PATH` option lets tests use a synthetic
rules file; it defaults to the committed one."""
import argparse
import hashlib
import json
from pathlib import Path

from . import cbs_cpi, cbs_history, cbs_releases
from .cbs_history_checks import monitor_agreement, printing_agreement, release_agreement
from .cbs_history_rules import RULES_FILE, decades, known_label, load_rules
from .cbs_history_view import view
from .israel_history_content import load_regimes, load_releases

SERIES = (120010, 140690, 110045)
HISTORY_DIR = cbs_cpi.CBS_DIR.parent / "cbs-history"
NEXT = "python -m second_order cbs-history status"
RULES_NAME = "content/israel-history/cbs-history-rules.json"
NEW_BASE = "currBase.baseDesc: not in the base timeline"
NEW_NAME = "not shaped as documented: month[0].name:"


def _series(text: str) -> str:
    if text != "all" and text not in {str(code) for code in SERIES}:
        raise argparse.ArgumentTypeError("one of 120010, 140690, 110045 or all")
    return text


def _decade(text: str):
    if text == "all":
        return text
    try:
        return int(text)
    except ValueError:
        raise argparse.ArgumentTypeError("a decade such as 1990, or all") from None


def add_commands(commands: argparse._SubParsersAction) -> None:
    group = commands.add_parser("cbs-history", help="CBS price indices, long history: refresh them and read status")
    actions = group.add_subparsers(dest="cbs_history_action", required=True)
    refresh = actions.add_parser("refresh", help="Request each series' decade windows and its chain, one GET at a "
                                                 "time, writing one retrieval record per request")
    refresh.add_argument("--series", type=_series, required=True, help="120010, 140690, 110045 or all")
    refresh.add_argument("--decade", type=_decade, default="all", help="One decade such as 1990, or all (default)")
    status = actions.add_parser("status", help="Each series' state, coverage, checks and remedies; reads only")
    status.add_argument("--series", type=_series, default="all", help="120010, 140690, 110045 or all (default)")
    status.add_argument("--cbs-folder", type=Path, default=cbs_cpi.CBS_DIR, help="The monitor's folder (default: data/cbs)")
    for sub in (refresh, status):
        sub.add_argument("--folder", type=Path, default=HISTORY_DIR,
                         help="The history root, one folder per series (default: data/cbs-history)")
        sub.add_argument("--rules", type=Path, default=None, help=argparse.SUPPRESS)


def _codes(args) -> list[int]:
    return list(SERIES) if args.series == "all" else [int(args.series)]


def _plan(args, rules: dict, clock) -> list[tuple[int, str, int | None]]:
    """Every request in order, validated whole before the first one: a refusal is a ValueError and writes nothing."""
    month = cbs_history._month_of(clock())
    plan = []
    for code in _codes(args):
        held = decades(rules, code, month)
        chosen = held if args.decade == "all" else [args.decade]
        for decade in chosen:
            if decade not in held:
                raise cbs_history.HistoryRefused(
                    "not_a_decade", f"Decade {decade} is not one series {code} can be requested for "
                                    f"(its decades run {held[0]} to {held[-1]}). Nothing was requested.")
        plan += [(code, "window", decade) for decade in chosen] + [(code, "chain", None)]
    return plan


def run(args: argparse.Namespace, fetch: cbs_history.Fetch | None = None, clock=cbs_history.now) -> dict:
    """A refusal is a ValueError, so main() prints "Failed: <sentence>" and exits 1."""
    rules = load_rules(args.rules) if getattr(args, "rules", None) else load_rules()
    if args.cbs_history_action == "refresh":
        return _refresh(args, rules, fetch if fetch is not None else cbs_history.real_fetch, clock)
    return _status(args, rules)


def _refresh(args, rules: dict, fetch, clock) -> dict:
    plan = _plan(args, rules, clock)
    requests = []
    for code, kind, decade in plan:
        done = cbs_history.refresh(args.folder / str(code), code, kind, decade, fetch, clock, rules)
        requests.append({"series": code, "kind": kind, "decade": decade, **done})
    states = {str(code): view(args.folder / str(code), code, rules)["state"] for code in _codes(args)}
    complete = all(r["outcome"] == "ok" for r in requests) and all(s == "ok" for s in states.values())
    return {"requests": requests, "states": states, "complete": complete, "next": NEXT}


def monitor_check(code: int, history: dict, cbs_folder: Path) -> dict:
    """Verify the folder and the series named by every retained version before comparing."""
    shown = cbs_cpi.view(cbs_cpi.series_folder(cbs_folder, code))
    if not all(cbs_cpi.is_series_request(version.get("request_url"), code)
               for observation in shown["observations"] for version in observation["versions"]):
        return {"not_available": "The monitor holds another series in this folder."}
    return monitor_agreement(history, shown)


def _remedy(folder: Path, shown: dict, rules: dict, code: int) -> dict | None:
    """For the newest failed retrieval that names a new CBS base or an API name the rules lack (and was not answered
    by a later ok retrieval of the same request): the file to edit and the text CBS served, read from the kept body
    only when its hash is the record's."""
    later_ok = set()
    for item in reversed(shown["retrievals"]):
        if item["outcome"] == "ok":
            later_ok.add(item["request_url"])
        elif item["outcome"] == "failed" and item["request_url"] not in later_ok:
            detail = item["detail"] or ""
            if detail.endswith(NEW_BASE + ".") or detail.endswith(NEW_BASE):
                kind = "base"
            elif "not shaped as documented: month[0].name:" in detail:
                kind = "name"
            else:
                continue
            served = _served(folder / "retrievals" / f"{item['retrieval']:06d}.body", item["body_sha256"], kind,
                             rules, code)
            what = "append the new base to its bases per the rebase runbook" if kind == "base" \
                else "append the API name to its names"
            return {"retrieval": item["retrieval"], "file": RULES_NAME, "served": served,
                    "words": f"Edit {RULES_NAME}: {what}"
                             + (f" ({served!r})." if served is not None else ".")}
    return None


def _served(body: Path, digest, kind: str, rules: dict, code: int) -> str | None:
    try:
        data = body.read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            return None
        entry = json.loads(data)["month"][0]
        if kind == "name":
            return entry["name"]
        return next(row["currBase"]["baseDesc"] for row in entry["date"]
                    if not known_label(rules, code, row["currBase"]["baseDesc"]))
    except (OSError, ValueError, KeyError, IndexError, TypeError, StopIteration, RecursionError):
        return None


def _status(args, rules: dict) -> dict:
    releases, regimes = load_releases(), load_regimes()
    views, shown = {}, {}
    for code in _codes(args):
        folder = args.folder / str(code)
        page = view(folder, code, rules, releases, regimes)
        views[code] = page
        entry = {"state": page["state"], "problem": page["problem"], "last_attempt": page["last_attempt"],
                 "last_success": page["last_success"], "coverage": page["coverage"],
                 "counts_by_condition": page["coverage"]["months_by_condition"], "linked": page["linked"],
                 "retrieval_facts": page["retrieval_facts"], "base_conflicts": page["base_conflicts"],
                 "agreement": {"monitor": monitor_check(code, page, args.cbs_folder)}}
        remedy = _remedy(folder, page, rules, code)
        if remedy is not None:
            entry["remedy"] = remedy
        shown[str(code)] = entry
    recorded, problem = cbs_releases.releases(args.cbs_folder)
    agreement = {"releases": {**release_agreement(releases, recorded), "problem": problem},
                 "printing": printing_agreement(releases, views)}
    return {"series": shown, "agreement": agreement}
