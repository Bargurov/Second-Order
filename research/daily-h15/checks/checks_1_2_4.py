"""Checks 1, 2 and 4 of docs/superpowers/specs/2026-12-12-daily-h15-rejection-checks.md (private; not in the public repository),
as approved 2026-12-12.
Read-only: packages are imported into an in-memory store; nothing on disk is written except the result file."""
import json, math, sys
from fractions import Fraction
import xml.etree.ElementTree as ET
from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_EVEN
from pathlib import Path

sys.path.insert(0, sys.argv[1])
from second_order import package_snapshots
from second_order.data import DAILY_DATE_CONVENTION, Observation, Series, daily_observation_time, ny_date
from second_order.evaluation import placebo_controls
from second_order.market_calendar import expected_sessions
from second_order.market_context import NO_VALUE, SERIES
from second_order.registry import BOARD_H15, resolve, source_bound
from second_order.scoring import Rules
from second_order.snapshots import load_snapshot, snapshot_revisions
from second_order.store import open_store

OLD = Path(sys.argv[2])   # .../market-context containing packages/<old id>
NEW = Path(sys.argv[3])   # .../market-context containing packages/<new id>
OLD_ID, NEW_ID = sys.argv[4], sys.argv[5]
TREASURY = Path(sys.argv[6])
OUT = Path(sys.argv[7])
START, END = date(2025, 1, 2), date(2026, 11, 5)
TREASURY_COLUMN = {"RIFLGFCY02_N.B": "BC_2YEAR", "RIFLGFCY10_N.B": "BC_10YEAR"}
result = {}

packages = {}
for store, pid in ((OLD, OLD_ID), (NEW, NEW_ID)):
    acquisition, validation, files = package_snapshots.verified_package(store / "packages" / pid)
    packages[pid] = {"received": datetime.fromisoformat(acquisition["received_at"]), "rows": validation["rows"],
                     "series": validation["series"], "sha256": files["package_sha256"]}
order = sorted(packages, key=lambda p: packages[p]["received"])
sessions = sorted(expected_sessions(START, END))


def dec(text):
    return None if text is None else ("ND" if text == NO_VALUE else Decimal(text))


# ---- Check 2: revisions -------------------------------------------------------------------------------------------
check2 = {}
for sid in sorted(SERIES):
    counted, revised = [], []
    for d in sessions:
        covering = [p for p in order if date.fromisoformat(packages[p]["series"][sid]["first"]) <= d
                    <= date.fromisoformat(packages[p]["series"][sid]["last"])]
        if not covering:
            continue
        first = covering[0]
        lag = (ny_date(packages[first]["received"]) - d).days
        later = covering[1:]
        if lag > 14 or not later:
            continue
        counted.append(d)
        base = dec(packages[first]["rows"][sid].get(d.isoformat()))
        if any(dec(packages[p]["rows"][sid].get(d.isoformat())) != base for p in later):
            revised.append(d.isoformat())
    n, r = len(counted), len(revised)
    outcome = "failed" if n and r / n > 0.01 else ("passed" if n >= 60 else "insufficient evidence")
    # Reported, no decision: any-age differences between the two packages over their common dates.
    a, b = packages[order[0]]["rows"][sid], packages[order[1]]["rows"][sid]
    common = sorted(set(a) | set(b))
    common = [k for k in common if k <= packages[order[0]]["series"][sid]["last"]]
    differs = [k for k in common if dec(a.get(k)) != dec(b.get(k))]
    since = [k for k in differs if k >= START.isoformat()]
    check2[sid] = {"comparable_dates": n, "first": counted[0].isoformat() if counted else None,
                   "last": counted[-1].isoformat() if counted else None, "revised": r, "revised_dates": revised,
                   "outcome": outcome,
                   "reported_any_age": {"common_dates": len(common), "differing": len(differs),
                                        "differing_since_2025_01_02": len(since), "examples": differs[:10]}}
result["check_2"] = check2

# Cross-check with market diff's function on store snapshots imported from 2025-01-02.
connection = open_store(":memory:")
snap = {}
for store, pid in ((OLD, OLD_ID), (NEW, NEW_ID)):
    report = package_snapshots.import_package(connection, pid, START, store)
    snap[pid] = load_snapshot(connection, report["snapshot_id"])
changes = snapshot_revisions(snap[order[0]], snap[order[1]])
result["market_diff_since_2025_01_02"] = {"changes": len(changes), "examples": changes[:5]}

# ---- Check 1: Treasury -------------------------------------------------------------------------------------------
ns = {"a": "http://www.w3.org/2005/Atom", "m": "http://schemas.microsoft.com/ado/2007/08/dataservices/metadata",
      "d": "http://schemas.microsoft.com/ado/2007/08/dataservices"}
root = ET.parse(TREASURY).getroot()
treasury, rounded = {sid: {} for sid in SERIES}, 0
for props in root.iter(f"{{{ns['m']}}}properties"):
    day = date.fromisoformat(props.find("d:NEW_DATE", ns).text[:10])
    for sid, column in TREASURY_COLUMN.items():
        node = props.find(f"d:{column}", ns)
        if node is None or node.text in (None, ""):
            continue
        value = Decimal(node.text)
        q = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN)
        rounded += q != value
        treasury[sid][day] = q
newest = order[-1]
window = [d for d in sessions if date(2026, 1, 2) <= d <= END]
check1 = {"treasury_values_rounded": rounded}
for sid in sorted(SERIES):
    h15 = {d: dec(packages[newest]["rows"][sid].get(d.isoformat())) for d in window}
    h15 = {d: v for d, v in h15.items() if isinstance(v, Decimal)}
    compared = [d for d in window if d in h15 and d in treasury[sid]]
    lags = {}
    for lag in (-1, 0, 1):
        hits = 0
        for i, d in enumerate(window):
            j = i + lag
            if d in h15 and 0 <= j < len(window) and window[j] in treasury[sid]:
                hits += h15[d] == treasury[sid][window[j]]
        lags[str(lag)] = hits
    misses = [(d.isoformat(), str(h15[d]), str(treasury[sid][d])) for d in compared if h15[d] != treasury[sid][d]]
    best = max(lags, key=lambda k: lags[k])
    share = (len(compared) - len(misses)) / len(compared) if compared else None
    if len(compared) < 60:
        outcome = "insufficient evidence"
    elif best != "0" or lags["0"] < max(lags["-1"], lags["1"]) or (len(misses) / len(compared)) > 0.01:
        outcome = "failed"
    else:
        outcome = "passed"
    only_h15 = [d.isoformat() for d in window if d in h15 and d not in treasury[sid]]
    only_treasury = [d.isoformat() for d in window if d in treasury[sid] and d not in h15]
    check1[sid] = {"compared_dates": len(compared), "exact_matches_by_lag": lags, "lag0_match_share": share,
                   "lag0_mismatches": misses, "h15_only": only_h15, "treasury_only": only_treasury, "outcome": outcome}
result["check_1"] = check1

# ---- Check 4: placebo -------------------------------------------------------------------------------------------
rules = Rules()
check4 = {"rules_version": rules.version, "rules_hash": rules.hash}
newest_snapshot = snap[newest]
for observable_id, sid in sorted(source_bound(BOARD_H15).items()):
    grid = newest_snapshot.grid(sid)
    series = Series(observable_id, tuple(Observation(daily_observation_time(d), v) for d, v in grid),
                    resolve(observable_id).source, "raw", timestamp_basis=DAILY_DATE_CONVENTION)
    entry = {"anchor": grid[-1][0].isoformat(), "grid_sessions": len(grid)}
    for direction in ("up", "down"):
        controls = placebo_controls(series, observable_id, 5, direction, len(grid) - 1, rules)
        entry[direction] = {k: controls[k] for k in ("requested", "selected", "eligible", "unavailable", "counts", "rates")}
        entry[direction]["first_date"] = controls["selected_dates"][0][:10] if controls["selected_dates"] else None
        entry[direction]["last_date"] = controls["selected_dates"][-1][:10] if controls["selected_dates"] else None
    up = entry["up"]
    n = up["eligible"]
    if n < 40:
        outcome = "insufficient evidence"
    else:
        target = {"supported": Fraction(1, 5), "inconclusive": Fraction(3, 5), "contradicted": Fraction(1, 5)}
        chi2 = sum((up["counts"][k] - n * q) ** 2 / (n * q) for k, q in target.items())  # exact
        p_value = math.exp(-float(chi2) / 2)  # chi-square survival function with 2 degrees of freedom
        gap = max(abs(Fraction(up["counts"][k], n) - q) for k, q in target.items())  # exact
        entry["test"] = {"chi_square": str(chi2), "chi_square_float": float(chi2), "p_value": p_value,
                         "largest_gap_points": str(gap * 100), "gap_condition_met": gap >= Fraction(1, 10),
                         "p_condition_met": p_value < 0.05}
        outcome = "failed" if gap >= Fraction(1, 10) and p_value < 0.05 else "passed"
    entry["outcome"] = outcome
    check4[sid] = entry
result["check_4"] = check4

OUT.write_bytes((json.dumps(result, indent=1, default=str) + "\n").encode("utf-8"))
for name in ("check_1", "check_2", "check_4"):
    print(name, {sid: v.get("outcome") for sid, v in result[name].items() if isinstance(v, dict)})
