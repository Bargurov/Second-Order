"""Synthetic fixtures for the seasonal comparison tests.

Every value in this module is SYNTHETIC: invented names, invented series, invented numbers. The prior years 2036-2040 are
copied as literals; this year is `tests.balance_fakes.SYNTHETIC_TABLE`. Values are decimal text, never floats.
"""

import copy
from datetime import date, timedelta

from second_order.fuels_weekly_range import reference_weeks
from tests.balance_fakes import SYNTHETIC_TABLE, widget_definition

PERIOD = date(2041, 12, 6)

# year: seven weeks from t-3 to t+3, each (week, production, imports, exports, supplied, stock_change).
PRIOR_ROWS = {
    2036: [
        ('2036-11-14', '4790', '147', '1147', '4057', '-1872'),
        ('2036-11-21', '4897', '121', '990', '3879', '1042'),
        ('2036-11-28', '4882', '131', '1046', '3860', '753'),
        ('2036-12-05', '4958', '187', '1034', '3912', '1395'),
        ('2036-12-12', '4846', '139', '1098', '3990', '-722'),
        ('2036-12-19', '4918', '191', '1125', '3844', '978'),
        ('2036-12-26', '4914', '114', '1031', '3811', '1302'),
    ],
    2037: [
        ('2037-11-13', '4916', '155', '1077', '3888', '746'),
        ('2037-11-20', '4977', '205', '1029', '3929', '1568'),
        ('2037-11-27', '4951', '115', '1034', '4068', '-257'),
        ('2037-12-04', '4811', '132', '1121', '4301', '-3356'),
        ('2037-12-11', '4955', '115', '1135', '3771', '1147'),
        ('2037-12-18', '4782', '197', '1003', '3758', '1524'),
        ('2037-12-25', '4859', '103', '992', '3588', '2674'),
    ],
    2038: [
        ('2038-11-12', '4847', '154', '1073', '4041', '-786'),
        ('2038-11-19', '4897', '114', '988', '4077', '-376'),
        ('2038-11-26', '5002', '205', '1173', '4007', '192'),
        ('2038-12-03', '5027', '96', '968', '4054', '707'),
        ('2038-12-10', '4960', '107', '1100', '3635', '2323'),
        ('2038-12-17', '4808', '164', '1098', '4041', '-1168'),
        ('2038-12-24', '4973', '201', '1049', '3895', '1605'),
    ],
    2039: [
        ('2039-11-18', '4946', '191', '987', '4090', '423'),
        ('2039-11-25', '4998', '133', '1145', '4178', '-1346'),
        ('2039-12-02', '4920', '129', '999', '3918', '929'),
        ('2039-12-09', '4889', '211', '1187', '3868', '320'),
        ('2039-12-16', '4934', '162', '1110', '3742', '1708'),
        ('2039-12-23', '4880', '116', '1011', '3575', '2873'),
        ('2039-12-30', '4818', '200', '1181', '3948', '-781'),
    ],
    2040: [
        ('2040-11-16', '4814', '123', '1103', '3870', '-250'),
        ('2040-11-23', '4904', '178', '1089', '4142', '-1045'),
        ('2040-11-30', '4901', '157', '1048', '3822', '1321'),
        ('2040-12-07', '4934', '148', '1092', '4127', '-960'),
        ('2040-12-14', '4836', '127', '997', '3921', '318'),
        ('2040-12-21', '4925', '122', '1110', '3820', '816'),
        ('2040-12-28', '4954', '142', '1120', '3881', '668'),
    ],
}

# The stock level at t of each prior year.
PRIOR_LEVEL_AT_T = {2036: 126540, 2037: 119880, 2038: 131205, 2039: 122310, 2040: 128774}

CONTEXT = {"utilization": {"2041-12-06": "91.8", "2036-12-05": "92.6", "2037-12-04": "90.4",
                           "2038-12-03": "93.1", "2039-12-09": "91.2", "2040-12-07": "92.0"}}

REFUSED = ("probability", "probable", "likely", "likelihood", "chance", "odds", "confidence", "confident", "certain",
           "explains", "accounts for the cause", "because", "driven by", "due to", "cause", "driver")


def _prior_table(year: int) -> dict:
    rows = PRIOR_ROWS[year]
    levels = [0] * len(rows)
    levels[3] = PRIOR_LEVEL_AT_T[year]
    for i in range(2, -1, -1):
        levels[i] = levels[i + 1] - int(rows[i + 1][5])
    for i in range(4, len(rows)):
        levels[i] = levels[i - 1] + int(rows[i][5])
    table = {"stocks": {}, "production": {}, "imports": {}, "exports": {}, "supplied": {}}
    first = date.fromisoformat(rows[0][0])
    table["stocks"][(first - timedelta(days=7)).isoformat()] = str(levels[0] - int(rows[0][5]))
    for (week, production, imports, exports, supplied, _), level in zip(rows, levels):
        table["stocks"][week] = str(level)
        table["production"][week] = production
        table["imports"][week] = imports
        table["exports"][week] = exports
        table["supplied"][week] = supplied
    return table


def example_table() -> dict:
    """This year and the five prior years in one table, a fresh copy each call."""
    table = copy.deepcopy(SYNTHETIC_TABLE)
    for year in PRIOR_ROWS:
        for role, values in _prior_table(year).items():
            table[role].update(values)
    return table


def example_context() -> dict:
    return copy.deepcopy(CONTEXT)


def fuels_references(weeks) -> dict:
    """The reference weeks of each week, as the stage 2 range matches them."""
    return {week: reference_weeks(week) for week in weeks}


def flat_table(first: date, last: date) -> dict:
    """Every Friday from first - 7 to last, with a balance that closes exactly and so has no deviation."""
    table = {"stocks": {}, "production": {}, "imports": {}, "exports": {}, "supplied": {}}
    day = first - timedelta(days=7)
    level = 100000
    while day <= last:
        key = day.isoformat()
        table["stocks"][key] = str(level)
        if day >= first:
            table["production"][key] = "5000"
            table["imports"][key] = "100"
            table["exports"][key] = "1000"
            table["supplied"][key] = "4099"
        level += 7
        day += timedelta(days=7)
    return table


def with_window(definition: dict, id: str, roles: list, first: date, last: date) -> dict:
    """A deep copy of the definition with one more not-comparable window."""
    copied = copy.deepcopy(definition)
    copied["not_comparable"].append({
        "id": id, "roles": list(roles), "source_words": "A synthetic change of method.",
        "reading": "Synthetic values inside the window are not comparable.", "first_period": first.isoformat(),
        "last_period": last.isoformat(), "source": {"document": "synthetic-doc", "locator": "synthetic locator"}})
    return copied


def strings(value):
    """Every dict key and every string value, recursively."""
    if isinstance(value, dict):
        for key, item in value.items():
            if isinstance(key, str):
                yield key
            yield from strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from strings(item)
    elif isinstance(value, str):
        yield value


def _nearest_sunday(year: int, month: int, day: int) -> date:
    target = date(year, month, day)
    return next(d for d in (target + timedelta(days=shift) for shift in (0, -1, 1, -2, 2, -3, 3)) if d.weekday() == 6)


def widget_world() -> tuple:
    """(definition, table, period, references): a weekly Sunday balance with a flat norm and one different week t."""
    definition = widget_definition(weekly=True)
    period = date(2041, 12, 8)
    this_year = [period + timedelta(days=7 * step) for step in range(-3, 4)]
    references = {}
    for week in this_year:
        references[week] = [{"year": week.year - lag, "week": _nearest_sunday(week.year - lag, week.month,
                                                                              week.day).isoformat()}
                            for lag in range(1, 6)]
    years = [this_year] + [[date.fromisoformat(references[week][lag]["week"]) for week in this_year]
                           for lag in range(5)]
    table = {"inventory": {}, "output": {}, "shipments": {}, "balancing": {}}
    for weeks in years:
        level = 5000
        table["inventory"][(weeks[0] - timedelta(days=7)).isoformat()] = "500.0"
        for week in weeks:
            here = week == period
            level += 301 if here else 231
            table["inventory"][week.isoformat()] = f"{level // 10}.{level % 10}"
            table["output"][week.isoformat()] = "13.0" if here else "12.0"
            table["shipments"][week.isoformat()] = "9.1"
            table["balancing"][week.isoformat()] = "0.4"
    return definition, table, period, references
