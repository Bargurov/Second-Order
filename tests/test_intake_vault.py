"""Synthetic records only. Every writable vault lives in a new temporary directory."""

import hashlib
import os
from pathlib import Path
import stat
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from second_order import intake_vault as vault


FIRST = ({"previous": "opaque", "text": [True, None, "שלום"]}, b"\xff\x00\r\n", "ראשון\r\n")
SECOND = ({"record": 2}, b"source", "second")
THIRD = ({"record": 3}, b"other", "third")


class IntakeVaultTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.root = self.folder / "חלון"

    def snapshot(self):
        return {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.root.iterdir()}

    def refused(self, root):
        for operation, args in [(vault.validate_root, ()), (vault.read, ()), (vault.append, THIRD)]:
            with self.assertRaises(vault.VaultError) as error:
                operation(root, *args)
            self.assertNotIn(str(root), str(error.exception))
            self.assertNotIn("opaque", str(error.exception))

    def test_missing_and_empty_reads_never_write(self):
        vault.validate_root(self.root)
        self.assertEqual(vault.read(self.root), [])
        self.assertFalse(self.root.exists())
        self.root.mkdir()
        self.assertEqual(vault.read(self.root), [])
        self.assertEqual(self.snapshot(), {})

    def test_byte_exact_ordered_records_and_read_only_verification(self):
        first = vault.append(self.root, *FIRST, expected_count=0)
        self.assertRegex(first, r"^[0-9a-f]{64}$")
        original = self.snapshot()["00000001.json"]
        second = vault.append(self.root, *SECOND, expected_count=1)
        self.assertNotEqual(second, first)
        before = self.snapshot()
        self.assertEqual(before["00000001.json"], original)
        self.assertEqual(vault.read(self.root), [FIRST, SECOND])
        vault.validate_root(self.root)
        self.assertEqual(self.snapshot(), before)

    def test_duplicate_metadata_and_stale_decision_never_change_vault(self):
        vault.append(self.root, *FIRST)
        before = self.snapshot()
        with self.assertRaises(vault.VaultError):
            vault.append(self.root, dict(reversed(list(FIRST[0].items()))), *SECOND[1:])
        with self.assertRaises(vault.VaultError):
            vault.append(self.root, *SECOND, expected_count=0)
        self.assertEqual(before, self.snapshot())

    def test_non_json_and_lossy_values_fail_before_creating_root(self):
        for bad in ([1], {1: "x"}, {"bad": (1, 2)}, {"bad": float("inf")}, {"bad": "\ud800"}):
            with self.assertRaises(vault.VaultError):
                vault.append(self.root, bad, *FIRST[1:])
        self.assertFalse(self.root.exists())

    def test_unsafe_locations_and_mixed_folders(self):
        checkout = self.folder / "checkout"
        checkout.mkdir()
        (checkout / ".git").touch()
        for path in [
            Path(__file__).resolve().parent / "vault",
            checkout / "nested" / "vault",
            self.folder / ".ClAuDe" / "vault",
            self.folder / "other" / ".." / "vault",
        ]:
            self.refused(path)
            self.assertFalse(path.exists())
        self.root.mkdir()
        (self.root / "other").write_bytes(b"opaque")
        self.refused(self.root)
        self.assertEqual((self.root / "other").read_bytes(), b"opaque")

    def test_linked_ancestor(self):
        target = self.folder / "target"
        target.mkdir()
        try:
            self.root.symlink_to(target, target_is_directory=True)
        except OSError:
            self.skipTest("Creating symlinks needs additional privileges here")
        self.refused(self.root / "inside")
        self.assertEqual(list(target.iterdir()), [])

    def test_hard_linked_record(self):
        vault.append(self.root, *FIRST)
        record = self.root / "00000001.json"
        try:
            (self.folder / "copy").hardlink_to(record)
        except PermissionError:
            # Windows application sandboxes can deny creation even in the temp directory.
            self.refuse_with_stat(record, st_mode=stat.S_IFREG, st_nlink=2)
            return
        self.refused(self.root)

    def refuse_with_stat(self, target, **fields):
        real_lstat = Path.lstat

        def inspect(path):
            return SimpleNamespace(**fields) if path == target else real_lstat(path)

        with patch.object(Path, "lstat", inspect):
            self.refused(self.root)

    def test_directory_reparse_point(self):
        self.root.mkdir()
        self.refuse_with_stat(self.root, st_mode=stat.S_IFDIR, st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT)

    def test_ambiguous_keys_refused_even_under_matching_head(self):
        vault.append(self.root, *FIRST)
        path = self.root / "00000001.json"
        ambiguous = b'{"index":99,' + path.read_bytes()[1:]
        path.write_bytes(ambiguous)
        (self.root / "intake.head").write_bytes(hashlib.sha256(ambiguous).hexdigest().encode() + b"\n")
        self.refused(self.root)

    def test_gaps_truncation_foreign_files_and_tampered_hashes(self):
        for number, name in enumerate(
            ["00000001.json", "00000002.json", "intake.head", "extra", "partial", "head", "payload", "trailing"]
        ):
            with self.subTest(name=name):
                self.root = self.folder / str(number)
                vault.append(self.root, *FIRST)
                vault.append(self.root, *SECOND)
                last = self.root / "00000002.json"
                if name == "extra":
                    (self.root / "unexpected").touch()
                elif name == "partial":
                    last.write_bytes(last.read_bytes()[:10])
                elif name == "head":
                    (self.root / "intake.head").write_bytes(b"0" * 64 + b"\n")
                elif name == "payload":
                    last.write_bytes(last.read_bytes().replace(b"second", b"change"))
                elif name == "trailing":
                    last.write_bytes(last.read_bytes() + b" ")
                else:
                    (self.root / name).unlink()
                before = self.snapshot()
                self.refused(self.root)
                self.assertEqual(before, self.snapshot())

    def test_splicing_a_valid_prefix_breaks_the_chain(self):
        other = self.folder / "other"
        vault.append(self.root, *FIRST)
        vault.append(self.root, *SECOND)
        vault.append(other, *THIRD)
        (self.root / "00000001.json").write_bytes((other / "00000001.json").read_bytes())
        self.refused(self.root)

    def test_interrupted_append_preserves_prior_entries_and_fails_closed(self):
        vault.append(self.root, *FIRST)
        before = self.snapshot()
        with patch.object(os, "replace", side_effect=PermissionError("opaque")):
            with self.assertRaises(vault.VaultError) as error:
                vault.append(self.root, *SECOND)
        self.assertNotIn("opaque", str(error.exception))
        after = self.snapshot()
        for name in before:
            self.assertEqual(before[name], after[name])
        self.refused(self.root)

    def test_concurrent_writer_wins_the_next_slot_without_overwrite(self):
        vault.append(self.root, *FIRST)
        real_open = os.open

        def interleave(path, flags, *args, **kwargs):
            if Path(path).name == "00000002.json":
                with patch.object(os, "open", real_open):
                    vault.append(self.root, *THIRD, expected_count=1)
            return real_open(path, flags, *args, **kwargs)

        with patch.object(os, "open", interleave):
            with self.assertRaises(vault.VaultError):
                vault.append(self.root, *SECOND, expected_count=1)
        self.assertEqual(vault.read(self.root), [FIRST, THIRD])
