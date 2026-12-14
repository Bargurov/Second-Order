"""SYNTHETIC answers of the Bank of Israel's series database (SDMX v2, dataflow EXR) in CSV, for boi_fx. No network is
reached and no rate here is real.

The column names are the ones the fact sheet records in Q1 and Q2: the EXR dimension and attribute codes, and the
label columns of a `labels=both` CSV answer (`Series name`, `Frequency`, `Confidentiality status`, ...). The fact sheet:
docs/superpowers/research/research_notes/Israel economic monitor sources/bank_of_israel_rates_fx.md (private; not in the public repository).
HEADER holds the four columns boi_fx reads among the others, in an order different from the recorded one, since boi_fx
reads columns by name.

Every day is a weekday of the fuels fake's span (tests/fuels_fakes.py: FIRST 2025-09-01 to LAST 2026-11-03), and every
value is made up. `answer` can add a UTF-8 BOM, CRLF line ends, and labels holding commas with every field quoted:
forms a server may send.
"""
import csv
from datetime import date, datetime, timedelta
import io
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # imported by a script: the project from the root
from second_order.cbs_cpi import Answer  # noqa: E402

CSV_TYPE = "text/csv;charset=UTF-8"  # the type the fact sheet records for a CSV answer
FIRST, LAST = date(2025, 9, 1), date(2026, 11, 3)  # the fuels fake's span

HEADER = ("TIME_PERIOD", "Series name", "OBS_VALUE", "FREQ", "Frequency", "BASE_CURRENCY", "COUNTER_CURRENCY",
          "UNIT_MEASURE", "Unit of Measure", "RELEASE_STATUS", "RELEASE STATUS", "DATA_TYPE", "SERIES_CODE",
          "DATA_SOURCE", "Data source", "TIME_COLLECT", "Time period collection", "CONF_STATUS",
          "Confidentiality status", "PUB_WEBSITE", "Published on the website", "UNIT_MULT", "Unit multiplier",
          "COMMENTS")
# The code columns hold the codes the fact sheet records; every label column holds invented SYNTHETIC text (boi_fx reads
# no label), so no label of a real answer is copied here.
COMMON = {"FREQ": "D", "Frequency": "SYNTHETIC frequency label", "COUNTER_CURRENCY": "ILS", "UNIT_MEASURE": "ILS",
          "Unit of Measure": "SYNTHETIC unit label", "RELEASE STATUS": "SYNTHETIC release status label",
          "DATA_TYPE": "OF00", "DATA_SOURCE": "BOI_MRKT", "Data source": "SYNTHETIC data source label",
          "TIME_COLLECT": "V", "Time period collection": "SYNTHETIC collection label", "CONF_STATUS": "F",
          "Confidentiality status": "SYNTHETIC confidentiality label", "PUB_WEBSITE": "Y",
          "Published on the website": "SYNTHETIC website label", "UNIT_MULT": "0",
          "Unit multiplier": "SYNTHETIC multiplier label", "COMMENTS": ""}
BASES = {"RER_USD_ILS": ("USD", "US dollar"), "RER_EUR_ILS": ("EUR", "Euro")}


def rate(day: str, value: str, series: str = "RER_USD_ILS", status: str = "YP") -> dict:
    """One observation's fields by column name: the four boi_fx reads (the labels are filled in by `answer`)."""
    return {"SERIES_CODE": series, "TIME_PERIOD": day, "OBS_VALUE": value, "RELEASE_STATUS": status}


def answer(*rates: dict, header: tuple = HEADER, bom: bool = False, crlf: bool = False, quoted: bool = False) -> bytes:
    """The CSV bytes of these observations under `header`. `quoted` puts commas in the label fields and quotes every
    field (the four read ones included)."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\r\n" if crlf else "\n",
                        quoting=csv.QUOTE_ALL if quoted else csv.QUOTE_MINIMAL)
    writer.writerow(header)
    for given in rates:
        fields = {**COMMON, **_labels(given["SERIES_CODE"], quoted), **given}
        writer.writerow([fields.get(column, "") for column in header])
    return (b"\xef\xbb\xbf" if bom else b"") + out.getvalue().encode("utf-8")


def _labels(series: str, commas: bool) -> dict:
    code, name = BASES.get(series, ("XXX", "Unknown"))
    labels = {"BASE_CURRENCY": code, "Series name": f"SYNTHETIC representative rate {name}/New Israeli shekel"}
    if commas:
        labels.update({"Series name": f"SYNTHETIC representative rate, {name}/New Israeli shekel",
                       "Confidentiality status": "SYNTHETIC, an invented label", "COMMENTS": "SYNTHETIC, made up"})
    return labels


def weekdays(first: str, last: str) -> list[str]:
    """The weekdays from `first` to `last` (ISO days, both inside the fuels fake's span), in order."""
    day, end = date.fromisoformat(first), date.fromisoformat(last)
    assert FIRST <= day <= end <= LAST, (first, last)
    held = []
    while day <= end:
        if day.weekday() < 5:
            held.append(day.isoformat())
        day += timedelta(days=1)
    return held


class Network:
    """A fake boi_fx fetch (SYNTHETIC): gives its answers in turn and keeps each requested address in `requests`.
    Bytes become an HTTP 200 CSV answer; an `Answer` is given as it is; an exception is raised."""

    def __init__(self, *answers):
        self.answers, self.requests = list(answers), []

    def __call__(self, url: str) -> Answer:
        self.requests.append(url)
        reply = self.answers.pop(0)
        if isinstance(reply, BaseException):
            raise reply
        return reply if isinstance(reply, Answer) else Answer(200, CSV_TYPE, reply)


def clock(*moments):
    """A SYNTHETIC clock giving each moment in turn (aware datetimes, or ISO text with +00:00); a refresh reads it
    twice."""
    pending = [moment if isinstance(moment, datetime) else datetime.fromisoformat(moment) for moment in moments]

    def read() -> datetime:
        return pending.pop(0)

    return read
