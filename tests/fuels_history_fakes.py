"""A SYNTHETIC EIA history workbook, as a book (fuels_weekly_file.read_book's shape). Standard library only, so the
fixture's generator (tests/fixtures/fuels-history/make_synthetic_history_file.py) can run in a throwaway environment
that holds xlwt and nothing of the project.

The layout copies EIA's real history file for WDISTUS1 (read once on 2026-12-03, docs/superpowers/specs/
2026-12-03-fuels-weekly-history-file-design.md, "The real file"); every value, the source line and the contact cells are
made up and say SYNTHETIC where they are text.
"""
from datetime import date, datetime, timedelta, timezone

TITLE = "Weekly U.S. Ending Stocks of Distillate Fuel Oil  (Thousand Barrels)"  # two spaces, as EIA's title has
SOURCE = "SYNTHETIC test file, not EIA's data"
HISTORY_RETRIEVED = datetime(2026, 12, 3, 11, 31, tzinfo=timezone.utc)
HISTORY_LAST_MODIFIED = "Wed, 02 Dec 2026 15:39:05 GMT"
NULL_WEEK = date(2023, 6, 2)  # the week the synthetic file gives no value (EIA's null)


def _fridays(first: date, last: date) -> list[date]:
    return [first + timedelta(weeks=n) for n in range((last - first).days // 7 + 1)]


HISTORY_ROWS: list[tuple[date, int | None]] = [
    (week, None if week == NULL_WEEK else 100000 + (number * 7919) % 20000)
    for number, week in enumerate(_fridays(date(2019, 1, 4), date(2026, 11, 27)))]


def slashed(day: date) -> str:
    """EIA's M/D/YYYY, as the Contents sheet writes a day."""
    return f"{day.month}/{day.day}/{day.year}"


def _row(*cells, width: int) -> list[tuple[str, object]]:
    out = [("empty", None) if cell is None else cell if isinstance(cell, tuple) else ("text", cell) for cell in cells]
    return out + [("empty", None)] * (width - len(out))


def synthetic_book(series_id: str = "WDISTUS1", rows: list[tuple[date, float | int | None]] = HISTORY_ROWS,
                   title: str = TITLE, release: str | None = "12/2/2026", latest: str | None = None,
                   source: str = SOURCE) -> dict:
    """The book of a SYNTHETIC history file: EIA's two sheets and cells, `rows` as (Friday, value or None). `latest`
    (the Contents sheet's "Latest Data for") defaults to the last row's day; `release` None leaves the "Release Date:"
    row empty."""
    latest = slashed(rows[-1][0]) if latest is None and rows else latest
    six = 6
    contents = [
        _row(width=six),
        _row(None, "Workbook Contents", width=six),
        _row(None, title, width=six),
        _row(width=six),
        _row(None, "Click worksheet name or tab at bottom for data", width=six),
        _row(None, "Worksheet Name", "Description", "# Of Series", "Frequency", "Latest Data for", width=six),
        _row(None, "Data 1", title, ("number", 1.0), "Weekly", latest, width=six),
        _row(width=six),
        _row(None, "Release Date:", release, width=six) if release is not None else _row(width=six),
        _row(None, "Next Release Date:", "SYNTHETIC", width=six),
        _row(None, "Excel File Name:", f"{series_id.lower()}w.xls", width=six),
        _row(None, "Available from Web Page:",
             f"https://www.eia.gov/dnav/pet/hist/LeafHandler.ashx?n=PET&s={series_id}&f=W", width=six),
        _row(None, "Source:", source, width=six),
        _row(None, "For Help, Contact:", "SYNTHETIC", width=six),
        _row(None, None, "SYNTHETIC", None, None, "SYNTHETIC", width=six)]
    data = [_row("Back to Contents", f"Data 1: {title}", width=2), _row("Sourcekey", series_id, width=2),
            _row("Date", title, width=2)]
    for week, value in rows:
        data.append([("date", datetime(week.year, week.month, week.day)),
                     ("empty", None) if value is None else ("number", float(value))])
    return {"sheets": {"Contents": contents, "Data 1": data}}
