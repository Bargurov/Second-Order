"""The analogue commands (python -m second_order analogues ...). `calibrate` reads the long history and the method file
and never a horizon value; only `--write` changes anything, and only a draft method file."""
import argparse
from datetime import date
from pathlib import Path

from . import analogues_calibrate, analogues_method, fuels_snapshots, fuels_weekly_snapshots
from .fuels_weekly_long import load_long


def add_commands(commands: argparse._SubParsersAction) -> None:
    analogues = commands.add_parser("analogues", help="The historical analogues: calibrate the tolerance bands")
    actions = analogues.add_subparsers(dest="analogues_action", required=True)
    calibrate = actions.add_parser("calibrate", help="Print the spread of the real features and the bands it gives; "
                                                     "--write freezes a draft method file")
    calibrate.add_argument("--series", required=True, choices=[analogues_method.SERIES_ID], metavar="ID")
    calibrate.add_argument("--snapshots", type=Path, default=fuels_snapshots.SNAPSHOTS_DIR)
    calibrate.add_argument("--method", type=Path, default=analogues_method.METHOD_FILE, metavar="PATH")
    calibrate.add_argument("--write", action="store_true", help="Rewrite the method file as frozen (a draft only)")


def calibrate_report(series: str, snapshots: Path, method_path: Path, write: bool, today: date | None = None) -> dict:
    method = analogues_method.load_method(method_path)
    if write and method["status"] == "frozen":
        raise analogues_method.AnaloguesRefused(500, analogues_calibrate.REFUSED_FROZEN)
    long = load_long(fuels_weekly_snapshots.weekly_folder(snapshots), series)
    if long["state"] != "verified":
        raise analogues_method.AnaloguesRefused(503, f"long history: {long['problem']}")
    found = analogues_calibrate.spread(long["values"], method)
    written = analogues_calibrate.bands_of(found)
    report = {"series_id": series, "long_id": long["long_id"], "through_week": found["through_week"].isoformat(),
              "weeks_with_state": found["weeks_with_state"], "sd_pp": written["sd_pp"], "bands_pp": written["bands_pp"],
              "method_status": method["status"], "written": False}
    if write:
        import json
        draft = json.loads(Path(method_path).read_text(encoding="utf-8"))
        record = analogues_calibrate.frozen(draft, long["long_id"], found, today or date.today())
        analogues_calibrate.write_method(method_path, record)
        report.update(written=True, bands_pp=record["bands_pp"])
    return report


def run(args: argparse.Namespace) -> dict:
    return calibrate_report(args.series, args.snapshots, args.method, args.write)
