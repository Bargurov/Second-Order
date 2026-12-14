"""Feature-only calibration for the analogue core: bands from the spread of the matched features, then frozen.

Calibration reads a domain's states table and the checked method, nothing else. It takes no outcomes, and it imports no
match, robustness, report or words module, so no later value can be read while the bands are set. One rounding, at the
end, from the unrounded deviation; the deviations are kept to 12 places and the band must follow from that text too.
It never writes a file: `frozen` returns the raw method dict for the caller to store.
"""
from datetime import date
from decimal import Decimal, ROUND_HALF_EVEN
from fractions import Fraction
import statistics

from second_order.analogue_core_contract import CoreRefused, check_states
from second_order.analogue_core_method import BAND_RULE, band_of


def spread(states: dict, method: dict) -> dict:
    """{"states", "through", "sd": {feature: float}} over full states, from `pool_from` when the method sets one. The
    states are checked against the contract first, as a report checks them."""
    check_states(states, method["matched"])
    pool_from = method["match"]["pool_from"]
    found = {fid: [] for fid in method["matched"]}
    periods = []
    for period in sorted(states):
        entry = states[period]
        if entry["problem"] is not None or (pool_from is not None and period < pool_from):
            continue
        periods.append(period)
        for fid in method["matched"]:
            found[fid].append(float(entry["values"][fid]))
    if len(periods) < 2:
        raise CoreRefused("calibration: fewer than two periods have a full state")
    return {"states": len(periods), "through": periods[-1],
            "sd": {fid: statistics.pstdev(values) for fid, values in found.items()}}


def _text(sd: float) -> str:
    return f"{Decimal(sd).quantize(Decimal('0.000000000001'), ROUND_HALF_EVEN):f}"


def frozen(raw_draft: dict, method: dict, found: dict, data_id: str, today: date) -> dict:
    """The raw draft as a frozen method file: bands from the unrounded deviations, deviations kept to 12 places."""
    bands, texts = {}, {}
    for fid in method["matched"]:
        step = method["features"][fid]["band_step"]
        texts[fid] = _text(found["sd"][fid])
        bands[fid] = band_of(Fraction(found["sd"][fid]), step)
        if band_of(Fraction(texts[fid]), step) != bands[fid]:
            raise CoreRefused(f"calibration: {fid} lies within the recorded precision of a band boundary")
    out = dict(raw_draft)
    out.update(status="frozen", frozen_on=today.isoformat(),
               bands={fid: f"{Decimal(b.numerator) / Decimal(b.denominator):.2f}" for fid, b in bands.items()},
               calibration={"rule": BAND_RULE, "method_id": raw_draft["method_id"], "data_id": data_id,
                            "through": found["through"].isoformat(), "states": found["states"], "sd": texts})
    return out
