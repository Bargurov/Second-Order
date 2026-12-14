"""First use of the persistent market lock must not race with a byte write."""

import os
from pathlib import Path
import tempfile
import unittest

from second_order.context_lock import BundleBusy, bundle_write_lock


class FirstUseTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.bundle = Path(tmp.name) / "market"
        self.sidecar = self.bundle.with_name(".market.lock")

    def test_empty_sidecar_is_usable_without_writing_any_content(self):
        with bundle_write_lock(self.bundle):
            self.assertEqual(self.sidecar.stat().st_size, 0)
            with self.assertRaises(BundleBusy), bundle_write_lock(self.bundle):
                self.fail("concurrent access")
        with bundle_write_lock(self.bundle):
            self.assertEqual(self.sidecar.stat().st_size, 0)

    def test_existing_sidecar_remains_compatible_and_releases_after_exception(self):
        self.sidecar.write_bytes(b"\0")
        with self.assertRaisesRegex(ValueError, "abort"), bundle_write_lock(self.bundle):
            raise ValueError("abort")
        with bundle_write_lock(self.bundle):
            with self.assertRaises(BundleBusy), bundle_write_lock(self.bundle):
                self.fail("concurrent access")
        self.assertEqual(self.sidecar.read_bytes(), b"\0")

    @unittest.skipUnless(os.name == "nt", "Windows mandatory byte-range lock")
    def test_contender_with_a_locked_empty_range_gets_busy_instead_of_permission_error(self):
        import msvcrt

        with self.sidecar.open("a+b") as holder:
            holder.seek(0)
            msvcrt.locking(holder.fileno(), msvcrt.LK_NBLCK, 1)
            try:
                with self.assertRaises(BundleBusy), bundle_write_lock(self.bundle):
                    self.fail("writer entered another writer's first-use transaction")
            finally:
                holder.seek(0)
                msvcrt.locking(holder.fileno(), msvcrt.LK_UNLCK, 1)
        self.assertEqual(self.sidecar.stat().st_size, 0)
