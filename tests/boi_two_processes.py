"""A helper for tests/test_boi_cli.py: one `boi refresh --series RER_USD_ILS` whose fetch waits, so a second process can
meet its lock.

Usage: python tests/boi_two_processes.py ROOT LOG GO. The fetch appends the address to LOG, waits up to 20 seconds for
the file GO to exist, then answers one SYNTHETIC day. Nothing is requested from any network. boi_cli.run is called
directly: nothing registers `boi` in `python -m second_order` yet."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # run as a script: the project from the root
from boi_fakes import CSV_TYPE, answer, rate  # noqa: E402  (this script's folder is on the path)
from second_order import boi_cli  # noqa: E402
from second_order.cbs_cpi import Answer  # noqa: E402


def main(root: Path, log: Path, go: Path) -> int:
    def slow(url: str) -> Answer:
        with log.open("a", encoding="utf-8") as handle:
            handle.write(url + "\n")
        deadline = time.monotonic() + 20
        while not go.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        return Answer(200, CSV_TYPE, answer(rate("2026-11-03", "3.9150")))

    try:
        result = boi_cli.run(argparse.Namespace(boi_action="refresh", series="RER_USD_ILS", last=30, folder=root),
                             fetch=slow, clock=lambda: datetime(2026, 11, 3, 14, 0, tzinfo=timezone.utc))
        print(json.dumps(result))
        return 0
    except ValueError as exc:
        print(f"Failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])))
