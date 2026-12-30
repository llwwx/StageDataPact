import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from stagedatapact import collect, diff_inventory, verify, write_manifest


class InventoryDiff(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.git("init", "-q")
        (self.root / "data").mkdir()
        for name in ("a.txt", "b.txt"):
            (self.root / "data" / name).write_bytes(b"one")
        self.git("add", "data")
        self.receipt = collect(self.root, "data")
        write_manifest(self.root, "data-index.json", self.receipt)
        self.git("add", "data-index.json")

    def git(self, *args):
        subprocess.run(["git", *args], check=True, cwd=self.root, capture_output=True)

    def diff(self):
        _, expected, actual = verify(self.root, "data", "data-index.json")
        return diff_inventory(expected, actual)

    def test_staged_changes_but_no_unstaged_bytes(self):
        (self.root / "data/a.txt").write_bytes(b"two")
        self.assertTrue(self.diff()["match"])
        self.git("add", "data")
        self.git("update-index", "--chmod=+x", "data/a.txt")
        self.git("rm", "-f", "data/b.txt")
        (self.root / "data/new x").write_bytes(b"one")
        self.git("add", "data/new x")
        self.assertEqual(
            self.diff(),
            dict(
                match=False,
                added=["data/new x"],
                removed=["data/b.txt"],
                modified=[dict(path="data/a.txt", fields=["blob", "mode"])],
                manifest_fields=[],
            ),
        )

    def test_pure_metadata_changes(self):
        actual = copy.deepcopy(self.receipt)
        actual["version"] = 2
        actual["extra"] = None
        actual["files"].reverse()
        result = diff_inventory(self.receipt, actual)
        self.assertEqual(result["modified"], [])
        self.assertEqual(result["manifest_fields"], ["extra", "version", "files_order"])

    def test_malformed_entries_and_duplicates(self):
        for patch in (
            {"path": "data/../secret"},
            {"blob": "abc"},
            {"mode": "120000"},
            {"extra": 1},
            {"path": "other/x"},
        ):
            bad = copy.deepcopy(self.receipt)
            bad["files"][0].update(patch)
            with self.assertRaises(ValueError):
                diff_inventory(self.receipt, bad)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            diff_inventory(self.receipt, dict(self.receipt, files=self.receipt["files"] * 2))

    def test_mode_only_and_read_only_cli(self):
        self.git("update-index", "--chmod=+x", "data/a.txt")
        p = self.root / "data-index.json"
        p.write_bytes(b"unstaged review")
        script = Path(__file__).resolve().parents[1] / "stagedatapact.py"
        result = subprocess.run(
            [sys.executable, str(script), "--diff"], cwd=self.root, capture_output=True
        )
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(
            json.loads(result.stdout)["modified"], [dict(path="data/a.txt", fields=["mode"])]
        )
        self.assertEqual(p.read_bytes(), b"unstaged review")

    def test_sha256_git_object_ids(self):
        item = copy.deepcopy(self.receipt)
        item["files"][0]["blob"] = "a" * 64
        self.assertTrue(diff_inventory(item, item)["match"])
