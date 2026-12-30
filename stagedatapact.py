import argparse
import json
import os
import re
import stat
import subprocess
import tempfile
from pathlib import Path, PurePosixPath


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], stderr=subprocess.PIPE)


def rel(value):
    if not isinstance(value, str):
        raise ValueError("string path required")
    p = PurePosixPath(value)
    if (
        p.is_absolute()
        or not p.parts
        or any(x in ("..", ".", "") or x.casefold() == ".git" for x in value.split("/"))
        or "\\" in value
        or ":" in value
        or "\0" in value
    ):
        raise ValueError("repository relative POSIX path required")
    return p.as_posix()


def entries(root):
    for entry in git(root, "ls-files", "--stage", "-z").split(b"\0"):
        if entry:
            meta, raw = entry.split(b"\t", 1)
            mode, oid, stage = meta.decode().split()
            yield raw.decode("utf8"), mode, oid, stage


def intent_to_add(root):
    # Git's index inventory also contains placeholder empty blobs created by
    # git add -N. Those blobs are not part of the next commit.
    def additions(visibility):
        return set(
            git(
                root,
                "diff",
                "--cached",
                "--name-only",
                "-z",
                "--diff-filter=A",
                f"--ita-{visibility}-in-index",
            ).split(b"\0")
        )

    return {p.decode("utf8") for p in additions("visible") - additions("invisible")}


def collect(root, prefix):
    return _collect(entries(root), prefix, intent_to_add(root))


def _collect(inventory, prefix, pending):
    prefix = rel(prefix.rstrip("/"))
    rows = []
    for path, mode, oid, stage in inventory:
        if path == prefix:
            raise ValueError("dataset prefix must be a directory: " + path)
        if not path.startswith(prefix + "/"):
            continue
        if path in pending:
            raise ValueError("intent-to-add entry must be staged fully: " + path)
        if stage != "0" or mode not in ("100644", "100755"):
            raise ValueError("unmerged or nonregular staged entry: " + path)
        rows.append({"path": path, "blob": oid, "mode": mode})
    return {"version": 1, "prefix": prefix, "files": sorted(rows, key=lambda r: r["path"])}


def _unique_object(pairs):
    result = {}
    for key, data in pairs:
        if key in result:
            raise ValueError("duplicate manifest key: " + key)
        result[key] = data
    return result


def _reject_float(value):
    # The version is an integer and all inventory values are strings.
    raise ValueError("unexpected floating point number: " + value)


def verify(root, prefix, manifest):
    manifest = rel(manifest)
    snapshot = list(entries(root))
    pending = intent_to_add(root)
    expected = _collect(snapshot, prefix, pending)
    if manifest == expected["prefix"] or manifest.startswith(expected["prefix"] + "/"):
        raise ValueError("manifest must be outside prefix")
    matches = [(mode, oid, stage) for path, mode, oid, stage in snapshot if path == manifest]
    if (
        len(matches) != 1
        or matches[0][0] not in ("100644", "100755")
        or matches[0][2] != "0"
        or manifest in pending
    ):
        raise ValueError("manifest must be a regular, merged staged file")
    actual = json.loads(
        git(root, "cat-file", "blob", matches[0][1]),
        object_pairs_hook=_unique_object,
        parse_float=_reject_float,
        parse_constant=_reject_float,
    )
    if not isinstance(actual, dict) or type(actual.get("version")) is not int:
        raise ValueError("invalid manifest version")
    return expected == actual, expected, actual


def _file_index(inventory):
    if (
        not isinstance(inventory, dict)
        or type(inventory.get("version")) is not int
        or not isinstance(inventory.get("files"), list)
        or not isinstance(inventory.get("prefix"), str)
    ):
        raise ValueError("manifest requires version, prefix and a file list")
    prefix = rel(inventory["prefix"])
    files = {}
    for row in inventory["files"]:
        if not isinstance(row, dict) or set(row) != {"path", "blob", "mode"}:
            raise ValueError("file record requires path, blob and mode")
        path = rel(row["path"])
        if path in files or not path.startswith(prefix + "/"):
            raise ValueError("duplicate or out-of-prefix manifest path")
        if (
            not isinstance(row["blob"], str)
            or not re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", row["blob"])
            or row["mode"] not in ("100644", "100755")
        ):
            raise ValueError("invalid manifest blob or mode")
        files[path] = row
    return files


def diff_inventory(expected, actual):
    """Explain changes from a staged manifest (actual) to the current index (expected)."""
    current = _file_index(expected)
    previous = _file_index(actual)
    common = current.keys() & previous.keys()
    modified = []
    for path in sorted(common):
        fields = [
            field for field in ("blob", "mode") if current[path][field] != previous[path][field]
        ]
        if fields:
            modified.append({"path": path, "fields": fields})
    changed = [
        key
        for key in sorted(actual.keys() | expected.keys())
        if key != "files"
        and (key not in expected or key not in actual or expected[key] != actual[key])
    ]
    if list(previous) != sorted(previous):
        changed.append("files_order")
    return {
        "match": expected == actual,
        "added": sorted(current.keys() - previous.keys()),
        "removed": sorted(previous.keys() - current.keys()),
        "modified": modified,
        "manifest_fields": changed,
    }


def write_manifest(root, manifest, obj):
    """Write only the named manifest; replace rather than follow filesystem aliases."""
    manifest = rel(manifest)
    if manifest == obj["prefix"] or manifest.startswith(obj["prefix"] + "/"):
        raise ValueError("manifest inside prefix")
    dest = root
    for part in PurePosixPath(manifest).parts:
        dest /= part
        try:
            attrs = dest.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(attrs.st_mode) or getattr(attrs, "st_file_attributes", 0) & getattr(
            stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0
        ):
            raise ValueError("symlink or reparse point manifest path rejected")
    if not dest.resolve().is_relative_to(root.resolve()):
        raise ValueError("unsafe destination")
    if dest.resolve().is_relative_to((root / obj["prefix"]).resolve()):
        raise ValueError("manifest inside resolved prefix")
    perms = None
    if dest.exists():
        st = dest.stat()
        if not stat.S_ISREG(st.st_mode):
            raise ValueError("manifest destination must be a regular file")
        perms = stat.S_IMODE(st.st_mode)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf8", newline="\n", dir=dest.parent, delete=False
        ) as f:
            temp = Path(f.name)
            f.write(json.dumps(obj, indent=2) + "\n")
        if perms is not None:
            temp.chmod(perms)
        os.replace(temp, dest)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def main(argv=None):
    a = argparse.ArgumentParser(
        description="Guard an exact staged dataset inventory before commit."
    )
    a.add_argument("--version", action="version", version="stagedatapact 0.1.0")
    a.add_argument("--prefix", default="data")
    a.add_argument("--manifest", default="data-index.json")
    mode = a.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true")
    mode.add_argument(
        "--diff",
        action="store_true",
        help="Explain added, removed and changed staged paths as JSON without writing",
    )
    ns = a.parse_args(argv)
    try:
        root = Path(os.fsdecode(git(Path.cwd(), "rev-parse", "--show-toplevel")).rstrip("\r\n"))
        manifest = rel(ns.manifest)
        if ns.write:
            obj = collect(root, ns.prefix)
            write_manifest(root, manifest, obj)
            print("wrote staged inventory", len(obj["files"]))
            return 0
        ok, expected, actual = verify(root, ns.prefix, manifest)
        if ns.diff:
            print(json.dumps(diff_inventory(expected, actual), indent=2))
            return int(not ok)
        print(
            "PASS" if ok else "REVIEW: staged dataset or manifest differs", len(expected["files"])
        )
        return 0 if ok else 1
    except (ValueError, OSError, RecursionError, subprocess.CalledProcessError) as e:
        print("input error:", e)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
