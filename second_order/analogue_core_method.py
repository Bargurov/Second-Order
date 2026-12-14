"""The core method file (analogue-method-1.0) and its strict reader.

A method file says what the period-neutral analogue core needs to decide a report: the state definition it reads, the
matched features, the match rules, what is followed afterwards and, once frozen, the bands and the calibration they came
from. Series, derived quantities, norms and operators belong to the state definition, not to this file. The reader
refuses any file that is not exactly the committed shape; a refusal names the field, never a value, and carries status
500 because a method file that breaks its schema is an invalid file.
"""
from datetime import date
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re

from second_order.analogue_core_contract import CoreRefused

SCHEMA = "analogue-method-1.0"
ENGINE_MAJOR = "analogue-core-1"
TOP = {"schema", "method_id", "method_version", "status", "frozen_on", "tier", "engine", "domain", "title",
       "synthetic", "state_definition", "breaks_file", "features", "primary", "match", "followed", "bands",
       "calibration", "not_compared", "words"}
STATE_DEFINITION = {"id", "version", "sha256"}
BREAKS_FILE = {"path", "sha256"}
FEATURE = {"id", "words", "unit", "band_step"}
MATCH = {"season_window", "eligibility", "run_gap", "separation", "pool_minimum", "set_minimum", "set_pool_minimum",
         "coverage_scope", "sensitivity", "pool_from", "regimes", "cross_check"}
CROSS_CHECK = {"distance_cap", "distance_k", "path_feature", "path_periods", "path_cap"}
FOLLOWED = {"horizons", "features", "series", "path_before", "path_after", "outcome_window", "summarised_horizons",
            "season_benchmark"}
CALIBRATION = {"rule", "method_id", "data_id", "through", "states", "sd"}
COVERAGE_SCOPES = ("target", "every_season")  # every_season: the limiting calendar season caps the whole method
ELIGIBILITY = ("available", "periods")  # periods: the legacy WDISTUS1 rule, kept for numerical parity only
TIERS = ("descriptive",)  # formal evaluation and prospective records are other schemas, refused here
BAND_RULE = "half_population_sd"
NUMBER = re.compile(r"\d{1,6}\.\d\d")
SD_TEXT = re.compile(r"[0-9]+\.[0-9]{12}")
DAY = re.compile(r"\d{4}-\d\d-\d\d")
HEX = re.compile(r"[0-9a-f]{64}")
SLUG = re.compile(r"[a-z0-9-]{3,80}")


class MethodRefused(CoreRefused):
    """A method file the core will not use; the message names the field."""

    def __init__(self, message: str, status: int = 500):
        super().__init__(message, status)


def _need(ok: bool, where: str, rule: str) -> None:
    if not ok:
        raise MethodRefused(f"method file, {where}: {rule}")


def _fields(value, names: set, where: str) -> dict:
    _need(isinstance(value, dict), where, "expected an object")
    missing, unknown = sorted(names - set(value)), sorted(set(value) - names)
    _need(not missing and not unknown, where, "expected exactly the listed fields" +
          (f"; missing {', '.join(missing)}" if missing else "") +
          (f"; unknown {', '.join(unknown)}" if unknown else ""))
    return value


def _text(value, where: str) -> str:
    _need(isinstance(value, str) and value != "", where, "expected text")
    return value


def _int(value, where: str, low: int = 1, high: int = 10_000) -> int:
    _need(isinstance(value, int) and not isinstance(value, bool) and low <= value <= high, where,
          "expected a whole number in range")
    return value


def _decimal(value, where: str) -> Fraction:
    _need(isinstance(value, str) and NUMBER.fullmatch(value) is not None, where, "expected a decimal with two places")
    return Fraction(value)


def _day(value, where: str) -> date:
    _need(isinstance(value, str) and DAY.fullmatch(value) is not None, where, "expected YYYY-MM-DD")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise MethodRefused(f"method file, {where}: expected a real date") from None


def _hex(value, where: str) -> str:
    _need(isinstance(value, str) and HEX.fullmatch(value) is not None, where, "expected 64 lower-case hex characters")
    return value


def _ids(value, where: str) -> list:
    _need(isinstance(value, list) and all(isinstance(v, str) and v for v in value) and len(set(value)) == len(value),
          where, "expected a list of distinct ids")
    return list(value)


def canonical_sha256(record: dict) -> str:
    """The SHA-256 of the canonical JSON (sorted keys, no whitespace, UTF-8): a method's identity in every report."""
    text = json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def band_of(sd, step: Fraction) -> Fraction:
    """Half the deviation, rounded half-even to a multiple of `step`, never below one step. One rounding, at the end."""
    return max(step, round(Fraction(sd) / 2 / step) * step)


def _match(m, matched: list) -> dict:
    match = _fields(m, MATCH, "match")
    window = match["season_window"]
    out = {"season_window": None if window is None else _int(window, "match.season_window", low=0, high=183)}
    _need(match["eligibility"] in ELIGIBILITY, "match.eligibility", "expected available or periods")
    out["eligibility"] = match["eligibility"]
    for name, high in (("run_gap", 600), ("separation", 600), ("pool_minimum", 1000), ("set_minimum", 1000),
                       ("set_pool_minimum", 1000)):
        out[name] = _int(match[name], f"match.{name}", high=high)
    _need(out["pool_minimum"] >= out["set_minimum"], "match.pool_minimum", "expected at least the set minimum")
    _need(out["set_pool_minimum"] >= out["pool_minimum"], "match.set_pool_minimum",
          "expected at least the pool minimum")
    _need(match["coverage_scope"] in COVERAGE_SCOPES, "match.coverage_scope", "expected target or every_season")
    _need(match["coverage_scope"] == "target" or out["season_window"] is not None, "match.coverage_scope",
          "every_season needs a season window")
    out["coverage_scope"] = match["coverage_scope"]
    _need(isinstance(match["sensitivity"], list), "match.sensitivity", "expected a list")
    out["sensitivity"] = [_decimal(f, "match.sensitivity") for f in match["sensitivity"]]
    _need(isinstance(match["regimes"], list), "match.regimes", "expected a list of dates")
    regimes = [_day(d, "match.regimes") for d in match["regimes"]]
    _need(len(set(regimes)) == len(regimes), "match.regimes", "expected distinct dates")
    out["regimes"] = regimes
    pool_from = None if match["pool_from"] is None else _day(match["pool_from"], "match.pool_from")
    # pool_from scopes the calibration and the pool to one declared regime. It is set before calibration, like every
    # other parameter, and must be one of the declared regimes.
    _need(pool_from is None or pool_from in regimes, "match.pool_from", "expected one of the declared regimes")
    out["pool_from"] = pool_from
    cross = _fields(match["cross_check"], CROSS_CHECK, "match.cross_check")
    _need(cross["path_feature"] in matched, "match.cross_check.path_feature", "expected a matched feature")
    out["cross_check"] = {"distance_cap": _decimal(cross["distance_cap"], "match.cross_check.distance_cap"),
                          "distance_k": _int(cross["distance_k"], "match.cross_check.distance_k", high=100),
                          "path_feature": cross["path_feature"],
                          "path_periods": _int(cross["path_periods"], "match.cross_check.path_periods", high=600),
                          "path_cap": _decimal(cross["path_cap"], "match.cross_check.path_cap")}
    return out


def _followed(f) -> dict:
    followed = _fields(f, FOLLOWED, "followed")
    _need(isinstance(followed["horizons"], list), "followed.horizons", "expected increasing periods")
    horizons = [_int(h, "followed.horizons", high=600) for h in followed["horizons"]]
    _need(horizons and horizons == sorted(set(horizons)), "followed.horizons", "expected increasing periods")
    # The outcome window: the periods, relative to a representative c, whose change the outcomes measure, declared by
    # the method (a level followed from c to c+h measures (c, c+h]: first 1, last h; a 12-month rate at c+h measures
    # c+h-11..c+h). Two kept representatives at least `separation` apart never share an outcome period.
    window = followed["outcome_window"]
    _need(isinstance(window, dict) and set(window) == {"first", "last"} and all(
        isinstance(window[k], int) and not isinstance(window[k], bool) for k in window), "followed.outcome_window",
        "expected {first, last} as whole periods relative to the representative")
    _need(window["first"] <= 1 and window["last"] >= horizons[-1], "followed.outcome_window",
          "expected to cover every horizon's period")
    summarised = followed["summarised_horizons"]
    _need(isinstance(summarised, list) and summarised and all(
        isinstance(h, int) and not isinstance(h, bool) and h in horizons for h in summarised) and
        summarised == sorted(set(summarised)), "followed.summarised_horizons",
        "expected a non-empty, increasing subset of the horizons")
    _need(isinstance(followed["season_benchmark"], bool), "followed.season_benchmark", "expected true or false")
    return {"horizons": horizons, "features": _ids(followed["features"], "followed.features"),
            "series": _ids(followed["series"], "followed.series"),
            "path_before": _int(followed["path_before"], "followed.path_before", high=600),
            "path_after": _int(followed["path_after"], "followed.path_after", high=600),
            "outcome_window": dict(window), "summarised_horizons": list(summarised),
            "season_benchmark": followed["season_benchmark"]}


def _frozen(m: dict, matched: list, steps: dict) -> tuple:
    bands = _fields(m["bands"], set(matched), "bands")
    cal = _fields(m["calibration"], CALIBRATION, "calibration")
    _need(cal["rule"] == BAND_RULE, "calibration.rule", "expected half_population_sd")
    _need(cal["method_id"] == m["method_id"], "calibration.method_id",
          "a method is calibrated on its own features; bands from another method are never reused")
    _text(cal["data_id"], "calibration.data_id")
    through = _day(cal["through"], "calibration.through")
    _int(cal["states"], "calibration.states", low=0, high=10_000_000)
    sd = _fields(cal["sd"], set(matched), "calibration.sd")
    for name in matched:
        _need(isinstance(sd[name], str) and SD_TEXT.fullmatch(sd[name]) is not None, f"calibration.sd.{name}",
              "expected a decimal with twelve places")
    out_bands = {name: _decimal(bands[name], f"bands.{name}") for name in matched}
    for name in matched:
        _need(out_bands[name] == band_of(Fraction(sd[name]), steps[name]), "bands",
              "the frozen bands do not follow the band rule")
    return out_bands, {**cal, "through": through, "sd": {name: Fraction(sd[name]) for name in matched}}


def check(raw: dict) -> dict:
    """The parsed method, if it is exactly the committed shape; otherwise MethodRefused naming the field."""
    m = _fields(raw, TOP, "file")
    _need(m["schema"] == SCHEMA, "schema", f"expected {SCHEMA}")
    _need(m["engine"] == ENGINE_MAJOR, "engine", f"this engine is {ENGINE_MAJOR}; the file names another engine major")
    _need(isinstance(m["method_id"], str) and SLUG.fullmatch(m["method_id"]) is not None, "method_id",
          "expected a lower-case slug")
    _need(m["tier"] in TIERS, "tier", "only descriptive comparisons use this schema")
    _need(m["status"] in ("draft", "frozen"), "status", "expected draft or frozen")
    _need((m["frozen_on"] is None) == (m["status"] == "draft"), "frozen_on", "expected a date exactly when frozen")
    _need(isinstance(m["synthetic"], bool), "synthetic", "expected true or false")
    _need(isinstance(m["not_compared"], list) and all(isinstance(t, str) for t in m["not_compared"]),
          "not_compared", "expected a list of text")
    _need(isinstance(m["words"], dict), "words", "expected an object")
    out = {"schema": m["schema"], "method_id": m["method_id"], "method_version": _text(m["method_version"],
                                                                                      "method_version"),
           "status": m["status"], "tier": m["tier"], "engine": m["engine"], "domain": _text(m["domain"], "domain"),
           "title": _text(m["title"], "title"), "synthetic": m["synthetic"], "not_compared": list(m["not_compared"]),
           "words": m["words"]}
    out["frozen_on"] = None if m["frozen_on"] is None else _day(m["frozen_on"], "frozen_on")
    state = _fields(m["state_definition"], STATE_DEFINITION, "state_definition")
    out["state_definition"] = {"id": _text(state["id"], "state_definition.id"),
                               "version": _text(state["version"], "state_definition.version"),
                               "sha256": _hex(state["sha256"], "state_definition.sha256")}
    breaks = m["breaks_file"]
    if breaks is not None:
        _fields(breaks, BREAKS_FILE, "breaks_file")
        breaks = {"path": _text(breaks["path"], "breaks_file.path"), "sha256": _hex(breaks["sha256"],
                                                                                   "breaks_file.sha256")}
    out["breaks_file"] = breaks

    _need(isinstance(m["features"], list) and m["features"], "features", "expected a non-empty list")
    features, steps = {}, {}
    for n, item in enumerate(m["features"]):
        where = f"features[{n}]"
        _fields(item, FEATURE, where)
        _need(isinstance(item["id"], str) and item["id"] != "" and item["id"] not in features, f"{where}.id",
              "expected a unique id")
        step = _decimal(item["band_step"], f"{where}.band_step")
        _need(step > 0, f"{where}.band_step", "expected a positive step")
        steps[item["id"]] = step
        features[item["id"]] = {"id": item["id"], "words": _text(item["words"], f"{where}.words"),
                                "unit": _text(item["unit"], f"{where}.unit"), "band_step": step}
    matched = list(features)
    out["features"], out["matched"] = features, matched
    _need(m["primary"] in matched, "primary", "the primary feature (the level reference) must be one of the features")
    out["primary"] = m["primary"]

    followed = _followed(m["followed"])
    out["match"] = _match(m["match"], matched)
    window = followed["outcome_window"]
    _need(out["match"]["separation"] >= window["last"] - window["first"] + 1, "match.separation",
          "outcome windows of kept representatives would overlap: separation must be at least the outcome window's "
          "length")
    out["followed"] = followed

    frozen = m["status"] == "frozen"
    _need((m["bands"] is None) == (not frozen), "bands", "expected bands exactly when frozen")
    _need((m["calibration"] is None) == (not frozen), "calibration", "expected a calibration exactly when frozen")
    out["bands"], out["calibration"] = _frozen(m, matched, steps) if frozen else (None, None)
    out["sha256"] = canonical_sha256(raw)
    return out


def load(path: Path) -> dict:
    """Read a method file from disk (UTF-8 JSON) and check it. An unreadable or non-JSON file is refused."""
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise MethodRefused(f"method file {Path(path).name}: cannot be read as JSON ({type(exc).__name__})") from None
    return check(raw)
