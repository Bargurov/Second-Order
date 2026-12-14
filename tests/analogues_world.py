"""SYNTHETIC weekly stock histories for the analogues tests. Deterministic (seeded); nothing here is real data.

A copy of the approved prototype generator. Tests never read real data.

The calendar runs in years 11 to 55, so no week can be mistaken for real history or for a forecast. The shape mimics a
distillate stock series: a level near 130,000 kb that drifts slowly, a seasonal cycle that peaks in late autumn and
bottoms in spring, a persistent weekly deviation (AR(1), 0.965 a week), a few planted shocks and reporting noise. The
long history has the real file's length (2,305 weeks); the short one is its last 313 weeks, the primary snapshot's length.
"""
from datetime import date, timedelta
import math
import random

WEEK = timedelta(days=7)
END = date(55, 11, 26)  # a Friday
LONG_WEEKS = 2305
SHORT_WEEKS = 313
SEED = 7
# Planted impulses to the deviation, by week index from the start: (index, kb per week, weeks).
SHOCKS = ((420, -1800, 8), (905, 2100, 10), (1390, -2400, 6), (1730, 1500, 12), (2050, -2000, 9))
MISSING_INDEX = 1500  # one week with no value, as EIA's null


def synthetic_history(seed: int = SEED, weeks: int = LONG_WEEKS, end: date = END, shocks=SHOCKS,
                      missing_index: int | None = MISSING_INDEX, final_shock: tuple[int, int] | None = None,
                      momentum: float = 0.0, trend: bool = True) -> dict:
    """{Friday: kb or None}. `final_shock` (weeks, kb per week) adds a draw or build over the last weeks.

    `momentum` plants a known dependence for the validity check: each week the deviation also moves by
    momentum x (its change over the last 13 weeks) / 13, so a quarter of draws tends to continue. With 0 (the default)
    the deviation is AR(1) and what follows depends on the level only. The random draws are the same either way.
    `trend` False removes the slow drift and the long wave (the draws are still made, so the rest is unchanged): the
    trailing five-year average then has no trend to lag behind.
    """
    assert end.weekday() == 4
    rng = random.Random(seed)
    start = end - (weeks - 1) * WEEK
    impulses = {}
    for index, per_week, length in shocks:
        for k in range(length):
            impulses[index + k] = impulses.get(index + k, 0) + per_week
    if final_shock is not None:
        length, per_week = final_shock
        for k in range(weeks - length, weeks):
            impulses[k] = impulses.get(k, 0) + per_week
    drift = deviation = 0.0
    past = [0.0] * 14
    out = {}
    for i in range(weeks):
        day = start + i * WEEK
        doy = day.timetuple().tm_yday
        seasonal = 11000 * math.cos(2 * math.pi * (doy - 300) / 365.25)
        step = rng.gauss(0, 120)
        drift += step if trend else 0.0
        wave = 9000 * math.sin(2 * math.pi * i / (52 * 13)) if trend else 0.0
        deviation = (0.965 * deviation + momentum * (past[-1] - past[0]) / 13 + rng.gauss(0, 1700)
                     + impulses.get(i, 0))
        past = past[1:] + [deviation]
        noise = rng.gauss(0, 450)
        out[day] = int(round(128000 + drift + wave + seasonal + deviation + noise))
    if missing_index is not None and 0 <= missing_index < weeks:
        out[start + missing_index * WEEK] = None
    return out


def short_history(history: dict, weeks: int = SHORT_WEEKS) -> dict:
    kept = sorted(history)[-weeks:]
    return {week: history[week] for week in kept}


def describe(history: dict, seed: int, note: str) -> dict:
    """The `data` dict `analyse` takes, for a synthetic history (retrieved_on is a made-up date, as the years are)."""
    weeks = sorted(history)
    return {"kind": "SYNTHETIC", "series_id": "WDISTUS1", "long_id": f"synthetic-seed-{seed}", "retrieved_on": "1 Dec 55",
            "label": f"synthetic weekly distillate-like stocks, seed {seed}, {len(weeks):,} weeks, year {weeks[0].year} "
                     f"to year {weeks[-1].year}; {note}",
            "vintage": f"the synthetic history as generated (seed {seed})"}
