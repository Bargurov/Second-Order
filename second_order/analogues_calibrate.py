"""Calibration of the analogue bands (design sections 5.4, 5.8, 12): each tolerance band is half the spread of the
real features, set once and then frozen. Each band is half the population deviation, computed from the unrounded
deviation (the exact Fraction of the float) and rounded half-even to 0.25 pp only at the end; the deviation is
written to twelve decimals for reproduction and never feeds the band. Reads feature values only; no horizon value is read or computed, and neither
the report nor the matcher is imported here. Pure except for `write_method`, which writes one file."""
from datetime import date
from decimal import Decimal, ROUND_HALF_EVEN
from fractions import Fraction
import json
import os
from pathlib import Path
import statistics

from .analogues_method import FEATURES, METHOD_FILE, AnaloguesRefused, band_of, check_method, load_method
from .analogues_state import break_problem, gap_table, state_at

__all__ = ["band_of", "bands_of", "spread", "frozen", "write_method", "REFUSED_FROZEN"]
REFUSED_FROZEN = "a frozen method is never rewritten; a new version is a new file"


def spread(values: dict, method: dict) -> dict:
    """Population standard deviation (pp, float) of A, C4, C13 over every week with a full state that spans no break."""
    table = gap_table(values)
    found = {name: [] for name in FEATURES}
    for week in sorted(table):
        state = state_at(table, week)
        if state["problem"] is not None or break_problem(week, method) is not None:
            continue
        for name in FEATURES:
            found[name].append(float(state[name]))
    count = len(found["A"])
    if count < 2:
        raise AnaloguesRefused(500, "calibration: fewer than two weeks have a full state")
    return {"weeks_with_state": count, "through_week": max(values),
            "sd_pp": {name: statistics.pstdev(found[name]) for name in FEATURES}}


def _text(sd: float) -> str:
    """The deviation as the method file writes it: twelve places, half-even, from the unrounded float."""
    return f"{Decimal(sd).quantize(Decimal('0.000000000001'), ROUND_HALF_EVEN):f}"


def _fixed(value: Fraction) -> str:
    return f"{Decimal(value.numerator) / Decimal(value.denominator):.2f}"


def bands_of(found: dict) -> dict:
    """{"sd_pp": twelve-place text, "bands_pp": two-place text} per feature. The bands come from the UNROUNDED
    deviations; the preview and the frozen file both come from here. Refused when the written text would give another
    band than the float, so the reader's check on the text always holds."""
    texts, bands = {}, {}
    for name in FEATURES:
        sd = Fraction(found["sd_pp"][name])
        texts[name] = _text(found["sd_pp"][name])
        bands[name] = band_of(sd)
        if band_of(Fraction(texts[name])) != bands[name]:
            raise AnaloguesRefused(500, f"calibration: {name} lies within the recorded precision of a band boundary; "
                                        "the rule cannot be applied unambiguously")
    return {"sd_pp": texts, "bands_pp": {name: _fixed(bands[name]) for name in FEATURES}}


def frozen(draft: dict, long_id: str, found: dict, today: date) -> dict:
    """The draft (raw JSON object) with status, frozen_on, bands_pp and calibration set; key order and the rest kept."""
    written = bands_of(found)
    texts, bands = written["sd_pp"], written["bands_pp"]
    out = dict(draft)
    out["status"] = "frozen"
    out["frozen_on"] = today.isoformat()
    out["bands_pp"] = bands
    out["calibration"] = {"long_id": long_id, "through_week": found["through_week"].isoformat(),
                          "weeks_with_state": found["weeks_with_state"], "sd_pp": texts}
    return out


def write_method(path: Path, record: dict) -> None:
    """Checked, then a temporary file renamed over `path`: UTF-8, LF, one final newline."""
    check_method(json.loads(json.dumps(record)))
    text = json.dumps(record, indent=2, ensure_ascii=False) + "\n"
    path = Path(path)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes(text.encode("utf-8"))
    os.replace(temporary, path)
