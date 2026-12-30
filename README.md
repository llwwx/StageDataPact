<h1 align="center">StageDataPact</h1>

<p align="center"><strong>Catch data changes that landed in Git after you recorded the inventory.</strong></p>

<p align="center"><img src="assets/banner.svg" alt="Three bytes become three different bytes at the same path." width="960"></p>

<p align="center"><strong>English</strong> · <a href="README.zh-CN.md">简体中文</a> · <a href="examples/">Examples</a> · <a href="tests/">Tests</a></p>

<p align="center"><img src="assets/badges.svg" alt="Python 3.11+ · Dependencies 0 · Version 0.1.0 · Ruff 0.17.8 · License 0BSD" width="635"></p>

**One-minute Git example** · The [example](examples/review.py) stages an inventory for `one` and then stages `two` at the same path. Run it to see which field `--diff` reports in a temporary repository.

```bash
python examples/review.py
```

```text
data/a.txt changed in the index: blob
```

The example handles the expected exit `1`. In your project, run `stagedatapact --diff` to review the index without changing the manifest. Unstaged edits stay outside this comparison.

[Quick start](#quick-start) · [Integration](#integration) · [Data contract](#data-contract) · [CLI reference](#cli-reference) · [Scope and limits](#scope-and-limits) · [Development and verification](#development-and-verification)

## Why StageDataPact?

Stage one data file and its manifest. Edit the file on disk and verification still passes. Stage the changed bytes and the same command exits `1` because the saved blob ID no longer matches.

- A dataset file changes after the manifest is reviewed.
- A staged deletion leaves a stale inventory entry.
- A file marked for future addition appears in the index without its intended bytes.

![An unstaged edit still passes. Staging the changed file makes the inventory stale.](assets/concept.svg)

## Quick start

From the repository root, use Python 3.11+ · standard library only.

Git is required. Use a fresh `sample-repo`. The second verification intentionally exits `1`. It leaves the staged manifest unchanged for review.

```bash
python -m pip install .
git init -q sample-repo
cd sample-repo
mkdir data
python -c "from pathlib import Path; Path('data/a.txt').write_bytes(b'one')"
git add data
stagedatapact --write
git add data-index.json
stagedatapact
python -c "from pathlib import Path; Path('data/a.txt').write_bytes(b'two')"
git add data
stagedatapact
cd ..
```

![The plain command returns 0 then 1. The example handles the difference and identifies the blob.](assets/demo.svg)

See the [integration receipt](examples/integration-receipt.json) for the original example.

## Integration

Read the merged Git index entries under the chosen prefix. Reject partial intent-to-add entries, unresolved stages and nonregular modes. Sort by repository-relative path. Verification compares this inventory with the staged manifest. `--write` updates the working-tree manifest only. Review and stage it separately.

```python
from stagedatapact import collect
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

with TemporaryDirectory() as tmp:
    root = Path(tmp)
    subprocess.run(["git", "init", "-q", tmp], check=True)
    (root / "data").mkdir()
    (root / "data/a.txt").write_bytes(b"one")
    subprocess.run(["git", "-C", tmp, "add", "data"], check=True)
    assert collect(root, "data")["files"][0]["path"] == "data/a.txt"
```

### pre-commit

The [hook](.pre-commit-hooks.yaml) always runs and receives no filenames. Merge the following into your pre-commit configuration or use the [local example](examples/pre-commit-config.yaml). Review the pinned revision when upgrading.

```yaml
repos:
  - repo: https://github.com/llwwx/StageDataPact
    rev: 73fe73e81b6a92a79320e2a88ee6df45bd47e06b
    hooks:
      - id: staged-data-pact
        args: [--prefix, data, --manifest, data-index.json]
```

Run `pre-commit install` followed by `pre-commit run staged-data-pact --all-files`. Direct invocation from the project checkout is `python stagedatapact.py --help`.

After installation, add this step to your workflow.

```yaml
- name: Check the committed dataset inventory
  run: stagedatapact --prefix data --manifest data-index.json
```

### Review a failed check

`--diff` emits JSON from the staged manifest to the current index. `added` and `removed` list paths. `modified` reports `blob`, `mode` or both, so a permission change remains visible even when bytes match. `manifest_fields` covers metadata and file order. A rename appears as removal plus addition.

For the Python API, use `ok, expected, actual = verify(root, "data", "data-index.json")`, then `diff_inventory(expected, actual)`. The detailed comparison rejects duplicate paths, out-of-prefix entries, invalid modes and malformed Git object IDs.

## Data contract

| Field | Contract |
|---|---|
| `version, prefix` | Integer version 1 and a repository-relative directory using forward slashes. |
| `files` | Sorted list containing `path`, Git `blob` ID and `mode` (`100644` or `100755`). |
| `manifest` | A regular merged index entry outside the data prefix. Duplicate JSON keys are invalid. |
| `verify` | Return a match flag, computed inventory and parsed staged manifest. |

```json
{
  "version": 1,
  "prefix": "data",
  "files": [
    {
      "path": "data/a.txt",
      "blob": "43dd47ea691c90a5fa7827892c70241913351963",
      "mode": "100644"
    }
  ]
}
```

## CLI reference

| Argument | Behavior |
|---|---|
| `--prefix DIR` | Data directory, default `data`. |
| `--manifest FILE` | Manifest path, default `data-index.json`. |
| `--diff` | Explain mismatches as JSON. Mutually exclusive with `--write`. |
| `--write` | Atomically replace the named working-tree manifest. Review it before staging. |
| `--version` | Show the release version. |
| `-h, --help` | List options and usage. |

| Exit | Meaning |
|---|---|
| `0` | Manifest matches or an explicit write succeeded. |
| `1` | Staged manifest differs from the current index. |
| `2` | Invalid path, manifest or Git state. |

## Scope and limits

Git blob IDs describe staged files, including any LFS pointer files. External LFS payloads, unstaged content and dataset quality require separate checks. Manifest replacement rejects symlinks and reparse points. Use a trusted, stable filesystem.

## Development and verification

Use a fresh environment and a clean `dist/` directory. [CI](.github/workflows/ci.yml) covers Python 3.11 and 3.12 on Linux, Windows and macOS.

```bash
python -m pip install build "ruff==0.17.8"
ruff check .
ruff format --check .
python -m build
python -m pip install dist/*.whl
python -m unittest discover -s tests -v
python tools/check_release.py
```

The wheel wildcard above uses Bash. In PowerShell pass the full path to the built wheel.

[Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md) · [GitHub Actions](https://github.com/llwwx/StageDataPact/actions/workflows/ci.yml)

## License

[0BSD](LICENSE)
