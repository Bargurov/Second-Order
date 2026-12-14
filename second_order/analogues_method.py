"""The strict reader of the analogues method file (historical-analogues-0.1).

content/analogues/method-wdistus1-0.1.json holds every parameter of the analogue engine. A draft file may be edited;
a frozen file must carry the calibration its bands came from, and its bands must follow the band rule. A refusal names
the field, never a value. Nothing here fetches.
"""
from datetime import date
from fractions import Fraction
import json
from pathlib import Path
import re

from .fuels_weekly_range import YEARS_BACK

ROOT = Path(__file__).resolve().parent.parent
METHOD_FILE = ROOT / "content" / "analogues" / "method-wdistus1-0.1.json"
METHOD_VERSION = "historical-analogues-0.1"
SERIES_ID = "WDISTUS1"
MAX_FILE_BYTES = 64 * 1024
FEATURES = ("A", "C4", "C13")
BAND_RULE = ("half the population standard deviation of each feature over every week with a full state in the long "
             "history, computed from the unrounded deviation and rounded half-even to 0.25 pp only at the end, at "
             "least 0.25")
STEP = Fraction(1, 4)
TOP_FIELDS = {"method_version", "series_id", "status", "frozen_on", "norm_years", "season_days", "bands_pp",
              "band_rule", "calibration", "horizons", "path_before", "path_after", "run_gap_weeks",
              "separation_weeks", "pool_minimum", "set_minimum", "sensitivity", "cross_check", "breaks"}
CALIBRATION_FIELDS = {"long_id", "through_week", "weeks_with_state", "sd_pp"}
CROSS_FIELDS = {"distance_cap", "distance_k", "path_weeks", "path_cap_pp"}
BREAK_FIELDS = {"date", "source", "note"}
NUMBER = re.compile(r"\d{1,6}\.\d\d")
SD_TEXT = re.compile(r"[0-9]+\.[0-9]{12}")


class AnaloguesRefused(ValueError):
    """A method file that cannot be served: status 503 when it is missing, 500 when it is invalid."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status


def _bad(where: str, rule: str) -> AnaloguesRefused:
    return AnaloguesRefused(500, f"method file, {where}: {rule}")


def _check(ok: bool, where: str, rule: str) -> None:
    if not ok:
        raise _bad(where, rule)


def _fields(value: object, names: set, where: str) -> dict:
    _check(isinstance(value, dict), where, "expected an object")
    if set(value) != names:
        missing = sorted(names - set(value))
        unknown = sorted(str(key) for key in set(value) - names)
        parts = ([f"missing field {', '.join(missing)}"] if missing else []) + \
                ([f"unknown field {', '.join(unknown)}"] if unknown else [])
        raise _bad(where, "expected exactly the listed fields: " + "; ".join(parts))
    return value


def _int(value: object, where: str, low: int = 1, high: int = 10_000) -> int:
    _check(isinstance(value, int) and not isinstance(value, bool) and low <= value <= high, where,
           "expected a whole number in range")
    return value


def _number(value: object, where: str) -> Fraction:
    """A decimal text with two places, as a Fraction."""
    _check(isinstance(value, str) and NUMBER.fullmatch(value) is not None, where, "expected a decimal with two places")
    return Fraction(value)


def _sd(value: object, where: str) -> Fraction:
    """A deviation as written by the calibration: decimal text with exactly twelve places."""
    _check(isinstance(value, str) and SD_TEXT.fullmatch(value) is not None, where,
           "expected a decimal with twelve places")
    return Fraction(value)


def _day(value: object, where: str) -> date:
    _check(isinstance(value, str) and re.fullmatch(r"\d{4}-\d\d-\d\d", value) is not None, where,
           "expected a date as YYYY-MM-DD")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise _bad(where, "expected a real date") from None


def _text(value: object, where: str) -> str:
    _check(isinstance(value, str) and 0 < len(value) <= 400, where, "expected non-empty text of limited length")
    return value


def band_of(sd: float | Fraction) -> Fraction:
    """Half the deviation, rounded half-even to a multiple of 0.25 pp, never below 0.25. The one rounding step: its
    input is the unrounded deviation (a Fraction of the float, never of a rounded text)."""
    steps = round(Fraction(sd) / 2 / STEP)  # round() on a Fraction is half-even
    return max(STEP, steps * STEP)


def _strict_json(text: str) -> object:
    def refuse_constant(_name: str):
        raise ValueError("constant")

    def no_duplicates(pairs: list) -> dict:
        keys = [key for key, _ in pairs]
        if len(set(keys)) != len(keys):
            raise ValueError("duplicate")
        return dict(pairs)

    try:
        return json.loads(text, parse_constant=refuse_constant, object_pairs_hook=no_duplicates)
    except ValueError:
        raise _bad("file", "expected strict JSON") from None


def check_method(raw: object) -> dict:
    """The parsed method, if it is exactly the committed shape; otherwise AnaloguesRefused(500) naming the field."""
    record = _fields(raw, TOP_FIELDS, "file")
    _check(record["method_version"] == METHOD_VERSION, "method_version", "expected the supported version")
    _check(record["series_id"] == SERIES_ID, "series_id", "expected the series this method is for")
    status = record["status"]
    _check(status in ("draft", "frozen"), "status", "expected draft or frozen")
    frozen_on = record["frozen_on"]
    _check((frozen_on is None) == (status == "draft"), "frozen_on", "expected a date exactly when frozen")
    out = {"method_version": record["method_version"], "series_id": record["series_id"], "status": status,
           "frozen_on": None if frozen_on is None else _day(frozen_on, "frozen_on")}
    out["norm_years"] = _int(record["norm_years"], "norm_years")
    _check(out["norm_years"] == YEARS_BACK, "norm_years", "expected the project's five reference years")
    out["season_days"] = _int(record["season_days"], "season_days", high=183)
    bands = _fields(record["bands_pp"], set(FEATURES), "bands_pp")
    out["bands_pp"] = {name: _number(bands[name], f"bands_pp.{name}") for name in FEATURES}
    _check(all(band >= STEP for band in out["bands_pp"].values()), "bands_pp", "expected each band at least 0.25")
    _check(record["band_rule"] == BAND_RULE, "band_rule", "expected the fixed band rule")
    out["band_rule"] = BAND_RULE
    out["calibration"] = _calibration(record["calibration"])
    _check((out["calibration"] is None) == (status == "draft"), "calibration",
           "expected a calibration exactly when frozen")
    horizons = record["horizons"]
    _check(isinstance(horizons, list) and 0 < len(horizons) <= 12, "horizons", "expected a short list")
    out["horizons"] = [_int(item, "horizons", high=520) for item in horizons]
    _check(out["horizons"] == sorted(set(out["horizons"])), "horizons", "expected increasing weeks")
    for name in ("path_before", "path_after", "run_gap_weeks", "separation_weeks", "pool_minimum", "set_minimum"):
        out[name] = _int(record[name], name, high=520)
    sensitivity = record["sensitivity"]
    _check(isinstance(sensitivity, list) and len(sensitivity) == 2, "sensitivity", "expected two factors")
    out["sensitivity"] = [_number(item, "sensitivity") for item in sensitivity]
    cross = _fields(record["cross_check"], CROSS_FIELDS, "cross_check")
    out["cross_check"] = {"distance_cap": _number(cross["distance_cap"], "cross_check.distance_cap"),
                          "distance_k": _int(cross["distance_k"], "cross_check.distance_k", high=100),
                          "path_weeks": _int(cross["path_weeks"], "cross_check.path_weeks", high=520),
                          "path_cap_pp": _number(cross["path_cap_pp"], "cross_check.path_cap_pp")}
    breaks = record["breaks"]
    _check(isinstance(breaks, list) and len(breaks) <= 50, "breaks", "expected a short list")
    out["breaks"] = []
    for number, item in enumerate(breaks):
        where = f"breaks[{number}]"
        _fields(item, BREAK_FIELDS, where)
        out["breaks"].append({"date": _day(item["date"], f"{where}.date"), "source": _text(item["source"], f"{where}.source"),
                              "note": _text(item["note"], f"{where}.note")})
    if status == "frozen":
        for name in FEATURES:
            _check(out["bands_pp"][name] == band_of(out["calibration"]["sd_pp"][name]), "bands_pp",
                   "the frozen bands do not follow the band rule")
    return out


def _calibration(value: object) -> dict | None:
    if value is None:
        return None
    record = _fields(value, CALIBRATION_FIELDS, "calibration")
    sd = _fields(record["sd_pp"], set(FEATURES), "calibration.sd_pp")
    return {"long_id": _text(record["long_id"], "calibration.long_id"),
            "through_week": _day(record["through_week"], "calibration.through_week"),
            "weeks_with_state": _int(record["weeks_with_state"], "calibration.weeks_with_state", high=100_000),
            "sd_pp": {name: _sd(sd[name], f"calibration.sd_pp.{name}") for name in FEATURES}}


def load_method(path: Path = METHOD_FILE) -> dict:
    """The checked, parsed method. A missing file is a 503."""
    path = Path(path)
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            raise _bad("file", "the file is larger than the limit")
        text = path.read_bytes().decode("utf-8")
    except FileNotFoundError:
        raise AnaloguesRefused(503, "method file: it is not on this machine") from None
    except (OSError, UnicodeDecodeError):
        raise _bad("file", "the file cannot be read") from None
    return check_method(_strict_json(text))
