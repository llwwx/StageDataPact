import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from stagedatapact import collect, verify


class TestIndex(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.g("init", "-q")
        (self.root / "data").mkdir()
        (self.root / "data/a.txt").write_text("one")
        self.g("add", "data")
        (self.root / "data-index.json").write_text(json.dumps(collect(self.root, "data")))
        self.g("add", "data-index.json")

    def tearDown(self):
        self.tmp.cleanup()

    def g(self, *a):
        subprocess.check_call(["git", "-C", str(self.root), *a])

    def test_clean(self):
        self.assertTrue(verify(self.root, "data", "data-index.json")[0])

    def test_worktree_not_index(self):
        (self.root / "data/a.txt").write_text("two")
        self.assertTrue(verify(self.root, "data", "data-index.json")[0])
        self.g("add", "data")
        self.assertFalse(verify(self.root, "data", "data-index.json")[0])

    def test_missing(self):
        self.g("rm", "-f", "data/a.txt")
        self.assertFalse(verify(self.root, "data", "data-index.json")[0])

    def test_manifest_outside(self):
        with self.assertRaises(ValueError):
            verify(self.root, "data", "data/a.txt")
