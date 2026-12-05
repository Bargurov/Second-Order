"""Pure statistics for the FOMC surprise / KRE follow-up.

Inputs are plain dicts: ISO decision date -> float. Everything here describes
how percentiles differ between groups of decisions; nothing is fitted.
"""
from __future__ import annotations

import math
import random
import statistics
from typing import Mapping, Sequence

SEED = 20261205
N_PERMUTATIONS = 2000
GAP_THRESHOLD = 10.0
MIDDLE_BAND = (40.0, 60.0)
MIN_USABLE = 60
YEARS = tuple(range(2018, 2026))
TOL = 1e-9


def tercile_groups(abs_surprise: Mapping[str, float]) -> tuple[list[str], list[str]]:
    """Return (bottom, top) keys, each sorted; boundary ties stay in the group."""
    k = len(abs_surprise) // 3
    if k == 0:
        raise ValueError("too few decisions for terciles")
    ordered = sorted(abs_surprise.values())
    low, high = ordered[k - 1], ordered[-k]
    bottom = sorted(key for key, v in abs_surprise.items() if v <= low)
    top = sorted(key for key, v in abs_surprise.items() if v >= high)
    if set(bottom) & set(top):
        raise ValueError("bottom and top groups overlap")
    return bottom, top


def median_gap(pct: Mapping[str, float], bottom: Sequence[str],
               top: Sequence[str]) -> tuple[float, float, float]:
    """Return (median_bottom, median_top, gap) of the percentiles."""
    mb = float(statistics.median(pct[k] for k in bottom))
    mt = float(statistics.median(pct[k] for k in top))
    return mb, mt, mt - mb


def _average_ranks(values: Sequence[float]) -> list[float]:
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for idx in order[i:j + 1]:
            ranks[idx] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def spearman(xs: Sequence[float], ys: Sequence[float]) -> float:
    """Spearman rank correlation (average ranks, then Pearson)."""
    rx, ry = _average_ranks(xs), _average_ranks(ys)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    sxx = sum((a - mx) ** 2 for a in rx)
    syy = sum((b - my) ** 2 for b in ry)
    if sxx == 0 or syy == 0:
        raise ValueError("zero variance")
    sxy = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    return sxy / math.sqrt(sxx * syy)


def cell_stats(abs_surprise: Mapping[str, float], pct: Mapping[str, float]) -> dict:
    """Group medians, their gap and the rank correlation for one set of decisions."""
    bottom, top = tercile_groups(abs_surprise)
    mb, mt, gap = median_gap(pct, bottom, top)
    keys = sorted(abs_surprise)
    rho = spearman([abs_surprise[k] for k in keys], [pct[k] for k in keys])
    return {"n": len(keys), "n_bottom": len(bottom), "n_top": len(top),
            "median_bottom": mb, "median_top": mt, "gap": gap, "rho": rho}


def leave_one_decision_out(abs_surprise: Mapping[str, float],
                           pct: Mapping[str, float]) -> list[dict]:
    """Recompute cell_stats with each decision dropped once."""
    out = []
    for dropped in sorted(abs_surprise):
        rest = {k: v for k, v in abs_surprise.items() if k != dropped}
        out.append({**cell_stats(rest, pct), "dropped": dropped})
    return out


def leave_one_year_out(abs_surprise: Mapping[str, float],
                       pct: Mapping[str, float]) -> list[dict]:
    """Recompute cell_stats with each calendar year dropped once, ascending."""
    out = []
    for year in sorted({int(k[:4]) for k in abs_surprise}):
        rest = {k: v for k, v in abs_surprise.items() if int(k[:4]) != year}
        out.append({**cell_stats(rest, pct), "dropped": year})
    return out


def permutation_count(abs_surprise: Mapping[str, float], pct: Mapping[str, float],
                      observed_gap: float, *, n_perm: int = N_PERMUTATIONS,
                      seed: int = SEED) -> int:
    """Count shuffles whose gap is at least the observed gap (within TOL)."""
    keys = sorted(abs_surprise)
    vals = [abs_surprise[k] for k in keys]
    rng = random.Random(seed)
    count = 0
    for _ in range(n_perm):
        rng.shuffle(vals)
        _, _, g = median_gap(pct, *tercile_groups(dict(zip(keys, vals))))
        count += g >= observed_gap - TOL
    return count


def classify(full: dict, leave_outs: Sequence[dict], *, years_present: set[int]) -> dict:
    """Label the pattern against the pre-set thresholds (descriptive only)."""
    coverage_ok = full["n"] >= MIN_USABLE and set(YEARS) <= set(years_present)
    if not coverage_ok:
        return {"coverage_ok": False, "h_a": "not_classified",
                "h_b": "not_classified", "combined": "not_classified"}
    gap, rho = full["gap"], full["rho"]
    if (gap >= GAP_THRESHOLD - TOL and rho > 0
            and all(x["gap"] > 0 and x["rho"] > 0 for x in leave_outs)):
        h_a = "support"
    elif (gap <= -GAP_THRESHOLD + TOL and rho < 0
            and all(x["gap"] < 0 and x["rho"] < 0 for x in leave_outs)):
        h_a = "contradict"
    else:
        h_a = "inconclusive"
    inside = MIDDLE_BAND[0] - TOL <= full["median_bottom"] <= MIDDLE_BAND[1] + TOL
    h_b = "inside" if inside else "outside"
    if h_a == "support" and h_b == "inside":
        combined = "support"
    elif h_a == "contradict":
        combined = "contradict"
    else:
        combined = "inconclusive"
    return {"coverage_ok": True, "h_a": h_a, "h_b": h_b, "combined": combined}
