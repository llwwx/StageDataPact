import argparse
import json
import subprocess
from pathlib import Path, PurePosixPath


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], stderr=subprocess.PIPE)


def rel(value):
    p = PurePosixPath(value)
    if (
        p.is_absolute()
        or not p.parts
        or any(x in ("..", ".") for x in p.parts)
        or "\\" in value
        or ":" in value
    ):
        raise ValueError("repository relative POSIX path required")
    return p.as_posix()


def collect(root, prefix):
    prefix = rel(prefix).rstrip("/") + "/"
    rows = []
    for entry in git(root, "ls-files", "--stage", "-z").split(b"\0"):
        if not entry:
            continue
        meta, raw = entry.split(b"\t", 1)
        path = raw.decode("utf8")
        mode, oid, stage = meta.decode().split()
        if not path.startswith(prefix):
            continue
        if stage != "0" or mode not in ("100644", "100755"):
            raise ValueError("unmerged or nonregular staged entry: " + path)
        rows.append({"path": path, "blob": oid, "mode": mode})
    return {"version": 1, "prefix": prefix[:-1], "files": sorted(rows, key=lambda r: r["path"])}


def verify(root, prefix, manifest):
    manifest = rel(manifest)
    expected = collect(root, prefix)
    if manifest.startswith(expected["prefix"] + "/"):
        raise ValueError("manifest must be outside prefix")
    actual = json.loads(git(root, "show", ":" + manifest))
    return expected == actual, expected, actual


def main(argv=None):
    a = argparse.ArgumentParser()
    a.add_argument("--prefix", default="data")
    a.add_argument("--manifest", default="data-index.json")
    a.add_argument("--write", action="store_true")
    ns = a.parse_args(argv)
    try:
        root = Path(git(Path.cwd(), "rev-parse", "--show-toplevel").decode().strip())
        manifest = rel(ns.manifest)
        if ns.write:
            obj = collect(root, ns.prefix)
            if manifest.startswith(obj["prefix"] + "/"):
                raise ValueError("manifest inside prefix")
            dest = (root / manifest).resolve()
            if not dest.is_relative_to(root.resolve()):
                raise ValueError("unsafe destination")
            dest.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf8")
            print("wrote staged inventory", len(obj["files"]))
            return 0
        ok, expected, _ = verify(root, ns.prefix, manifest)
        print(
            "PASS" if ok else "REVIEW: staged dataset or manifest differs", len(expected["files"])
        )
        return 0 if ok else 1
    except (ValueError, OSError, subprocess.CalledProcessError) as e:
        print("input error:", e)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
