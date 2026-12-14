"""The Bank of Israel representative-rate commands (boi refresh, boi status), for the owner's personal research use.
`refresh` is the only command that requests the Bank of Israel.

`boi refresh` requires `--series`: RER_USD_ILS, RER_EUR_ILS or `all` (one GET each, RER_USD_ILS then RER_EUR_ILS).
`boi status` only reads, so its `--series` defaults to `all`. `--folder` is the BoI root, and each series uses
boi_fx.series_folder(root, series)."""
import argparse
from pathlib import Path

from . import boi_fx

NEXT = "python -m second_order boi status"
CHOICES = (*boi_fx.SERIES, "all")


def _last(text: str) -> int:
    """--last N: a whole number of days from 1 to MAX_LAST; anything else is the parser's exit 2."""
    try:
        number = int(text)
    except ValueError:
        number = 0
    if not 1 <= number <= boi_fx.MAX_LAST:
        raise argparse.ArgumentTypeError(f"a whole number from 1 to {boi_fx.MAX_LAST}")
    return number


def add_commands(commands: argparse._SubParsersAction) -> None:
    boi = commands.add_parser("boi", help="Bank of Israel representative rates RER_USD_ILS and RER_EUR_ILS, for the "
                                          "owner's personal research use: refresh them and read their status")
    actions = boi.add_subparsers(dest="boi_action", required=True)
    refresh = actions.add_parser("refresh", help="Request a series once (one GET) and write one retrieval record; "
                                                 "with --series all, each series in turn")
    refresh.add_argument("--series", choices=CHOICES, required=True,
                         help="One series, or all in the order RER_USD_ILS, RER_EUR_ILS")
    refresh.add_argument("--last", type=_last, default=boi_fx.DEFAULT_LAST, metavar="N",
                         help=f"How many of the latest days to ask for, 1 to {boi_fx.MAX_LAST} "
                              f"(default {boi_fx.DEFAULT_LAST})")
    status = actions.add_parser("status", help="The records' state, last attempt and success, and each day's current "
                                               "version; reads the folder only")
    status.add_argument("--series", choices=CHOICES, default="all", help="One series, or all (default: all)")
    for sub in (refresh, status):
        sub.add_argument("--folder", type=Path, default=boi_fx.BOI_DIR,
                         help="The BoI root (default: data/boi/fx); each series in <root>/<SERIES>")


def run(args: argparse.Namespace, fetch: boi_fx.Fetch | None = None, clock=boi_fx.now) -> dict:
    """A refusal is a ValueError (one series named alone). A refresh's result adds the folder's view state after the
    write; it is complete only when the retrieval is ok and the folder reads (state ok). With `all`, each series'
    result is one item of "series"; a refresh's refusal on one series is that item (complete false) and never stops
    the other, and the whole is complete only when every series is."""
    if args.boi_action == "refresh":
        fetch = fetch if fetch is not None else boi_fx.real_fetch
        if args.series == "all":
            results = [_refresh_each(args.folder, series, fetch, clock, args.last) for series in boi_fx.SERIES]
            return {"series": results, "complete": all(item["complete"] for item in results), "next": NEXT}
        return {"series": args.series, **_refresh(args.folder, args.series, fetch, clock, args.last), "next": NEXT}
    if args.series == "all":
        return {"series": [{"series": series, **_status(args.folder, series)} for series in boi_fx.SERIES]}
    return {"series": args.series, **_status(args.folder, args.series)}


def _refresh(root: Path, series: str, fetch: boi_fx.Fetch, clock, last: int) -> dict:
    folder = boi_fx.series_folder(root, series)
    result = boi_fx.refresh(folder, fetch, clock, last, series=series)
    state = boi_fx.view(folder)["state"]
    return {**result, "state": state, "complete": result["outcome"] == "ok" and state == "ok"}


def _refresh_each(root: Path, series: str, fetch: boi_fx.Fetch, clock, last: int) -> dict:
    """One series of `--series all`: its refusal is its own result, so it never stops the other."""
    try:
        return {"series": series, **_refresh(root, series, fetch, clock, last)}
    except boi_fx.BoiRefused as refused:
        return {"series": series, "refused": refused.code, "detail": str(refused), "complete": False}


def _status(root: Path, series: str) -> dict:
    page = boi_fx.view(boi_fx.series_folder(root, series))
    days = [{"day": item["period"], "value": item["versions"][-1]["value"], "version": item["versions"][-1]["version"],
             "versions": len(item["versions"]), "latest": item["latest"]} for item in page["observations"]]
    return {"state": page["state"], "problem": page["problem"], "last_attempt": page["last_attempt"],
            "last_success": page["last_success"], "days": days, "scope": page["scope"],
            "permission": page["permission"]}
