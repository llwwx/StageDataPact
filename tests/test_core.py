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

    def test_intent_to_add_is_not_staged_content(self):
        (self.root / "data/pending.txt").write_text("not staged")
        self.g("add", "-N", "data/pending.txt")
        with self.assertRaisesRegex(ValueError, "intent-to-add"):
            collect(self.root, "data")
        self.g("add", "data/pending.txt")
        self.assertEqual(len(collect(self.root, "data")["files"]), 2)

    def test_prefix_cannot_name_a_file(self):
        with self.assertRaisesRegex(ValueError, "must be a directory"):
            collect(self.root, "data/a.txt")

    def test_duplicate_manifest_key_and_bool_version(self):
        dest = self.root / "data-index.json"
        obj = collect(self.root, "data")
        dest.write_text(json.dumps(dict(obj, version=True)), encoding="utf8")
        self.g("add", "data-index.json")
        with self.assertRaisesRegex(ValueError, "invalid manifest version"):
            verify(self.root, "data", "data-index.json")
        dest.write_text('{"version":1,' + json.dumps(obj)[1:], encoding="utf8")
        self.g("add", "data-index.json")
        with self.assertRaisesRegex(ValueError, "duplicate manifest key"):
            verify(self.root, "data", "data-index.json")

    def test_write_cannot_overwrite_data_through_alias(self):
        from stagedatapact import write_manifest

        target = self.root / "data/a.txt"
        link = self.root / "alias.json"
        try:
            link.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks not available")
        with self.assertRaisesRegex(ValueError, "symlink"):
            write_manifest(self.root, "alias.json", collect(self.root, "data"))
        self.assertEqual(target.read_text(), "one")

    def test_write_replaces_hardlink_without_changing_data(self):
        from stagedatapact import write_manifest

        target = self.root / "data/a.txt"
        link = self.root / "alias.json"
        try:
            link.hardlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("hardlinks not available")
        obj = collect(self.root, "data")
        write_manifest(self.root, "alias.json", obj)
        self.assertEqual(target.read_text(), "one")
        self.assertEqual(json.loads(link.read_text()), obj)

    def test_reject_nonregular_manifest_even_with_valid_blob(self):
        oid = subprocess.check_output(
            ["git", "-C", str(self.root), "rev-parse", ":data-index.json"], text=True
        ).strip()
        self.g("update-index", "--cacheinfo", f"120000,{oid},data-index.json")
        with self.assertRaisesRegex(ValueError, "regular, merged"):
            verify(self.root, "data", "data-index.json")
