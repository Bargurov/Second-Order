"""Writes tests/fixtures/cbs-legacy-120010: one ok retrieval record of CBS series 120010 (SYNTHETIC values).

This script was run once against the 0.5.88 `second_order/cbs_cpi.py` module, unmodified, and its output is FROZEN.
Re-running it after Task A1 is not how the fixture is maintained: the point of the fixture is a record written by
the old module. The script is kept so the fixture can be audited: run against the 0.5.88 module it writes the same
bytes. Only `retrievals/` is kept; the `locks/` folder that `refresh` also creates is not part of the fixture.

Usage: python tests/make_cbs_legacy_fixture.py
"""
from pathlib import Path
import shutil
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
from cbs_fakes import Network, answer, clock, month  # noqa: E402
from second_order import cbs_cpi  # noqa: E402

MAY = ("2031-05-16T06:02:09+00:00", "2031-05-16T06:02:11+00:00")
TARGET = HERE / "fixtures" / "cbs-legacy-120010"


def to_april(april: str = "117.4", **changes) -> bytes:
    """February to April 2031 (SYNTHETIC), with April's value and changes given."""
    return answer(month(2031, 2, "116.9", percent="0.2", percent_year="2.4"),
                  month(2031, 3, "117.1", percent="0.2", percent_year="2.5"), month(2031, 4, april, **changes))


def main() -> None:
    with tempfile.TemporaryDirectory() as scratch:
        folder = Path(scratch) / "cbs-legacy-120010"
        cbs_cpi.refresh(folder, Network(to_april()), clock(*MAY))
        if TARGET.exists():
            shutil.rmtree(TARGET)
        shutil.copytree(folder / "retrievals", TARGET / "retrievals")


if __name__ == "__main__":
    main()
