"""Test worlds for the analogue core. A calendar here proves the core assumes no frequency."""
from datetime import date, timedelta
from fractions import Fraction
import json
import math
from pathlib import Path
import random

TICK_START = date(2000, 1, 1)
TICK_DAYS = 10


class TickCalendar:
    """Ten-day ticks from 2000-01-01, with no season and no weekday."""

    name = "tick"
    cycle = None

    def shift(self, period: date, k: int) -> date:
        return period + timedelta(days=TICK_DAYS * k)

    def steps(self, start: date, end: date) -> int:
        days = (end - start).days
        if days % TICK_DAYS:
            raise ValueError("ticks must be whole ticks apart")
        return days // TICK_DAYS

    def label(self, period: date) -> str:
        return f"tick {self.steps(TICK_START, period)}"

    def season_distance(self, candidate: date, target: date):
        return None

    def season_anchor(self, year: int, target: date) -> date:
        raise ValueError("a tick calendar has no season")


# ---------- SYNTHETIC example histories (ported value for value from the design prototype's cda_synthetic.py) ----------
# Seeded and deterministic. Nothing here is real data, and no level is calibrated to a real series: the shapes
# (frequency, lag, breaks, gaps) mimic the real sources, the numbers do not. Calendars run in years 11 to 55, so nothing
# can be read as real history.

WEEK = timedelta(days=7)
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "analogue-core"
EXAMPLES = ("us-distillate-weekly", "us-copper-supply-monthly", "us-copper-supply-annual", "israel-cpi-fx-monthly",
            "company-quarterly")


def weekly_stocks(seed: int = 7, weeks: int = 2305, end: date = date(55, 11, 26), missing_index: int | None = 1500,
                  momentum: float = 0.0, trend: bool = True,
                  shocks=((420, -1800, 8), (905, 2100, 10), (1390, -2400, 6), (1730, 1500, 12), (2050, -2000, 9)),
                  final_shock: tuple[int, int] | None = None) -> dict:
    """Distillate-like weekly stocks (a copy of the approved analogues generator)."""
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


def _months(first_year: int, last_year: int, last_month: int = 12):
    for year in range(first_year, last_year + 1):
        for month in range(1, 13):
            if year == last_year and month > last_month:
                return
            yield date(year, month, 1)


def copper_monthly(seed: int = 3, first_year: int = 11, last_year: int = 55, last_month: int = 9,
                   coverage_break: date = date(33, 1, 1), missing: date | None = date(29, 6, 1)) -> dict:
    """Monthly kt of copper: refined output, refined imports and exports, mine output, end-of-month refined stocks.
    From `coverage_break` the stock survey covers more sites (+25 %): a declared break, never spliced."""
    rng = random.Random(seed)
    out = {name: {} for name in ("refined", "imports", "exports", "mine", "stocks")}
    stock, outage, demand_dev = 120.0, 0.0, 0.0
    for i, month in enumerate(_months(first_year, last_year, last_month)):
        season = math.sin(2 * math.pi * (month.month - 3) / 12)
        outage = 0.85 * outage + (rng.gauss(0, 1) * 4 if rng.random() < 0.08 else 0)  # smelter outages persist
        refined = 95 + 0.03 * i + 3 * season - abs(outage) + rng.gauss(0, 2.5)
        imports = 55 + 8 * math.sin(2 * math.pi * i / 90) + rng.gauss(0, 5)
        exports = 6 + rng.gauss(0, 1.2)
        mine = 105 + 0.02 * i + rng.gauss(0, 4)
        demand_dev = 0.85 * demand_dev + rng.gauss(0, 1.5)
        use = refined + imports - exports + 0.2 * (stock - 120) + demand_dev + 2 * season  # stocks revert
        stock = max(15.0, stock + refined + imports - exports - use)
        scale = 1.25 if month >= coverage_break else 1.0
        out["refined"][month] = round(refined, 1)
        out["imports"][month] = round(imports, 1)
        out["exports"][month] = round(exports, 1)
        out["mine"][month] = round(mine, 1)
        out["stocks"][month] = round(stock * scale, 1)
    if missing is not None:
        out["refined"][missing] = None  # a month the publisher left blank
    return {name: {day: (None if v is None else _text(v)) for day, v in series.items()} for name, series in out.items()}


def copper_annual(seed: int = 3, first_year: int = 51, last_year: int = 55) -> dict:
    """Annual kt, the shape of a yearbook's five-year table (the last year an estimate): too short for a state."""
    rng = random.Random(seed)
    out = {name: {} for name in ("refined", "imports", "exports", "stocks")}
    stock = 140.0
    for year in range(first_year, last_year + 1):
        refined = 1100 + 15 * (year - first_year) + rng.gauss(0, 40)
        imports = 650 + rng.gauss(0, 60)
        exports = 70 + rng.gauss(0, 10)
        stock = max(40.0, stock + rng.gauss(0, 25))
        for name, value in (("refined", refined), ("imports", imports), ("exports", exports), ("stocks", stock)):
            out[name][date(year, 1, 1)] = _text(round(value))
    return out


def copper_annual_long(seed: int = 3) -> dict:
    """The same shape over 45 synthetic years, to show what an annual method needs."""
    return copper_annual(seed=seed, first_year=11, last_year=55)


def israel_monthly(seed: int = 5, first_year: int = 11, last_year: int = 55, last_month: int = 11,
                   regime_change: date = date(33, 1, 1), base_change: date = date(41, 1, 1),
                   thin_month: date = date(47, 8, 1)) -> dict:
    """A monthly CPI index, the publisher's 12-month change ("percent_year", comparable across base changes), and a
    daily shekel-per-dollar rate on business days. Before `regime_change` inflation is high and volatile; after, it is
    anchored near 2 % with shocks. At `base_change` the index is rebased to 100: its level is not comparable across it.
    In `thin_month` only 10 daily rates are held, fewer than the method's minimum."""
    rng = random.Random(seed)
    index, months = 100.0, list(_months(first_year, last_year, last_month))
    cpi, infl_dev = {}, 0.0
    for month in months:
        high = month < regime_change
        infl_dev = 0.92 * infl_dev + rng.gauss(0, 0.9 if high else 0.18)
        monthly = (1.1 if high else 0.17) + infl_dev * (1.0 if high else 1.0) + rng.gauss(0, 0.25)
        index *= 1 + monthly / 100
        cpi[month] = index
    rebase = cpi[base_change] / 100.0
    cpi_index, cpi_yoy = {}, {}
    for i, month in enumerate(months):
        cpi_index[month] = _text(round(cpi[month] / (rebase if month >= base_change else 1.0), 3))
        if i >= 12:
            cpi_yoy[month] = _text(round((cpi[month] / cpi[months[i - 12]] - 1) * 100, 1))
    fx, rate, day = {}, 1.0, date(first_year, 1, 1)
    end = date(last_year, last_month, 28)
    monthly_infl = {m: (cpi[m] / cpi[months[i - 1]] - 1) if i else 0.0 for i, m in enumerate(months)}
    while day <= end:
        if day.weekday() < 5:
            m = date(day.year, day.month, 1)
            drift = (monthly_infl.get(m, 0.0) - 0.002) / 21  # roughly purchasing-power drift against a 2.4 % abroad
            rate *= math.exp(drift + rng.gauss(0, 0.0045))
            held = rng.random() > 0.02 and not (m == thin_month and day.day > 14)
            if held:
                fx[day] = _text(round(rate, 4))
            elif m != thin_month:
                fx[day] = None  # a business day without a published rate
        day += timedelta(days=1)
    return {"cpi_index": cpi_index, "cpi_yoy": cpi_yoy, "usd_ils": fx}


def _text(value) -> str:
    return f"{value}"


def company_quarterly(seed: int = 11, first_year: int = 11, last_year: int = 55, standard_change: date = date(40, 1, 1)):
    """Quarterly revenue ($m, with a fourth-quarter peak and a cycle) and a reported operating margin (%). From
    `standard_change` revenue is recognised under a new accounting standard (+6 % on the same sales): a declared
    definition break, never restated. Shows that one core runs a fourth frequency with no change."""
    rng = random.Random(seed)
    revenue, margin, cycle = 400.0, 12.0, 0.0
    out = {"revenue": {}, "margin": {}}
    for year in range(first_year, last_year + 1):
        for quarter in range(4):
            period = date(year, 3 * quarter + 1, 1)
            cycle = 0.8 * cycle + rng.gauss(0, 2.2)
            revenue *= 1 + (0.012 + cycle / 100 + rng.gauss(0, 0.01))
            season = (1.12 if quarter == 3 else 0.96)
            margin = 12 + 0.7 * (margin - 12) + 0.25 * cycle + rng.gauss(0, 0.6)
            restated = 1.06 if period >= standard_change else 1.0
            out["revenue"][period] = _text(round(revenue * season * restated, 1))
            out["margin"][period] = _text(round(margin, 2))
    return out


# ---------- fixture loaders ----------

def load_features(name: str) -> dict:
    """The raw analogue-features-1.0 definition of one example (a fresh dict each call, safe to edit in a test)."""
    return json.loads((FIXTURES / f"{name}.features.json").read_text(encoding="utf-8"))


def example_observations(name: str) -> dict:
    """{series id: {period or day: value}}: the SYNTHETIC observations each example's definition reads, as the
    prototype's run_examples.py passed them (the annual example reads the 45-year history)."""
    if name == "us-distillate-weekly":
        return {"stocks": weekly_stocks(seed=7)}
    if name == "us-copper-supply-monthly":
        return copper_monthly()
    if name == "us-copper-supply-annual":
        return copper_annual_long()
    if name == "israel-cpi-fx-monthly":
        israel = israel_monthly()
        return {"cpi_yoy": israel["cpi_yoy"], "usd_ils": israel["usd_ils"]}
    if name == "company-quarterly":
        return company_quarterly()
    raise KeyError(f"no SYNTHETIC example named {name}")


# ---------- additions for the acceptance suite (Task 10) ----------

def load_method(name: str) -> dict:
    """The raw analogue-method-1.0 draft of one example (a fresh dict each call, safe to edit in a test)."""
    return json.loads((FIXTURES / f"{name}.method.json").read_text(encoding="utf-8"))


def _month_shift(month: date, k: int) -> date:
    index = month.year * 12 + month.month - 1 + k
    return date(index // 12, index % 12 + 1, 1)


def israel_cpi_index(rate: dict) -> dict:
    """Decision 10 (ruling R1): a SYNTHETIC monthly CPI index derived from the Israel example's 12-month rate, so that
    the index's own 12-month rate equals the published one exactly. Twelve base months at 100 before the first rate,
    then I(t) = I(t - 12) x (1 + rate(t) / 100), in exact Fractions. The rate must be held every month."""
    first = min(rate)
    index = {_month_shift(first, k - 12): Fraction(100) for k in range(12)}
    for month in sorted(rate):
        index[month] = index[_month_shift(month, -12)] * (1 + Fraction(rate[month]) / 100)
    return index
