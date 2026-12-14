"""Check 3 of 2026-12-12-daily-h15-rejection-checks.md: ND on SIFMA sessions. Read-only; prints counts only."""
import sys
from collections import Counter
from datetime import date
from pathlib import Path

sys.path.insert(0, sys.argv[1])  # the worktree, for second_order
from second_order import package_snapshots
from second_order.market_calendar import expected_sessions, load_exceptions, reconcile
from second_order.market_context import NO_VALUE, SERIES

folder = Path(sys.argv[2])
start, end = date(2025, 1, 2), date(2026, 11, 5)
acquisition, validation, files = package_snapshots.verified_package(folder)
print("package", folder.name, "received", acquisition["received_at"], "sha256", files["package_sha256"][:12])
exceptions = load_exceptions()
sessions = expected_sessions(start, end)
SESSION = {"session_value", "session_missing", "session_absent", "issuer_no_observation"}
for series_id in sorted(SERIES):
    rows = [(date.fromisoformat(p), None if t == NO_VALUE else float(t))
            for p, t in validation["rows"][series_id].items() if start <= date.fromisoformat(p) <= end]
    statuses = Counter(s for _, _, s in reconcile(SERIES[series_id]["fred_equivalent"], rows, sessions, exceptions,
                                                  coverage_start=start))
    denominator = sum(statuses[s] for s in SESSION)
    numerator = statuses["session_missing"] + statuses["session_absent"]
    share = numerator / denominator
    print(series_id, dict(sorted(statuses.items())), f"sessions={denominator} unexplained_ND={numerator}",
          f"share={share:.4%}", "FAILED" if share > 0.01 else "PASSED")
