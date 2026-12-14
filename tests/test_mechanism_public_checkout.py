"""The export protection in a public tree, on SYNTHETIC repositories only, so the public repository runs it too.

A public tree tracks nothing under release/ (the public export leaves that folder out). There ``hold_verdict`` answers
"public", never "excluded", while the tree holds no graph content, tracked or not; graph content there fails, by
name. The private rules (the export manifest and its tool) are tested in the private export protection module."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from second_order import mechanism_graph as mg

ENTITIES = "content/mechanism-graph/entities.json"  # a private path: the graph content folder
VIEW_FIXTURE = "frontend/tests/fixtures/mechanism-graph-SYNTHETIC.json"  # a private path: the view fixtures
PRIVATE_TEST = "tests/test_mechanism_SYNTHETIC_private.py"
RENAMED_VIEW = "content/other/SYNTHETIC.json"


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=SYNTHETIC", "-c", "user.email=synthetic@example.invalid",
                    "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


class APublicCheckout(unittest.TestCase):
    """A SYNTHETIC public tree: other.txt only, nothing under release/."""

    def setUp(self):
        self.repo = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.repo, True)
        git(self.repo, "init", "-q", "-b", "main")
        write(self.repo / "other.txt", "SYNTHETIC\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "SYNTHETIC public main")

    def commit(self, path, text='{"SYNTHETIC": true}\n'):
        write(self.repo / path, text)
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", f"SYNTHETIC {path}")

    def test_without_graph_content_it_is_public_never_excluded(self):
        verdict, why = mg.hold_verdict(self.repo)
        self.assertEqual(verdict, "public", why)
        self.assertNotIn("excluded", why)
        self.assertEqual(mg.EXPORT_STATES["public"], "public checkout")

    def test_graph_content_in_a_public_checkout_fails_by_name(self):
        for path, text in ((ENTITIES, '{"SYNTHETIC": true}\n'),
                           (VIEW_FIXTURE, '{"SYNTHETIC": true}\n'),
                           (PRIVATE_TEST, "SYNTHETIC = True\n"),
                           (RENAMED_VIEW, '{"view_version": "mechanism-graph-view-0.1"}\n')):  # a private format
            with self.subTest(path=path):
                self.commit(path, text)
                verdict, why = mg.hold_verdict(self.repo)
                self.assertEqual(verdict, "fail", why)
                self.assertIn(path, why)
                git(self.repo, "rm", "-q", path)
                git(self.repo, "commit", "-q", "-m", "SYNTHETIC remove")

    def test_untracked_graph_content_in_a_public_checkout_fails_by_name(self):
        for path in (ENTITIES, VIEW_FIXTURE, PRIVATE_TEST):
            with self.subTest(path=path):
                write(self.repo / path, '{"SYNTHETIC": true}\n')  # copied in, never added
                verdict, why = mg.hold_verdict(self.repo)
                self.assertEqual(verdict, "fail", why)
                self.assertIn(path, why)
                (self.repo / path).unlink()
        self.assertEqual(mg.hold_verdict(self.repo)[0], "public")

    def test_an_empty_release_folder_is_still_a_public_tree(self):
        (self.repo / "release").mkdir()  # what a staged export leaves behind: the folder, nothing tracked in it
        verdict, why = mg.hold_verdict(self.repo)
        self.assertEqual(verdict, "public", why)

    def test_a_tracked_export_manifest_makes_it_a_private_checkout(self):
        write(self.repo / "release" / "public-export.json", json.dumps({"exclude": []}) + "\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", "SYNTHETIC manifest")
        try:
            verdict, why = mg.hold_verdict(self.repo)
        except mg.GraphRefused as refusal:  # a tree without the export tool cannot judge it: refused, fails closed
            self.assertIn("export tool", refusal.message)
            return
        self.assertNotEqual(verdict, "public", why)  # judged by the private rules, never waved through as public


if __name__ == "__main__":
    unittest.main()
