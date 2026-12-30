"""Reproduce a staged byte change without touching the current repository."""

import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory


def main():
    script = Path(__file__).resolve().parents[1] / "stagedatapact.py"
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        (root / "data").mkdir()
        sample = root / "data/a.txt"
        sample.write_bytes(b"one")
        subprocess.run(["git", "add", "data"], cwd=root, check=True)
        subprocess.run(
            [sys.executable, str(script), "--write"], cwd=root, check=True, capture_output=True
        )
        subprocess.run(["git", "add", "data-index.json"], cwd=root, check=True)
        sample.write_bytes(b"two")
        subprocess.run(["git", "add", "data"], cwd=root, check=True)
        result = subprocess.run(
            [sys.executable, str(script), "--diff"], cwd=root, capture_output=True, text=True
        )
        if result.returncode != 1:
            raise SystemExit(result.stderr or result.stdout or "Expected a difference")
        report = json.loads(result.stdout)
        for row in report["modified"]:
            print(row["path"], "changed in the index:", ", ".join(row["fields"]))


if __name__ == "__main__":
    main()
