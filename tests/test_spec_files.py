"""The specification kept as files (second_order/spec_files.py): one file per release entry, one per section.

SPEC.md was one file that every slice edited at line 1 and line 3. It is now an index: the release entries live in
spec/changes/ (named by version) and the sections in spec/sections/ (ordered by a four-digit prefix). These tests show
that splitting a specification and assembling it again gives back the same bytes, that the files keep their order,
and that a fault in a file (CRLF, a stray blank line, an entry naming another version) is named, not passed over.
"""
import contextlib
import io
from pathlib import Path
import subprocess
import tempfile
import unittest

from second_order.spec_files import (NUMBERED_NAME, ROOT, TITLE_BASE, SpecError, against, assemble, assemble_files,
                                     check_tree, main, ordered, parse_version, problems, split_text)

BASE = "# Demo — specification"
AT_SPLIT = ["0.3", "0.4", "0.5"] + ["0.5.%d" % n for n in range(1, 85)]  # the 87 entries SPEC.md held at 0ab4a1af
DEMO = ("# Demo — specification 0.2.1\n\nChanges in 0.2.1 (a): one\ntwo.\n\nChanges in 0.2 (b): three.\n\n"
        "Changes in 0.1 (c): four.\n\n## Alpha\n\nAlpha text.\n\n- item\n\n## Beta\n\nBeta text.\n\n## Gamma\n\nGamma.\n")


def encoded(files):
    return {path: text.encode("utf-8") for path, text in files.items()}


class Synthetic(unittest.TestCase):
    def test_split_names_and_title(self):
        split = split_text(DEMO)
        self.assertEqual(split.title, "# Demo — specification 0.2.1")
        self.assertEqual(sorted(split.files), ["changes/0.1.md", "changes/0.2.1.md", "changes/0.2.md",
                                               "sections/0100-alpha.md", "sections/0200-beta.md",
                                               "sections/0300-gamma.md"])
        self.assertEqual(split.restored, [])
        self.assertEqual(split.files["sections/0100-alpha.md"], "## Alpha\n\nAlpha text.\n\n- item\n")
        self.assertEqual(split.files["changes/0.2.1.md"], "Changes in 0.2.1 (a): one\ntwo.\n")

    def test_round_trip_is_byte_exact(self):
        self.assertEqual(assemble_files(BASE, split_text(DEMO).files), DEMO)

    def test_version_order(self):
        paths = ["changes/0.4.md", "changes/0.5.9.md", "changes/0.5.md", "changes/0.5.10.md", "changes/next-b.md",
                 "changes/0.5.1.md", "changes/next-a.md", "sections/0200-b.md", "sections/0100-a.md"]
        self.assertEqual(ordered(paths), ["changes/next-a.md", "changes/next-b.md", "changes/0.5.10.md",
                                          "changes/0.5.9.md", "changes/0.5.1.md", "changes/0.5.md", "changes/0.4.md",
                                          "sections/0100-a.md", "sections/0200-b.md"])

    def test_missing_boundary_is_restored_and_named(self):
        glued = DEMO.replace("two.\n\nChanges in 0.2 (", "two.\nChanges in 0.2 (")
        split = split_text(glued)
        self.assertEqual(split.files, split_text(DEMO).files)
        self.assertEqual(split.restored, ["line 5: blank line restored before Changes in 0.2"])
        self.assertEqual(assemble_files(BASE, split.files), DEMO)

    def test_unnumbered_entry_sits_on_top_and_title_keeps_number(self):
        files = dict(split_text(DEMO).files)
        files["changes/next-x.md"] = "Changes in 0.2.x (d): five.\n"
        text = assemble_files(BASE, files)
        self.assertTrue(text.startswith("# Demo — specification 0.2.1\n\nChanges in 0.2.x (d): five.\n\n"
                                        "Changes in 0.2.1 (a)"))

    def test_unnumbered_names_come_from_existing(self):
        files = dict(split_text(DEMO).files)
        files["changes/next-call-record.md"] = "Changes in 0.2.x (d): five.\n"
        again = split_text(assemble_files(BASE, files), existing=files)
        self.assertEqual(again.files, files)
        self.assertEqual(sorted(split_text(assemble_files(BASE, files)).files)[0], "changes/0.1.md")
        self.assertIn("changes/next-1.md", split_text(assemble_files(BASE, files)).files)

    def test_clean_files_have_no_problems(self):
        self.assertEqual(problems(encoded(split_text(DEMO).files)), [])

    def test_problems(self):
        clean = split_text(DEMO).files
        cases = {
            "CRLF": {**encoded(clean), "sections/0200-beta.md": b"## Beta\r\n\r\nBeta text.\r\n"},
            "blank line at its end": {**encoded(clean), "sections/0200-beta.md": b"## Beta\n\nBeta text.\n\n"},
            "doubled blank line": {**encoded(clean), "sections/0200-beta.md": b"## Beta\n\n\nBeta text.\n"},
            "names 0.3": {**encoded(clean), "changes/0.2.md": b"Changes in 0.3 (b): three.\n"},
            "duplicate version": {**encoded(clean), "changes/0.02.md": b"Changes in 0.02 (b): again.\n"},
            "duplicate section prefix 0200": {**encoded(clean), "sections/0200-beta-two.md": b"## Beta two\n"},
            "one ## line": {**encoded(clean), "sections/0200-beta.md": b"## Beta\n\n## Delta\n"},
            "name": {**encoded(clean), "sections/beta.md": b"## Beta\n"},
            "unnumbered": {**encoded(clean), "changes/next-x.md": b"Changes in 0.2.1 (d): five.\n"},
        }
        for words, raw in cases.items():
            with self.subTest(words):
                found = problems(raw)
                self.assertTrue(any(words in line for line in found), found)

    def test_split_errors(self):
        cases = {
            "line 20": DEMO.replace("Beta text.\n", "Beta text.\n\n"),
            "line 15": DEMO.replace("- item\n\n## Beta", "- item\n## Beta"),
            "line 22": DEMO[:-1],
        }
        for where, text in cases.items():
            with self.subTest(where):
                with self.assertRaises(SpecError) as caught:
                    split_text(text)
                self.assertIn(where, str(caught.exception))

    def test_existing_names_kept_and_midpoint_given(self):
        existing = split_text(DEMO).files
        grown = DEMO.replace("## Gamma", "## Beta two\n\nMore.\n\n## Gamma")
        names = sorted(p for p in split_text(grown, existing=existing).files if p.startswith("sections/"))
        self.assertEqual(names, ["sections/0100-alpha.md", "sections/0200-beta.md", "sections/0250-beta-two.md",
                                 "sections/0300-gamma.md"])
        crowded = {("sections/0201-gamma.md" if p == "sections/0300-gamma.md" else p): t for p, t in existing.items()}
        with self.assertRaises(SpecError) as caught:
            split_text(grown, existing=crowded)
        self.assertIn("no free prefix", str(caught.exception))
        moved = DEMO.replace("## Beta\n\nBeta text.\n\n## Gamma\n\nGamma.\n", "## Gamma\n\nGamma.\n\n## Beta\n\nBeta text.\n")
        with self.assertRaises(SpecError) as caught:
            split_text(moved, existing=existing)
        self.assertIn("order", str(caught.exception))

    def test_unnumbered_fallback_names_never_collide(self):
        existing = {**split_text(DEMO).files, "changes/next-2.md": "Changes in 0.2.x (x): old.\n"}
        text = DEMO.replace("\n\nChanges in 0.2.1 (",
                            "\n\nChanges in 0.2.x (d): first: A.\n\nChanges in 0.2.x (e): second: B.\n\nChanges in 0.2.1 (", 1)
        files = split_text(text, existing=existing).files
        unnumbered = {p: t for p, t in files.items() if p.startswith("changes/next-")}
        self.assertEqual(sorted(unnumbered.values()), ["Changes in 0.2.x (d): first: A.\n",
                                                       "Changes in 0.2.x (e): second: B.\n"])
        self.assertEqual(assemble_files(BASE, files), text)

    def test_against_names_a_moved_section(self):
        files = {("sections/0150-gamma.md" if p == "sections/0300-gamma.md" else p): t
                 for p, t in split_text(DEMO).files.items()}
        identical, report = against(assemble_files(BASE, files), DEMO)
        self.assertFalse(identical)
        self.assertIn("  != Gamma | original: Beta", report)

    def test_against_names_swapped_entries(self):
        swapped = DEMO.replace("Changes in 0.2 (b): three.\n\nChanges in 0.1 (c): four.\n",
                               "Changes in 0.1 (c): four.\n\nChanges in 0.2 (b): three.\n")
        identical, report = against(assemble_files(BASE, split_text(DEMO).files), swapped)
        self.assertFalse(identical)
        self.assertIn("  != 0.2 | original: 0.1", report)


def run(argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main([str(a) for a in argv])
    return code, out.getvalue()


def make_root(root):
    """A repository-like folder: the index and the spec folder of DEMO, written byte for byte."""
    (root / "SPEC.md").write_bytes(b"# Demo \xe2\x80\x94 specification\n\nThe index.\n")
    for path, text in split_text(DEMO).files.items():
        (root / "spec" / path).parent.mkdir(parents=True, exist_ok=True)
        (root / "spec" / path).write_bytes(text.encode("utf-8"))
    return root


class CommandLine(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="spec-files-"))
        self.addCleanup(lambda: __import__("shutil").rmtree(self.tmp, ignore_errors=True))

    def test_split_writes_bytes_and_refuses_a_full_folder(self):
        source = self.tmp / "demo.md"
        source.write_bytes(DEMO.encode("utf-8"))
        code, _ = run(["split", source, "--into", self.tmp / "out"])
        self.assertEqual(code, 0)
        written = {p.relative_to(self.tmp / "out").as_posix(): p.read_bytes()
                   for p in (self.tmp / "out").rglob("*") if p.is_file()}
        self.assertEqual(written, encoded(split_text(DEMO).files))
        self.assertFalse(any(b"\r" in data for data in written.values()))
        code, output = run(["split", source, "--into", self.tmp / "out"])
        self.assertEqual(code, 2)
        self.assertIn("already holds files", output)

    def test_split_names_from_keeps_names(self):
        make_root(self.tmp)
        grown = self.tmp / "grown.md"
        grown.write_bytes(DEMO.replace("## Gamma", "## Beta two\n\nMore.\n\n## Gamma").encode("utf-8"))
        code, _ = run(["split", grown, "--into", self.tmp / "out", "--names-from", self.tmp / "spec"])
        self.assertEqual(code, 0)
        self.assertTrue((self.tmp / "out" / "sections" / "0250-beta-two.md").is_file())

    def test_assemble_out_equals_the_text(self):
        make_root(self.tmp)
        code, _ = run(["assemble", "--root", self.tmp, "--out", self.tmp / "whole.md"])
        self.assertEqual(code, 0)
        self.assertEqual((self.tmp / "whole.md").read_bytes(), DEMO.encode("utf-8"))

    def test_check_reports_problems(self):
        make_root(self.tmp)
        self.assertEqual(run(["check", "--root", self.tmp])[0], 0)
        (self.tmp / "spec" / "sections" / "0200-beta.md").write_bytes(b"## Beta\r\n\r\nBeta text.\r\n")
        code, output = run(["check", "--root", self.tmp])
        self.assertEqual(code, 1)
        self.assertIn("sections/0200-beta.md", output)

    def test_check_rejects_a_version_on_the_index_line(self):
        make_root(self.tmp)
        (self.tmp / "SPEC.md").write_bytes(b"# Demo \xe2\x80\x94 specification 0.2.2\n\nThe index.\n")
        code, output = run(["check", "--root", self.tmp])
        self.assertEqual(code, 1)
        self.assertIn("SPEC.md", output)
        self.assertIn("version", output)

    def test_check_names_a_file_outside_changes_and_sections(self):
        make_root(self.tmp)
        (self.tmp / "spec" / "next-call-record.md").write_bytes(b"Changes in 0.2.x (d): five.\n")
        (self.tmp / "spec" / "change").mkdir()
        (self.tmp / "spec" / "change" / "next-x.md").write_bytes(b"Changes in 0.2.x (e): six.\n")
        code, output = run(["check", "--root", self.tmp])
        self.assertEqual(code, 1)
        self.assertIn("next-call-record.md", output)
        self.assertIn("change/next-x.md", output)

    def test_names_from_a_folder_without_changes_or_sections_is_an_error(self):
        make_root(self.tmp)
        code, output = run(["split", self.tmp / "SPEC.md", "--into", self.tmp / "out", "--names-from", self.tmp])
        self.assertEqual(code, 2)
        self.assertIn("changes/", output)
        self.assertFalse((self.tmp / "out").exists())

    def test_check_against_git(self):
        def git(*args):
            subprocess.run(["git", "-C", str(self.tmp), "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                            "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)
        git("init", "-q")
        (self.tmp / "SPEC.md").write_bytes(DEMO.replace("two.\n\nChanges in 0.2 (", "two.\nChanges in 0.2 (")
                                           .encode("utf-8"))
        git("add", "SPEC.md")
        git("commit", "-q", "-m", "whole")
        make_root(self.tmp)
        code, output = run(["check", "--root", self.tmp, "--against", "HEAD"])
        self.assertEqual(code, 0, output)
        self.assertIn("identical", output)
        self.assertIn("restored: line 5: blank line restored before Changes in 0.2", output)
        self.assertIn("= Beta", output)
        (self.tmp / "spec" / "sections" / "0200-beta.md").write_bytes(b"## Beta\n\nBeta text, edited.\n")
        code, output = run(["check", "--root", self.tmp, "--against", "HEAD"])
        self.assertEqual(code, 1)
        self.assertIn("'## Beta'", output)
        code, output = run(["check", "--root", self.tmp, "--against", "nosuchref"])
        self.assertEqual(code, 2)
        self.assertEqual(len(output.strip().splitlines()), 1, output)


class RealTree(unittest.TestCase):
    """The repository's own specification: SPEC.md is the index, spec/ holds the text."""

    def test_tree_has_no_problems(self):
        self.assertEqual(check_tree(ROOT), [])

    def test_every_entry_from_the_split_survives(self):
        missing = [v for v in AT_SPLIT if not (ROOT / "spec" / "changes" / ("%s.md" % v)).is_file()]
        self.assertEqual(missing, [])

    def test_title_carries_the_newest_number(self):
        labels = [m.group(1) for m in (NUMBERED_NAME.fullmatch("changes/" + p.name)
                                       for p in (ROOT / "spec" / "changes").iterdir()) if m]
        newest = max(labels, key=parse_version)
        self.assertEqual(assemble(ROOT).split("\n", 1)[0], "%s %s" % (TITLE_BASE, newest))

    def test_index_first_line(self):
        self.assertEqual((ROOT / "SPEC.md").read_bytes().decode("utf-8").split("\n", 1)[0], TITLE_BASE)


if __name__ == "__main__":
    unittest.main()
