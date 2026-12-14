"""Writes WDISTUS1w-synthetic.xls beside this script: the SYNTHETIC book of tests/fuels_history_fakes.py, cell by cell.

xlwt (which writes the old Excel format EIA's history files use) is not a project dependency. Run this by hand in a
throwaway environment, from the repository root:

    python -m venv <scratch>/xlwt-venv
    <scratch>/xlwt-venv/Scripts/python -m pip install xlwt==1.3.0
    <scratch>/xlwt-venv/Scripts/python -I tests/fixtures/fuels-history/make_synthetic_history_file.py

tests/test_fuels_weekly_file.py checks that xlrd reads the file back as that same book.
"""
from pathlib import Path
import sys

import xlwt

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent))  # tests/, for fuels_history_fakes (standard library only)
from fuels_history_fakes import synthetic_book  # noqa: E402

DAY = xlwt.easyxf(num_format_str="M/D/YYYY")


def main() -> None:
    workbook = xlwt.Workbook()
    for name, rows in synthetic_book()["sheets"].items():
        sheet = workbook.add_sheet(name)
        for row_number, row in enumerate(rows):
            for column, (kind, value) in enumerate(row):
                if kind == "date":
                    sheet.write(row_number, column, value, DAY)
                elif kind in ("text", "number"):
                    sheet.write(row_number, column, value)
    workbook.save(str(HERE / "WDISTUS1w-synthetic.xls"))


if __name__ == "__main__":
    main()
