"""Three pure, read-only agreement checks of the long history against the monitor's reader, the recorded release
documents and the printed index. A difference is reported, never resolved; no input is changed."""
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

FIELDS = ("value", "percent", "percent_year")


def _same(left, right) -> bool:
    """Decimal equality of two texts; None equals only None; text that is no number equals only the same text."""
    if left is None or right is None:
        return left is None and right is None
    try:
        return Decimal(left) == Decimal(right)
    except (InvalidOperation, TypeError, ValueError):
        return left == right


def _day(value) -> str | None:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return value


def monitor_agreement(history_view: dict, monitor_view: dict) -> dict:
    result = {"compared": 0, "agree": 0, "differ": [], "only_monitor": []}
    if any(shown.get("state") in ("never_refreshed", "unreadable") for shown in (history_view, monitor_view)) \
            or not history_view.get("months"):
        return result
    months = {item["period"]: item for item in history_view["months"] if item.get("versions")}
    for observation in monitor_view["observations"]:
        period, mine = observation["period"], months.get(observation["period"])
        if mine is None:
            result["only_monitor"].append(period)
            continue
        if mine["base_label"] != observation["base_desc"]:
            continue  # held under another base label: neither compared nor monitor-only
        theirs, ours = observation["versions"][-1], mine["versions"][-1]
        wrong = [field for field in FIELDS if not _same(ours[field], theirs[field])]
        result["compared"] += 1
        result["agree"] += not wrong
        result["differ"] += [{"period": period, "field": field, "history": ours[field], "monitor": theirs[field]}
                             for field in wrong]
    return result


def release_agreement(releases: dict, recorded: dict) -> dict:
    result = {"compared": 0, "agree": 0, "differ": []}
    for period, item in releases["releases"].items():
        ours = _day(item.get("printed_date"))
        theirs = recorded.get(period)
        if ours is None or theirs is None:
            continue
        there = _day(theirs["dated"])
        result["compared"] += 1
        if ours == there:
            result["agree"] += 1
        else:
            result["differ"].append({"period": period, "ours": ours, "recorded": there})
    return result


def printing_agreement(releases: dict, history_views: dict) -> dict:
    result = {"checked": 0, "checked_on_release": 0, "agree": 0, "differ": []}
    for period, item in releases["releases"].items():
        compared, wrong = False, []
        for series, printed in item["printed"].items():
            shown = history_views.get(int(series))
            month = next((m for m in (shown or {}).get("months", []) if m["period"] == period), None)
            if month is None or not month["versions"]:
                continue
            current = month["versions"][-1]
            for field in FIELDS:
                if field in printed:
                    compared = True
                    if not _same(printed[field], current[field]):
                        wrong.append({"period": period, "series": series, "field": field,
                                      "printed": printed[field], "served": current[field]})
            if "base" in printed:
                compared = True
                if printed["base"] != month["base_label"]:
                    wrong.append({"period": period, "series": series, "field": "base", "printed": printed["base"],
                                  "served": month["base_label"]})
        if compared:
            result["checked"] += 1
            result["checked_on_release"] += item["evidence"] == "release header"
            result["agree"] += not wrong
            result["differ"] += wrong
    return result
