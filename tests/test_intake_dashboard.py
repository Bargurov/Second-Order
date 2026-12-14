import importlib.util
import unittest


COUNTS = dict(
    phase="scheduled", captured=0, discovered=0, failed=0, feed_errors=0, deferred=0, runs=0, incomplete=0
)
REASONS = (
    "policy",
    "unreproducible",
    "date_unknown",
    "outside_window",
    "late",
    "partial",
    "rights",
    "terms",
    "target",
    "exposure",
    "uncertain",
    "duplicate",
    "review_pending",
)


class DashboardTests(unittest.TestCase):
    def test_only_known_aggregates_render(self):
        self.assertIsNotNone(importlib.util.find_spec("second_order.intake_dashboard"))
        from second_order.intake_dashboard import render

        data = {
            "phase": "open",
            "captured": 11,
            "discovered": 14,
            "failed": 1,
            "feed_errors": 0,
            "deferred": 2,
            "runs": 2,
            "incomplete": 0,
            "screen": {"review_pending": 999},
            "identity": "DO_NOT_RENDER",
        }
        html = render(data)
        for text in ("999", "DO_NOT_RENDER", "<script", "https://", "http://"):
            self.assertNotIn(text, html)
        for text in ("11", "14", "Collection open", "default-src"):
            self.assertIn(text, html)
        with self.assertRaises(ValueError):
            render(dict(data, captured="<img src=x>"))

    def test_scheduled_snapshot_has_no_screen_and_marks_synthetic_data(self):
        from second_order.intake_dashboard import render

        html = render(dict(COUNTS, screen={"review_pending": 7102}), synthetic=True)
        for text in ("Collection scheduled", "Synthetic", "No items discovered", "width=device-width"):
            self.assertIn(text, html)
        for text in ("7102", "Awaiting human review", "nan%", "inf%"):
            self.assertNotIn(text, html)

    def test_closed_screen_counts_every_capture_once_and_reserves_topic_ruling(self):
        from second_order.intake_dashboard import render

        screen = dict.fromkeys(REASONS, 1)
        screen["review_pending"] = 17
        data = dict(COUNTS, phase="closed", captured=29, discovered=30, runs=1, screen=screen)
        html = render(data)
        for text in ("Collection closed", "Awaiting human review", "17", "topic", "Duplicate", "Partial"):
            self.assertIn(text, html)
        for text in ("Synthetic", "<script", "https://", "http://"):
            self.assertNotIn(text, html)
        for bad in [None, {}, dict(screen, late=2), dict(screen, policy=True), dict(screen, rights="<img>")]:
            with self.assertRaises(ValueError):
                render(dict(data, screen=bad))

    def test_rejects_untrusted_or_missing_fields(self):
        from second_order.intake_dashboard import render

        for bad in [
            {},
            dict(COUNTS, phase="<script>"),
            dict(COUNTS, phase=[]),
            dict(COUNTS, failed=True),
            dict(COUNTS, runs=-1),
            dict(COUNTS, discovered=0.0),
            dict(COUNTS, incomplete=None),
        ]:
            with self.assertRaises(ValueError):
                render(bad)

    def test_optional_failure_details_and_closed_only_timing(self):
        from second_order.intake_dashboard import render

        data = dict(
            COUNTS,
            phase="open",
            captured=8,
            discovered=11,
            runs=2,
            failed=4,
            rights_refused=2,
            unreadable=1,
            request_errors=1,
            timing=dict(known=7, on_time=4, late_discovery=2, late_capture=1),
        )
        html = render(data)
        self.assertIn("Rights refused", html)
        self.assertNotIn("Late discovery", html)
        screen = dict.fromkeys(REASONS, 0)
        screen["review_pending"] = 8
        data.update(phase="closed", screen=screen)
        html = render(data)
        for text in ("4 of 7", "Late discovery", "Late capture"):
            self.assertIn(text, html)
        for bad in [
            dict(data, unreadable="<script>"),
            dict(data, rights_refused=4),
            dict(data, timing=dict(data["timing"], on_time=9)),
        ]:
            with self.assertRaises(ValueError):
                render(bad)
