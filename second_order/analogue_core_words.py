"""The words of the period-neutral analogue core's reports.

History, never a forecast: every line a report shows passes `check_words`, which refuses the forecast vocabulary except
in the fixed phrase "not a forecast". Shown numbers are text, rounded half-even to two decimals, and never feed later
arithmetic. Ported from the design prototype cda_report.py; pure and offline.
"""
from decimal import ROUND_HALF_EVEN, Decimal, localcontext
from fractions import Fraction
import re

from second_order.analogue_core_contract import CoreRefused

REFUSED = re.compile(r"\b(will|expect\w*|forecast\w*|predict\w*|likely|probabilit\w*|signal\w*|bullish|bearish|buy|"
                     r"sell)\b", re.IGNORECASE)
SAFE_PHRASE = re.compile(r"not a forecast", re.IGNORECASE)

NOT_FROZEN = ("method status {status}: a draft method gives no report, because its bands are not frozen yet; calibrate "
              "on the features, freeze, commit, then report")
RESTRICTED = ("This method uses a series held for the owner's personal research only (use scope "
              "personal_research_use). No value, state or episode is shown outside the owner's own machine.")
RECONSTRUCTION = ("Every past state and what followed it is reconstructed from the series as held now, as if at each "
                  "date.")
PUBLISHED = "What was first published for past periods is not held here, and is never inferred."
BASIS = {"instant": "an observed instant",
         "rule": "computed from a stated release rule, not an observed publication",
         "day": "a printed day, taken at its last instant in UTC",
         "month": "a printed month, taken at its last instant in UTC"}


def pp(value, signed: bool = True) -> str | None:
    """Two decimals, rounded half-even; None stays None. For showing only: it never feeds arithmetic."""
    if value is None:
        return None
    value = Fraction(value)
    with localcontext() as ctx:
        ctx.prec = 40
        shown = (Decimal(value.numerator) / Decimal(value.denominator)).quantize(Decimal("0.01"), ROUND_HALF_EVEN)
    if shown == 0:
        shown = Decimal("0.00")
    return f"{shown:+.2f}" if signed else f"{shown:.2f}"


def check_words(lines: list) -> list:
    """The lines, if none uses a refused word outside the phrase "not a forecast"; otherwise CoreRefused naming it."""
    for line in lines:
        found = REFUSED.search(SAFE_PHRASE.sub("", line))
        if found:
            raise CoreRefused(f"report text uses the refused word {found.group(0)!r}: {line}", 422)
    return lines


def verdict_words(verdict: str, count: int, pool: int, method: dict, near: dict | None, unit_word: str,
                  cov: dict | None) -> str:
    """The verdict of record in words. A capped set says what caps it: the limiting season or the target's pool."""
    rule = method["match"]
    if verdict == "coverage_too_short":
        limit = cov["limiting"]
        return (f"No credible analogue for this method: its coverage is too short. The limiting season, "
                f"{limit['label']}, has {limit['pool']} eligible years, fewer than the {rule['pool_minimum']} "
                f"required, so the method is unavailable at every season, whatever this one's pool.")
    if verdict == "isolated_parallels" and count >= rule["set_minimum"]:
        where = (f"at every season; the limiting one, {cov['limiting']['label']}, has {cov['limiting']['pool']}"
                 if cov is not None and cov["limiting"]["pool"] < rule["set_pool_minimum"] else
                 f"for the target; it has {pool}")
        return (f"Isolated parallels: {count} separate past episodes out of {pool} {unit_word} were within the "
                f"bands, but a summary needs at least {rule['set_pool_minimum']} eligible years {where}. Each is "
                f"shown alone, without a summary.")
    if verdict == "history_too_short":
        return (f"No credible analogue: the history is too short. {pool} {unit_word} have a full state with "
                f"{method['followed']['horizons'][-1]} periods held after it; {rule['pool_minimum']} are required. "
                f"A match among so few is only the nearest of {pool}.")
    if verdict == "no_match":
        return (f"No credible analogue: no past state within the bands. The closest, {near['label']}, missed on "
                f"{near['words']}.")
    if verdict == "isolated_parallels":
        return (f"Isolated parallels: only {count} separate past episodes out of {pool} {unit_word} were within the "
                f"bands. Each is shown alone, without a summary.")
    return f"Analogue set: {count} separate episodes out of {pool} {unit_word}."


def shared_inputs_line(records: list) -> str:
    """What the episodes share with the target: exact input observations, checked date by date, never inferred from
    calendar proximity. Each record carries its `label` and `shared_inputs.count`."""
    sharing = [record["label"] for record in records if record["shared_inputs"]["count"]]
    if sharing:
        verb = "shares" if len(sharing) == 1 else "share"
        found = (f"{len(sharing)} of {len(records)} episodes {verb} at least one with the target's state "
                 f"({'; '.join(sharing)}).")
    else:
        found = f"none of the {len(records)} episodes shares an input observation with the target's state."
    return ("Shared input observations, checked exactly date by date: " + found + " Calendar proximity is not shared "
            "data, and separate episodes are not shown to be economically independent: persistence and regimes are "
            "not measured here.")


def not_available_words(label: str, asof: str, known: str) -> str:
    return f"The state for {label} could not have been known at {asof}: it is known from {known}. Nothing is matched."


def target_problem_words(label: str, problem: str, short: bool) -> str:
    if short:
        return f"No credible analogue: the history is too short to compute the state for {label}: {problem}."
    return f"The state for {label} cannot be computed: {problem}. Nothing is matched."
