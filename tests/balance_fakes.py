"""Synthetic fixtures for the balance definition checker and the balance engine.

Every value in this module is SYNTHETIC: invented names, invented series, invented numbers, dated 2041 or later. Nothing
here comes from a publisher, and values are decimal text, never floats.
"""

SOURCE = {"document": "synthetic-doc", "locator": "synthetic locator"}


def _source() -> dict:
    return dict(SOURCE)


def widget_definition(weekly: bool = False) -> dict:
    """A fresh, valid synthetic definition each call; `weekly` gives a 7-day period ending on a Sunday."""
    first, last = ("2041-01-06", "2041-01-27") if weekly else ("2041-01-01", "2041-01-31")
    return {
        "definition_version": "balance-definition-0.1",
        "id": "synthetic-widget",
        "title": "Synthetic widget balance",
        "commodity": "synthetic widget",
        "geography": "Syntheticland",
        "publisher": "Synthetic Publisher",
        "prepared_on": "2041-02-01",
        "period": {"length_days": 7 if weekly else 10, "end_weekday": "Sunday" if weekly else None,
                   "boundary": "A synthetic period closes at the end of its last day.", "source": _source()},
        "units": {"stock": "t", "flow": "t_per_day", "relation": "A flow is a tonne count per day of the period.",
                  "source": _source()},
        "identity": {"statement": "The stock change equals the period length times the signed terms.",
                     "source": _source()},
        "stock": {"role": "inventory", "series": "SYN-INV", "label": "Synthetic inventory", "class": "measured",
                  "method": "A synthetic survey.", "published_places": 1, "coverage": "All synthetic sites.",
                  "exclusions": [], "source": _source()},
        "terms": [
            {"role": "output", "series": "SYN-OUT", "label": "Synthetic output", "sign": 1, "class": "measured",
             "method": "A synthetic survey.", "published_places": 1, "source": _source()},
            {"role": "shipments", "series": "SYN-SHP", "label": "Synthetic shipments", "sign": -1,
             "class": "residual", "method": "Whatever remains.", "published_places": 1, "source": _source()},
            {"role": "balancing", "series": "SYN-BAL", "label": "Synthetic balancing item", "sign": 1,
             "class": "adjustment", "method": "A synthetic adjustment.", "published_places": 1,
             "source": _source()},
        ],
        "residual_role": "shipments",
        "context": [
            {"role": "rate", "series": "SYN-RATE", "label": "Synthetic rate", "unit": "percent",
             "published_places": 1, "note": "A synthetic context series.", "source": _source()},
        ],
        "missing": [],
        "not_comparable": [
            {"id": "synthetic-window", "roles": ["shipments"], "source_words": "A synthetic change of method.",
             "reading": "Shipments before and after are not comparable.", "first_period": first,
             "last_period": last, "source": _source()},
        ],
        "documents": [
            {"id": "synthetic-doc", "title": "Synthetic document", "publisher": "Synthetic Publisher",
             "url": "https://example.invalid/synthetic-widget", "read_on": "2041-01-15"},
        ],
    }


WIDGET_TABLE = {"inventory": {"2041-11-30": "500.0", "2041-12-10": "532.5"},
                "output": {"2041-12-10": "12.0"},
                "shipments": {"2041-12-10": "9.1"},
                "balancing": {"2041-12-10": "0.4"}}

_WEEKS = ("2041-11-15", "2041-11-22", "2041-11-29", "2041-12-06", "2041-12-13", "2041-12-20", "2041-12-27")
_STOCKS = {"2041-11-08": "120686", "2041-11-15": "120845", "2041-11-22": "118896", "2041-11-29": "118412",
           "2041-12-06": "114166", "2041-12-13": "116379", "2041-12-20": "116370", "2041-12-27": "118932"}
_PRODUCTION = ("4931", "4905", "4880", "4862", "4886", "4878", "4909")
_IMPORTS = ("141", "96", "158", "104", "140", "153", "177")
_EXPORTS = ("1102", "1188", "1236", "1317", "1328", "1284", "1195")
_SUPPLIED = ("3947", "4092", "3871", "4256", "3382", "3748", "3525")

SYNTHETIC_TABLE = {"stocks": dict(_STOCKS),
                   "production": dict(zip(_WEEKS, _PRODUCTION)),
                   "imports": dict(zip(_WEEKS, _IMPORTS)),
                   "exports": dict(zip(_WEEKS, _EXPORTS)),
                   "supplied": dict(zip(_WEEKS, _SUPPLIED))}

EXPECTED_CLOSURE = {"2041-11-15": -2, "2041-11-22": 4, "2041-11-29": -1, "2041-12-06": 3, "2041-12-13": 1,
                    "2041-12-20": -2, "2041-12-27": 0}


def synthetic_week(period: str, previous: str) -> dict:
    """One synthetic week that closes exactly: 7 x (5000 + 100 - 1000 - 4099) = 7."""
    return {"stocks": {previous: "100000", period: "100007"}, "production": {period: "5000"},
            "imports": {period: "100"}, "exports": {period: "1000"}, "supplied": {period: "4099"}}
