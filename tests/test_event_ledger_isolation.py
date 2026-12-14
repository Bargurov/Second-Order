"""No test app or harness reads the checkout's own event follow-up ledger (the owner's private event notes)."""
import ast
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
ISOLATING = {"follow_ups_dir", "manual_events_dir", "round_notes_dir", "round_trial"}


def create_app_calls(path: Path):
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Call):
            name = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", "")
            if name == "create_app":
                yield node


def passes(call: ast.Call, keyword: str) -> bool:
    return any(k.arg == keyword for k in call.keywords)


def has_splat(call: ast.Call) -> bool:
    return any(k.arg is None for k in call.keywords)


class EventLedgerIsolation(unittest.TestCase):
    def test_an_app_that_isolates_other_folders_also_isolates_the_event_follow_ups(self):
        # An app built with its own follow-ups, manual events or rounds folder is a test world: its event ledger must be
        # its own as well, never <checkout>/data/research-notes/event-follow-ups. A **options splat is the world's
        # (account_fakes.World.app, checked below).
        loose = []
        for path in sorted(TESTS.glob("*.py")):
            for call in create_app_calls(path):
                keywords = {k.arg for k in call.keywords}
                if keywords & ISOLATING and not passes(call, "event_follow_ups_dir") and not has_splat(call):
                    loose.append(f"{path.name}:{call.lineno}")
        self.assertEqual(loose, [])

    def test_the_account_world_defaults_the_ledger_under_its_own_root(self):
        source = (TESTS / "account_fakes.py").read_text(encoding="utf-8")
        self.assertIn('options.pop("event_follow_ups_dir", self.root / "event-follow-ups")', source)
        calls = [c for c in create_app_calls(TESTS / "account_fakes.py")]
        self.assertTrue(calls and all(passes(c, "event_follow_ups_dir") for c in calls))


if __name__ == "__main__":
    unittest.main()
