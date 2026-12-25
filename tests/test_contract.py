"""End-to-end CLI checks and edge cases for stagedatapact."""

import io
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from stagedatapact import collect, main, rel, verify, write_manifest

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"


def cli(*args, cwd=ROOT):
    return subprocess.run(
        [sys.executable, str(ROOT / "stagedatapact.py"), *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
    )


class TestCLI(unittest.TestCase):
    def test_version_and_module_entry(self):
        direct = cli("--version")
        module = subprocess.run(
            [sys.executable, "-m", "stagedatapact", "--version"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf8",
            timeout=60,
        )
        for result in (direct, module):
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), "stagedatapact 0.1.0")

    def test_usage_error(self):
        result = cli("--invalid-option")
        self.assertEqual(result.returncode, 2)
        self.assertIn("usage:", result.stderr.lower())

    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)

    def git(self, *args):
        return subprocess.check_output(["git", "-C", str(self.root), *args], stderr=subprocess.PIPE)

    def populate(self):
        self.git("init", "-q")
        (self.root / "data").mkdir()
        for name in ("z.txt", "a space.txt", "b.txt"):
            (self.root / "data" / name).write_text(name, encoding="utf8")
        self.git("add", "data")

    def test_inventory_sorting_and_file_modes(self):
        self.populate()
        obj = collect(self.root, "data/")
        self.assertEqual(
            [x["path"] for x in obj["files"]], ["data/a space.txt", "data/b.txt", "data/z.txt"]
        )
        write_manifest(self.root, "data-index.json", obj)
        self.git("add", "data-index.json")
        self.assertTrue(verify(self.root, "data", "data-index.json")[0])
        self.git("update-index", "--chmod=+x", "data/z.txt")
        self.assertFalse(verify(self.root, "data", "data-index.json")[0])

    def test_reject_nonregular_data_and_unmerged_files(self):
        self.populate()
        item = collect(self.root, "data")["files"][0]
        self.git("update-index", "--cacheinfo", f"120000,{item['blob']},{item['path']}")
        with self.assertRaisesRegex(ValueError, "nonregular"):
            collect(self.root, "data")

    def test_paths_must_be_relative_to_checkout(self):
        for value in (
            "",
            ".",
            "./file",
            "a//b",
            "../escape",
            "C:/foo",
            "data\\file",
            ".git/config",
            "a/.GIT/b",
            None,
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                rel(value)
        obj = {"prefix": "data", "files": [], "version": 1}
        for dest in ("data", "data/index.json", ".git/config", "../index"):
            with self.subTest(dest=dest), self.assertRaises(ValueError):
                write_manifest(self.root, dest, obj)

    def test_invalid_staged_manifest(self):
        self.populate()
        for obj in ["null", "[]", '{"version":NaN}', '{"version":Infinity}', '{"version":1.0}']:
            (self.root / "data-index.json").write_text(obj, encoding="utf8")
            self.git("add", "data-index.json")
            with self.assertRaises(ValueError):
                verify(self.root, "data", "data-index.json")

    def test_cli_write_and_stage_are_distinct(self):
        self.populate()
        result = cli("--write", cwd=self.root)
        self.assertEqual(result.stdout.strip(), "wrote staged inventory 3")
        self.assertEqual(cli(cwd=self.root).returncode, 2)
        self.git("add", "data-index.json")
        self.assertEqual(cli(cwd=self.root).stdout.strip(), "PASS 3")
        self.git("rm", "-f", "data/z.txt")
        self.assertEqual(cli(cwd=self.root).returncode, 1)
        with (
            patch("stagedatapact.Path.cwd", return_value=self.root),
            redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(main([]), 1)
            self.assertEqual(main(["--write"]), 0)
            self.assertEqual(main(["--manifest", ".git/config"]), 2)

    def test_directory_manifest_and_unsafe_destination(self):
        obj = {"version": 1, "files": [], "prefix": "data"}
        (self.root / "inventory").mkdir()
        with self.assertRaisesRegex(ValueError, "regular file"):
            write_manifest(self.root, "inventory", obj)
        with self.assertRaisesRegex(ValueError, "inside prefix"):
            write_manifest(self.root, "data/index.json", obj)

    def test_failed_replacement_preserves_reviewed_content(self):
        dest = self.root / "reviewed.json"
        dest.write_bytes(b"reviewed")
        obj = {"version": 1, "files": [], "prefix": "data"}
        with (
            patch("stagedatapact.os.replace", side_effect=OSError("busy")),
            self.assertRaises(OSError),
        ):
            write_manifest(self.root, dest.name, obj)
        self.assertEqual(dest.read_bytes(), b"reviewed")
        self.assertEqual(list(self.root.iterdir()), [dest])

    def test_unmerged_stages_are_rejected(self):
        self.populate()
        oid = self.git("rev-parse", ":data/b.txt").decode().strip()
        self.git("update-index", "--force-remove", "data/b.txt")
        subprocess.run(
            ["git", "-C", str(self.root), "update-index", "--index-info"],
            check=True,
            input=f"100644 {oid} 2\tdata/b.txt\n".encode(),
        )
        with self.assertRaisesRegex(ValueError, "unmerged"):
            collect(self.root, "data")
