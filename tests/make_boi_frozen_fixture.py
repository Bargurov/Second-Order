"""Writes tests/fixtures/boi-fx-0.1: two retrieval records of RER_USD_ILS (SYNTHETIC rates) as boi_fx wrote them
before a wholly blank line in an answer was skipped.

This script was run once against `second_order/boi_fx.py` as it stood at 96adcbb5 (its code unchanged; only its
docstring had been reworded since), and its output is FROZEN. Retrieval 1 is ok: a clean CRLF answer of five weekdays.
Retrieval 2 is failed: the same form ending in a wholly blank line, which that module refused as "row 7: not as many
fields as the header". The answers carry the four columns boi_fx reads and two label columns only (`Series name`, which
says SYNTHETIC, and an empty `COMMENTS`), so no label text of a real answer is frozen here. Run against a module that
skips a blank line, retrieval 2 would come out ok, which is why the script refuses to run when the target folder exists,
and refuses to copy anything unless retrieval 2 came out failed with that detail. The script is kept so the fixture can
be audited. Only `retrievals/` is kept; the `locks/` folder that `refresh` also creates is not part of the fixture. The
folder is marked `-text` in .gitattributes, so the CRLF bodies keep their bytes.

Usage: python tests/make_boi_frozen_fixture.py
"""
from pathlib import Path
import shutil
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
from boi_fakes import Network, answer, clock, rate, weekdays  # noqa: E402
from second_order import boi_fx  # noqa: E402

SERIES = "RER_USD_ILS"
TARGET = HERE / "fixtures" / "boi-fx-0.1"
FRIDAY = ("2026-10-30T14:00:05+00:00", "2026-10-30T14:00:07+00:00")
MONDAY = ("2026-11-02T14:00:05+00:00", "2026-11-02T14:00:07+00:00")
REFUSED = "The answer is not CSV with the documented columns: row 7: not as many fields as the header."
COLUMNS = ("TIME_PERIOD", "Series name", "OBS_VALUE", "RELEASE_STATUS", "SERIES_CODE", "COMMENTS")


def of_days(days: list[str]) -> bytes:
    """A clean CRLF answer: one SYNTHETIC rate per day, made from its month and date (28 October gives 3.91028)."""
    return answer(*(rate(day, f"3.9{day[5:7]}{day[8:10]}", SERIES) for day in days), header=COLUMNS, crlf=True)


def main() -> None:
    if TARGET.exists():
        raise SystemExit(f"{TARGET} exists: the frozen fixture is never rewritten")
    with tempfile.TemporaryDirectory() as scratch:
        folder = boi_fx.series_folder(Path(scratch) / "boi-fx-0.1", SERIES)
        boi_fx.refresh(folder, Network(of_days(weekdays("2026-10-26", "2026-10-30"))), clock(*FRIDAY), 5,
                       series=SERIES)
        trailing_blank = of_days(weekdays("2026-10-27", "2026-11-02")) + b"\r\n"
        result = boi_fx.refresh(folder, Network(trailing_blank), clock(*MONDAY), 5, series=SERIES)
        if (result["outcome"], result["detail"]) != ("failed", REFUSED):
            raise SystemExit(f"retrieval 2 came out {result['outcome']} ({result['detail']}): this module already "
                             "skips a blank line, so it cannot write the frozen evidence")
        shutil.copytree(folder / "retrievals", TARGET / SERIES / "retrievals")


if __name__ == "__main__":
    main()
