"""Aggregate verified local CBS history separately from the current monitor. No values or file paths leave here."""
from collections import Counter
from pathlib import Path

from . import cbs_history_checks, cbs_history_rules, cbs_history_view


def _one(history: dict, monitor: dict) -> dict:
    coverage = history["coverage"]
    conflicts = {item["period"] for item in history["base_conflicts"]}
    held = {month["period"]: month for month in history["months"] if month["versions"]}
    counts = Counter(item["period"] for item in monitor["observations"])
    unique = [item for item in monitor["observations"]
              if counts[item["period"]] == 1 and item["period"] not in conflicts]
    check = cbs_history_checks.monitor_agreement(history, {**monitor, "observations": unique})
    # Missing months inside the held span include unrequested intervals. A month absent in just
    # one comparable answer still has a retained version, so count these omissions separately.
    gaps = sum(not item["versions"] and coverage["first"] <= item["period"] <= coverage["last"]
               for item in history["months"]) if held else 0
    return {"state": history["state"], "first": coverage["first"], "last": coverage["last"],
            "held": len(held), "gaps": gaps, "conflicts": len(conflicts),
            "revised": sum(len(month["versions"]) > 1 for period, month in held.items() if period not in conflicts),
            "omissions": coverage["months_by_condition"]["missing_in_comparable"],
            "compared": check["compared"], "agree": check["agree"],
            "excluded": len(counts.keys() & held.keys()) - check["compared"],
            "differences": sorted({item["period"] for item in check["differ"]})}


def summary(cbs_root: Path | None, monitor: dict) -> dict | None:
    if cbs_root is None or Path(cbs_root).name != "cbs":
        return None
    folder = Path(cbs_root).parent / "cbs-history"
    if not folder.is_dir() or folder.is_symlink() or folder.is_junction():
        return None
    rows = {}
    for code, current in monitor.items():
        try:
            path = folder / str(code)
            if path.is_symlink() or path.is_junction():
                raise ValueError("History must be local")
            history = cbs_history_view.view(path, code, cbs_history_rules.load_rules())
            rows[str(code)] = _one(history, current)
        except Exception:  # A bad record or missing rules cannot hide the monitor or disclose paths.
            rows[str(code)] = {"state": "unreadable", "first": None, "last": None, "held": 0, "gaps": 0,
                               "conflicts": 0, "revised": 0, "omissions": 0, "compared": 0, "agree": 0,
                               "excluded": 0, "differences": []}
    return rows
