"""Copper demand by use from the retained IEA Critical Minerals Dataset 2026 (metals-demand-0.1).

It reads no file: it takes the {cell: text} of sheet 1 (what thesis_sources.content returns) and checks the copper block
cell by cell. Every figure is the workbook's own stored number or an exact Fraction share, part or factor of stored
numbers, shown at one decimal (ROUND_HALF_EVEN). A value that rounds to 0.0 but is not zero shows as "under 0.1".
Years are strings everywhere. The reader in the frontend recomputes every share, part, factor and excess from the stored
strings in rows, subtotal and total.
"""
from decimal import Decimal, ROUND_HALF_EVEN
from fractions import Fraction

from . import metals_iea
from .metals_iea import IeaRefused, stored

ENGINE = "metals-demand-0.1"
ROWS = ("Solar PV", "Wind", "Other low emissions power generation", "Electric vehicles", "Grid battery storage",
        "Electricity networks", "Hydrogen technologies")
SUBTOTAL, OTHER, TOTAL = "Total energy technologies", "Other uses", "Total demand"
LEAD = "Electric vehicles"
TITLE = "Copper"
FIRST_ROW = 8
UNDER = "under 0.1"
MAIN_SHARE, MAIN_PART = Fraction(1), Fraction(5)


class DemandRefused(IeaRefused):
    """The copper demand block is not the layout this reader understands. `place` is "sheet!cell"."""


def _fraction(text):
    return Fraction(Decimal(text))


def _tenth(value):
    """A Fraction at one decimal, half-even; "under 0.1" when it rounds to 0.0 but is not zero."""
    quotient = Decimal(value.numerator) / Decimal(value.denominator)
    shown = quotient.quantize(Decimal("0.1"), ROUND_HALF_EVEN)
    if shown == 0:
        return UNDER if value != 0 else "0.0"
    return str(shown)


def _plain(value):
    return metals_iea._plain(Decimal(value.numerator) / Decimal(value.denominator)) if value.denominator != 1 \
        else str(value.numerator)


def _refuse(ref, rule):
    raise DemandRefused(metals_iea.DEMAND_SHEET + "!" + ref, rule)


def _layout(cells):
    sheet = metals_iea._Sheet(metals_iea.DEMAND_SHEET, cells)
    try:
        metals_iea._check_demand_headers(sheet)
        start = sheet.only("A", TITLE)
        if start != FIRST_ROW - 1:
            sheet.refuse("A" + str(start), "the copper block must start at A" + str(FIRST_ROW - 1))
        labels = ROWS + (SUBTOTAL, OTHER, TOTAL)
        for offset, label in enumerate(labels):
            sheet.expect("A" + str(FIRST_ROW + offset), label)
        return sheet, labels
    except IeaRefused as exc:
        raise DemandRefused(exc.place, exc.rule) from None


def _record(sheet, label, row, keys):
    try:
        values = {key: sheet.number(column, row) for key, column in keys.items()}
    except IeaRefused as exc:
        raise DemandRefused(exc.place, exc.rule) from None
    columns = {scenario: {str(year): values[scenario + "-" + str(year)] for year in metals_iea.FORECAST_YEARS}
               for scenario, _, _ in metals_iea.SCENARIOS}
    return {"label": label, "row": row, "base": values["2025"], "columns": columns}


def read(demand):
    """The copper demand figures of the module docstring, from the cells of sheet 1. Raises DemandRefused."""
    sheet, labels = _layout(demand)
    keys = metals_iea._demand_keys()
    records = [_record(sheet, label, FIRST_ROW + offset, keys) for offset, label in enumerate(labels)]
    uses = records[:len(ROWS)] + [records[len(ROWS) + 1]]
    subtotal, total = records[len(ROWS)], records[-1]
    years = [str(year) for year in metals_iea.FORECAST_YEARS]
    scenarios = [key for key, _, _ in metals_iea.SCENARIOS]
    base_total = _fraction(total["base"])
    if base_total <= 0:
        _refuse("B" + str(total["row"]), "the 2025 total must be positive")

    def value(record, scenario, year):
        return _fraction(record["columns"][scenario][year])

    shares = {item["label"]: _tenth(_fraction(item["base"]) / base_total * 100) for item in uses}
    columns = {}
    for scenario in scenarios:
        columns[scenario] = {}
        for year in years:
            cell_total = value(total, scenario, year)
            rise = cell_total - base_total
            excess = sum((value(item, scenario, year) for item in uses), Fraction(0)) - cell_total
            entry = {"rise": _plain(rise), "factor": None, "parts": None,
                     "falls": [item["label"] for item in uses if value(item, scenario, year) < _fraction(item["base"])],
                     "excess": _tenth(excess) if excess != 0 else "0.0"}
            if rise > 0:
                entry["factor"] = _tenth((base_total + rise) / rise)
                entry["parts"] = {item["label"]: _tenth((value(item, scenario, year) - _fraction(item["base"])) / rise * 100)
                                  for item in uses}
            columns[scenario][year] = entry
    # Only 2025 is exact: the workbook's printed forecast figures are each rounded, so they differ by 1 kt.
    adds_up = _fraction(subtotal["base"]) + _fraction(uses[-1]["base"]) == base_total
    base_excess = sum((_fraction(item["base"]) for item in uses), Fraction(0)) - base_total
    ranges, arrows = {}, {}
    for item in uses:
        ranges[item["label"]] = {}
        for year in years:
            ordered = sorted(scenarios, key=lambda scenario: value(item, scenario, year))
            low, high = ordered[0], ordered[-1]
            ranges[item["label"]][year] = {"low": [low, item["columns"][low][year]],
                                           "high": [high, item["columns"][high][year]]}
        base = _fraction(item["base"])
        every = [value(item, scenario, year) for scenario in scenarios for year in years]
        arrows[item["label"]] = "up" if all(x > base for x in every) else \
            "down" if all(x < base for x in every) else "mixed"

    def by_share(items):
        return [item["label"] for item in sorted(items, key=lambda item: -_fraction(item["base"]))]
    rise = value(total, "steps", "2030") - base_total

    def main_exact(item):
        if item["label"] in (LEAD, OTHER) or _fraction(item["base"]) / base_total * 100 >= MAIN_SHARE:
            return True
        return rise > 0 and (value(item, "steps", "2030") - _fraction(item["base"])) / rise * 100 >= MAIN_PART
    main_items = [item for item in uses if main_exact(item)]
    order_rest = by_share([item for item in main_items if item["label"] not in (LEAD, OTHER)])
    return {"mineral": "copper", "unit": "kt", "base_year": "2025",
            "rows": uses, "subtotal": subtotal, "total": total,
            "shares": shares, "columns": columns, "base_excess": _tenth(base_excess) if base_excess != 0 else "0.0",
            "range": ranges, "arrows": arrows,
            "order": [LEAD, OTHER] + order_rest,
            "smaller": by_share([item for item in uses if item not in main_items]),
            "checks": {"seven_rows": True, "adds_up": adds_up}}
