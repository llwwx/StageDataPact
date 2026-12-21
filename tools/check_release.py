"""Smoke the installed executable in a fresh Git repository."""

import shutil
import subprocess
import tempfile
from pathlib import Path

exe = shutil.which("stagedatapact")
if not exe:
    raise SystemExit("installed CLI not found")
with tempfile.TemporaryDirectory() as d:
    root = Path(d)

    def run(args, expected=0):
        p = subprocess.run(args, cwd=root, capture_output=True, text=True, encoding="utf-8")
        if p.returncode != expected:
            raise SystemExit(p.stderr or p.stdout or f"unexpected exit {p.returncode}")

    run(["git", "init", "-q"])
    (root / "data").mkdir()
    item = root / "data" / "a.txt"
    item.write_text("one", encoding="utf-8")
    run(["git", "add", "data"])
    run([exe, "--write"])
    run(["git", "add", "data-index.json"])
    run([exe])
    item.write_text("two", encoding="utf-8")
    run(["git", "add", "data"])
    run([exe], expected=1)
print("Installed CLI: staged inventory written, accepted and rejected after change")
