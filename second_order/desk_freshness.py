"""Freshness rules of the Desk (desk-freshness-0.1): pure functions over facts a collector has already read.

The rules live in content/desk/freshness.json and are read strictly. Two checks are kept apart: the days since a member
was requested against its "check again after", and the days since its data ends against its "data expected within".
A feed's archive (its version history) is a third fact, apart from both: a family lists the members whose archive cannot
be read, and that never changes a member's state. An attempt not sent for want of a contact is worded as history; the
contact as it is now is the Desk's own line. A calendar expectation is worded as one and never as a confirmed fact.
Evidence changed (an analysis that was checked and whose evidence differs from what was approved, the fact
evidence_changed) is a state of its own: after a file that does not verify and after not held, before newer data held;
it is never Cannot be verified and never Newer data is held. Nothing here reads a record, writes, fetches or calls a
model, and no sentence says a retained copy is the publisher's latest.
"""
import calendar
import json
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path

from .bis_snapshot import canonical

ROOT = Path(__file__).resolve().parent.parent
RULES_PATH = ROOT / "content" / "desk" / "freshness.json"
RULES_VERSION = "desk-freshness-0.1"
STATES = ("cannot_verify", "evidence_changed", "never_requested", "not_requested_contact", "newer_held",
          "no_newer_data", "refresh_due", "newer_expected", "current")  # most severe first
FAMILY_IDS = ("official-feeds", "publisher-feeds", "treasury-yields", "fuel-prices", "sector-data",
              "company-reports", "analyses")
FAMILY_KEYS = {"id", "title", "check_after_days", "data_within_days", "expected", "note", "members"}
VALUE_KEYS = ("check_after_days", "data_within_days", "expected")
EXPECTED_KINDS = {"months_after_edition": "months", "days_after_next_quarter_end": "days"}
NOT_HELD_STATE = {"contact_not_set": "not_requested_contact", "never_requested": "never_requested",
                  "last_request_failed": "never_requested", "unreadable": "cannot_verify"}
NOT_HELD_WORDS = {"contact_not_set": "not requested at its last attempt: the contact was not set then",
                  "never_requested": "never requested",
                  "last_request_failed": "the last request failed and nothing earlier is held",
                  "unreadable": "the record cannot be read"}
FILE_CAUSES = {"changed": "the retained file does not match its record", "missing": "the retained file is missing",
               "unreadable": "the retained file cannot be read"}


class RulesRefused(ValueError):
    """The rules file is not exactly what the Desk reads; the message names the place and the rule."""


def _count(value, place):
    if value is not None and (isinstance(value, bool) or not isinstance(value, int) or value < 0):
        raise RulesRefused(f"{place} must be a non-negative whole number or null")


def _expected(value, place):
    if value is None:
        return
    if not isinstance(value, dict) or value.get("kind") not in EXPECTED_KINDS:
        raise RulesRefused(f"{place} must be null or one of the two expected kinds")
    if set(value) != {"kind", EXPECTED_KINDS[value["kind"]]}:
        raise RulesRefused(f"{place} has the wrong fields for its kind")
    _count(value[EXPECTED_KINDS[value["kind"]]], place)
    if value[EXPECTED_KINDS[value["kind"]]] is None:
        raise RulesRefused(f"{place} needs a number")


def _values(entry, place):
    _count(entry.get("check_after_days"), f"{place} check_after_days")
    _count(entry.get("data_within_days"), f"{place} data_within_days")
    _expected(entry.get("expected"), f"{place} expected")


def _check(rules):
    if not isinstance(rules, dict) or set(rules) != {"freshness_version", "families"}:
        raise RulesRefused("rules: the top level must hold exactly freshness_version and families")
    if rules["freshness_version"] != RULES_VERSION:
        raise RulesRefused("rules: freshness_version is not the one this build reads")
    families = rules["families"]
    if not isinstance(families, list) or [f.get("id") if isinstance(f, dict) else None
                                          for f in families] != list(FAMILY_IDS):
        raise RulesRefused("rules: the families must be the seven known ids in order")
    for family in families:
        place = f"family {family['id']}"
        if set(family) != FAMILY_KEYS:
            raise RulesRefused(f"{place}: the fields must be exactly the known ones")
        if not isinstance(family["title"], str) or not (family["note"] is None or isinstance(family["note"], str)):
            raise RulesRefused(f"{place}: title and note must be text")
        _values(family, place)
        if not isinstance(family["members"], dict):
            raise RulesRefused(f"{place}: members must be an object")
        for member, override in family["members"].items():
            if not isinstance(override, dict) or not set(override) <= set(VALUE_KEYS):
                raise RulesRefused(f"{place} member {member}: an override holds only the three rule values")
            _values(override, f"{place} member {member}")


def load_rules(path: Path = RULES_PATH) -> dict:
    try:
        rules = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise RulesRefused("rules: the file cannot be read as JSON") from None
    _check(rules)
    return rules


def rules_digest(rules: dict) -> str:
    return sha256(canonical(rules)).hexdigest()


def rule_for(rules: dict, family: str, member: str) -> dict:
    entry = next(f for f in rules["families"] if f["id"] == family)
    rule = {key: entry[key] for key in VALUE_KEYS}
    rule.update(entry["members"].get(member, {}))
    return rule


def _date(text):
    try:
        return date.fromisoformat(text) if isinstance(text, str) else None
    except ValueError:
        return None


def _requested_date(text):
    try:
        moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return None
    return (moment.astimezone(timezone.utc) if moment.tzinfo else moment).date()


def _add_months(start, months):
    index = start.month - 1 + months
    year, month = start.year + index // 12, index % 12 + 1
    return date(year, month, min(start.day, calendar.monthrange(year, month)[1]))


def _quarter_end_after(period_end):
    index = (period_end.month - 1) // 3 + 2  # the quarter after the one holding the date, counted from year start
    year, month = period_end.year + (index - 1) // 4, (index - 1) % 4 * 3 + 3
    return date(year, month, calendar.monthrange(year, month)[1])


def expected_next(rule: dict, facts: dict, today: date | None = None) -> dict | None:
    expected = rule.get("expected")
    if not expected:
        return None
    if expected["kind"] == "months_after_edition":
        edition = _date(facts.get("edition_date"))
        if edition is None:
            return None
        due = _add_months(edition, expected["months"])
        basis = f"edition dated {edition.isoformat()} + {expected['months']} months"
    else:
        period_end = _date(facts.get("period_end"))
        if period_end is None:
            return None
        quarter_end = _quarter_end_after(period_end)
        due = quarter_end + timedelta(days=expected["days"])
        basis = (f"period ended {period_end.isoformat()}; the next quarter ends {quarter_end.isoformat()}; "
                 f"+ {expected['days']} days")
    return {"date": due.isoformat(), "basis": basis, "passed": (today or date.today()) >= due}


def _sentence(state, facts, requested_days, requested, nxt):
    if state == "cannot_verify":
        if not facts["held"]:
            return "Cannot be verified: the record cannot be read."
        if facts.get("note"):  # An analysis's causes only; a retained later basis is in newer_held, never named here.
            return f"Cannot be verified: {facts['note'].rstrip('.')}."
        return f"Cannot be verified: {FILE_CAUSES.get(facts['file'], FILE_CAUSES['changed'])}."
    if state == "evidence_changed":  # Checked, and it differs from what was approved: never a cause, never newer data.
        return f"Evidence changed: {facts['evidence_changed'].rstrip('.')}."
    if state == "never_requested":
        if facts["held"]:
            return "Held, but the time it was requested is not recorded."
        if facts["not_held_reason"] == "last_request_failed":
            return "Not held: the last request failed and nothing earlier is held."
        return "Never requested on this machine."
    if state == "not_requested_contact":  # History: whether the contact is set now is the Desk's contact line.
        attempted = _requested_date(facts.get("attempted_at"))
        return (f"Not requested at its last attempt{f', on {attempted.isoformat()}' if attempted else ''}: the contact "
                "was not set then.")
    if state == "newer_held":
        return f"Newer data is held: {facts['newer_held']}."
    if state == "no_newer_data":
        return (f"Requested {requested}; the data still ends {facts['data_through']}. "
                "Asking again will not help until the source publishes.")
    if state == "refresh_due":
        return f"Refresh due: last requested {requested}, {requested_days} days ago."
    if state == "newer_expected":
        return (f"By its usual schedule a newer publication is expected since {nxt['date']} ({nxt['basis']}). "
                "Not confirmed: nothing here asks the publisher.")
    return ("Within its usual update interval. This does not confirm that the retained copy is the "
            "publisher's latest.")


def _state(facts, rule, requested_days, data_days, nxt):
    if facts["file"] in ("changed", "missing", "unreadable"):
        return "cannot_verify"
    if not facts["held"]:
        return NOT_HELD_STATE.get(facts["not_held_reason"], "cannot_verify")
    if facts.get("evidence_changed"):
        return "evidence_changed"
    if facts.get("newer_held"):
        return "newer_held"
    check, limit = rule["check_after_days"], rule["data_within_days"]
    if check is not None and requested_days is None:
        return "never_requested"
    interval_open = check is None or requested_days <= check
    if interval_open and limit is not None and data_days is not None and data_days > limit:
        return "no_newer_data"
    if not interval_open:
        return "refresh_due"
    if nxt and nxt["passed"]:
        return "newer_expected"
    return "current"


def member_status(facts: dict, rule: dict, today: date) -> dict:
    requested = _requested_date(facts.get("requested_at"))
    through = _date(facts.get("data_through"))
    requested_days = (today - requested).days if requested else None
    data_days = (today - through).days if through else None
    nxt = expected_next(rule, facts, today)
    state = _state(facts, rule, requested_days, data_days, nxt)
    shown = requested.isoformat() if requested else "on an unrecorded date"
    return {**facts, "requested_days": requested_days, "data_days": data_days, "expected_next": nxt,
            "state": state, "sentence": _sentence(state, facts, requested_days, shown, nxt)}


def family_summary(family: dict, members: list[dict]) -> dict:
    held = [m for m in members if m["held"]]
    not_held = [{"id": m["id"], "title": m["title"], "reason": NOT_HELD_WORDS.get(m["not_held_reason"], "unknown")}
                for m in members if not m["held"]]
    held_state = None
    if held:
        worst = min(held, key=lambda m: STATES.index(m["state"]))
        held_state = {"state": worst["state"], "member": worst["id"]}
    if not held:
        state = "nothing_retrieved"
    elif not_held:
        state = "partial_coverage"
    else:
        state = held_state["state"]
    archive_problems = [{"id": m["id"], "title": m["title"], "problem": m["archive"]["problem"]}
                        for m in members if (m.get("archive") or {}).get("state") == "unreadable"]
    return {"id": family["id"], "title": family["title"], "state": state,
            "coverage": {"members": len(members), "held": len(held), "not_held": not_held},
            "held_state": held_state, "archive_problems": archive_problems, "note": family["note"],
            "members": members}
