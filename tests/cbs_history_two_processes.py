"""A helper for tests/test_cbs_history_refresh.py: one long-history refresh whose fetch waits, so a second process can
meet its lock.

Usage: python tests/cbs_history_two_processes.py FOLDER LOG GO RULES. The fetch appends the address to LOG, waits up to
20 seconds for the file GO to exist, then answers one SYNTHETIC month. Nothing is requested from any network."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # run as a script: the project from the root
from cbs_history_fakes import JSON_TYPE, row, window_answer  # noqa: E402  (this script's folder is on the path)
from second_order import cbs_history  # noqa: E402
from second_order.cbs_history import Answer, HistoryRefused  # noqa: E402
from second_order.cbs_history_rules import load_rules  # noqa: E402


def main(folder: Path, log: Path, go: Path, rules: Path) -> int:
    def slow(url: str) -> Answer:
        with log.open("a", encoding="utf-8") as handle:
            handle.write(url + "\n")
        deadline = time.monotonic() + 20
        while not go.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        return Answer(200, JSON_TYPE, window_answer(row(2031, 1, "101.5")))

    try:
        result = cbs_history.refresh(folder, 120010, "window", 2030, slow,
                                     clock=lambda: datetime(2031, 5, 16, 6, 0, tzinfo=timezone.utc),
                                     rules=load_rules(rules))
        print(json.dumps(result))
        return 0
    except HistoryRefused as refused:
        print(f"Failed: {refused.code}: {refused}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main(*(Path(arg) for arg in sys.argv[1:5])))
