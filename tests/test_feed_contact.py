"""The feed contact reader: the process value, the Windows user's fallback, and no leak of the value."""

import sys
import unittest
from unittest import mock

from second_order import feed_contact
from second_order.event_inbox import FeedFetcher
from second_order.feed_contact import CONTACT_ENV, operator_contact, windows_user_value

CONTACT = "TEST VALUE contact (test@example.org)"


class FeedContactTests(unittest.TestCase):
    def test_the_process_value_wins(self):
        self.assertEqual(operator_contact({CONTACT_ENV: " " + CONTACT + " "}, lambda name: "other"),
                         (CONTACT, "process"))

    def test_the_windows_user_value_is_used_when_the_process_has_none(self):
        self.assertEqual(operator_contact({}, lambda name: CONTACT), (CONTACT, "windows_user"))
        self.assertEqual(operator_contact({CONTACT_ENV: "   "}, lambda name: CONTACT), (CONTACT, "windows_user"))

    def test_no_value_anywhere_is_no_contact(self):
        for user in (None, "", "   "):
            self.assertEqual(operator_contact({}, lambda name, user=user: user), (None, None))

    def test_a_value_that_is_not_one_printable_line_is_refused_without_repeating_it(self):
        with self.assertRaises(ValueError) as caught:
            FeedFetcher.from_environment(lambda: ("line one\nline two", "windows_user"))
        self.assertNotIn("line one", str(caught.exception))

    def test_the_fetcher_carries_the_contact_only_in_its_user_agent(self):
        fetcher = FeedFetcher.from_environment(lambda: (CONTACT, "windows_user"))
        self.assertIn(CONTACT, fetcher.user_agent())

    def test_off_windows_the_user_value_is_none(self):
        with mock.patch.object(sys, "platform", "linux"), \
                mock.patch.object(feed_contact, "_query", side_effect=AssertionError("registry read")):
            self.assertIsNone(windows_user_value(CONTACT_ENV))

    def test_a_registry_value_that_is_not_text_is_no_value(self):
        with mock.patch.object(sys, "platform", "win32"), mock.patch.object(feed_contact, "_query", return_value=(123, 4)):
            self.assertIsNone(windows_user_value(CONTACT_ENV))

    def test_a_text_registry_value_is_taken_as_it_is(self):
        for kind in (1, 2):
            with mock.patch.object(sys, "platform", "win32"), \
                    mock.patch.object(feed_contact, "_query", return_value=("%PATH% x", kind)):
                self.assertEqual(windows_user_value(CONTACT_ENV), "%PATH% x")

    def test_an_unreadable_registry_is_no_value(self):
        with mock.patch.object(sys, "platform", "win32"), mock.patch.object(feed_contact, "_query", return_value=None):
            self.assertIsNone(windows_user_value(CONTACT_ENV))


if __name__ == "__main__":
    unittest.main()
