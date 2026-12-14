"""The CBS CPI operator commands (python -m second_order cbs ...). `refresh` is the only command that requests CBS.

`--series` names one series of cbs_cpi.SERIES_TABLE, or `all` (one GET each, in the order 120010, 140690, 110045).
Without it both commands act on 120010 alone and give the result they gave before the other series existed; a
namespace with no `series` attribute (as a script or another module builds one) means the same. `--folder` is the
CBS root, and each series uses cbs_cpi.series_folder(root, code)."""
import argparse
from pathlib import Path

from . import cbs_cpi

NEXT = "python -m second_order cbs status"
CHOICES = (*(str(code) for code in cbs_cpi.SERIES_TABLE), "all")


def _last(text: str) -> int:
    """--last N: a whole number of months from 1 to MAX_LAST; anything else is the parser's exit 2."""
    try:
        number = int(text)
    except ValueError:
        number = 0
    if not 1 <= number <= cbs_cpi.MAX_LAST:
        raise argparse.ArgumentTypeError(f"a whole number from 1 to {cbs_cpi.MAX_LAST}")
    return number


def add_commands(commands: argparse._SubParsersAction) -> None:
    cbs = commands.add_parser("cbs", help="CBS consumer price index series 120010, 140690 and 110045: refresh them "
                                          "and read their status")
    actions = cbs.add_subparsers(dest="cbs_action", required=True)
    refresh = actions.add_parser("refresh", help="Request a series once (one GET) and write one retrieval record; "
                                                 "with --series all, each series in turn")
    refresh.add_argument("--last", type=_last, default=cbs_cpi.DEFAULT_LAST, metavar="N",
                         help=f"How many of the latest months to ask for, 1 to {cbs_cpi.MAX_LAST} "
                              f"(default {cbs_cpi.DEFAULT_LAST})")
    status = actions.add_parser("status", help="The records' state, last attempt and success, and each month's "
                                               "current version; reads the folder only")
    for sub in (refresh, status):
        sub.add_argument("--folder", type=Path, default=cbs_cpi.CBS_DIR, help="The CBS folder (default: data/cbs)")
        # Left out, the attribute is not set at all (SUPPRESS), so the result is told apart from an explicit 120010.
        sub.add_argument("--series", choices=CHOICES, default=argparse.SUPPRESS,
                         help="One series, or all three in the order 120010, 140690, 110045 (default: 120010)")


def run(args: argparse.Namespace, fetch: cbs_cpi.Fetch | None = None, clock=cbs_cpi.now) -> dict:
    """A refusal is a ValueError, so main() prints "Failed: <sentence>" and exits 1. A refresh's result adds the
    folder's view state after the write; it is complete only when the retrieval is ok and the folder reads (state ok),
    so an ok retrieval beside an earlier record that does not verify is not complete (main() exits 1).

    An explicit --series adds "series" to the result. With `all`, each series' result (refresh or status) is one item
    of "series"; a refresh's refusal on one series is that item (complete false) and never stops the others, and the
    whole is complete only when every series is."""
    choice = str(getattr(args, "series", "120010"))
    named = hasattr(args, "series")
    if args.cbs_action == "refresh":
        fetch = fetch if fetch is not None else cbs_cpi.real_fetch
        if choice == "all":
            results = [_refresh_each(args.folder, code, fetch, clock, args.last) for code in cbs_cpi.SERIES_TABLE]
            return {"series": results, "complete": all(item["complete"] for item in results), "next": NEXT}
        code = int(choice)
        result = _refresh(args.folder, code, fetch, clock, args.last)
        return {**({"series": code} if named else {}), **result, "next": NEXT}
    if choice == "all":
        return {"series": [{"series": code, **_status(args.folder, code)} for code in cbs_cpi.SERIES_TABLE]}
    code = int(choice)
    return {**({"series": code} if named else {}), **_status(args.folder, code)}


def _refresh(root: Path, code: int, fetch: cbs_cpi.Fetch, clock, last: int) -> dict:
    folder = cbs_cpi.series_folder(root, code)
    result = cbs_cpi.refresh(folder, fetch, clock, last, series=code)
    state = cbs_cpi.view(folder)["state"]
    return {**result, "state": state, "complete": result["outcome"] == "ok" and state == "ok"}


def _refresh_each(root: Path, code: int, fetch: cbs_cpi.Fetch, clock, last: int) -> dict:
    """One series of `--series all`: its refusal is its own result, so it never blocks the others."""
    try:
        return {"series": code, **_refresh(root, code, fetch, clock, last)}
    except cbs_cpi.CbsRefused as refused:
        return {"series": code, "refused": refused.code, "detail": str(refused), "complete": False}


def _status(root: Path, code: int) -> dict:
    page = cbs_cpi.view(cbs_cpi.series_folder(root, code))
    months = [{"period": item["period"], "base_desc": item["base_desc"], "value": item["versions"][-1]["value"],
               "version": item["versions"][-1]["version"], "versions": len(item["versions"])}
              for item in page["observations"]]
    return {"state": page["state"], "problem": page["problem"], "last_attempt": page["last_attempt"],
            "last_success": page["last_success"], "months": months}
