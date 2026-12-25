import argparse
import json
import os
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
    prefix = rel(prefix.rstrip("/"))
    rows = []
    pending = intent_to_add(root)
    for path, mode, oid, stage in entries(root):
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
    expected = collect(root, prefix)
    if manifest == expected["prefix"] or manifest.startswith(expected["prefix"] + "/"):
        raise ValueError("manifest must be outside prefix")
    matches = [(mode, stage) for path, mode, _, stage in entries(root) if path == manifest]
    if matches not in ([("100644", "0")], [("100755", "0")]):
        raise ValueError("manifest must be a regular, merged staged file")
    actual = json.loads(
        git(root, "show", ":" + manifest),
        object_pairs_hook=_unique_object,
        parse_float=_reject_float,
        parse_constant=_reject_float,
    )
    if not isinstance(actual, dict) or type(actual.get("version")) is not int:
        raise ValueError("invalid manifest version")
    return expected == actual, expected, actual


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
    a.add_argument("--write", action="store_true")
    ns = a.parse_args(argv)
    try:
        root = Path(os.fsdecode(git(Path.cwd(), "rev-parse", "--show-toplevel")).rstrip("\r\n"))
        manifest = rel(ns.manifest)
        if ns.write:
            obj = collect(root, ns.prefix)
            write_manifest(root, manifest, obj)
            print("wrote staged inventory", len(obj["files"]))
            return 0
        ok, expected, _ = verify(root, ns.prefix, manifest)
        print(
            "PASS" if ok else "REVIEW: staged dataset or manifest differs", len(expected["files"])
        )
        return 0 if ok else 1
    except (ValueError, OSError, RecursionError, subprocess.CalledProcessError) as e:
        print("input error:", e)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
