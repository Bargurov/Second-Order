"""A helper for tests/test_cbs_cli.py: one `cbs refresh` whose fetch waits, so a second process can meet its lock.

Usage: python tests/cbs_two_processes.py FOLDER LOG GO. The fetch appends the address to LOG, waits up to 20 seconds
for the file GO to exist, then answers one SYNTHETIC month. Nothing is requested from any network."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # run as a script: the project from the root
from cbs_fakes import JSON_TYPE, answer, month  # noqa: E402  (this script's folder is on the path)
from second_order import cbs_cli  # noqa: E402
from second_order.cbs_cpi import Answer  # noqa: E402


def main(folder: Path, log: Path, go: Path) -> int:
    def slow(url: str) -> Answer:
        with log.open("a", encoding="utf-8") as handle:
            handle.write(url + "\n")
        deadline = time.monotonic() + 20
        while not go.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        return Answer(200, JSON_TYPE, answer(month(2031, 1, "101.5")))

    try:
        result = cbs_cli.run(argparse.Namespace(cbs_action="refresh", last=3, folder=folder), fetch=slow,
                         clock=lambda: datetime(2031, 5, 16, 6, 0, tzinfo=timezone.utc))
        print(json.dumps(result))
        return 0
    except ValueError as exc:
        print(f"Failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])))
