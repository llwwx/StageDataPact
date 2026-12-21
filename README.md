<h1 align="center">StageDataPact</h1>

<p align="center"><strong>Verify the dataset that Git will actually commit.</strong></p>

<p align="center">
  <a href="https://github.com/llwwx/StageDataPact/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/llwwx/StageDataPact/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <img alt="Python 3.11+" src="https://img.shields.io/badge/Python-3.11%2B-3776AB">
  <a href="LICENSE"><img alt="License: 0BSD" src="https://img.shields.io/badge/License-0BSD-27A07D"></a>
</p>

<p align="center"><strong>English</strong> · <a href="README.zh-CN.md">简体中文</a> · <a href="examples/">Examples</a> · <a href="tests/">Tests</a></p>

<p align="center"><img src="assets/demo.svg" alt="Actual local verification results" width="850"></p>

## Install

Requires Python 3.11+. Install from source:

```bash
git clone https://github.com/llwwx/StageDataPact.git
cd StageDataPact
python -m pip install .
```

## Why StageDataPact?

A dataset manifest checked against the **working tree** can pass while the actual Git index contains different data. StageDataPact compares the inventory against exactly the staged paths, Git blob IDs and file modes. Regenerating the manifest is explicit; checking it never regenerates it.

| Capability | What you get |
| --- | --- |
| Staged inventory | Detect staged additions, removals and changed content |
| Explicit approval | Review and stage the generated manifest separately |
| Strict inputs | Reject nonregular/unmerged entries, intent-to-add placeholders and invalid staged manifests |
| Commit gate | A pre-commit hook with no Python runtime dependencies beyond the standard library |

## Quick start

Try it in a new, disposable Git repository, not a real dataset first. The commands use a POSIX shell (Git Bash works on Windows):

```bash
mkdir staged-demo
cd staged-demo
git init
mkdir data
printf 'sample\n' > data/a.txt
git add data
stagedatapact --write
git add data-index.json
stagedatapact
```

Expected output on the fresh fixture:

```text
wrote staged inventory 1
PASS 1
```

Now stage a data change without updating the manifest:

```bash
printf 'changed\n' > data/a.txt
git add data/a.txt
stagedatapact
```

```text
REVIEW: staged dataset or manifest differs 1
```

The check exits 1. Review the intended update, regenerate the manifest with `--write`, inspect and stage it, then check again.

## Use in an existing repository

```bash
git add datasets/train
stagedatapact --prefix datasets/train --manifest train-index.json --write
git add train-index.json
git diff --cached -- train-index.json
stagedatapact --prefix datasets/train --manifest train-index.json
```

The JSON manifest stores a version, repository-relative prefix, and sorted `files` entries with `path`, `blob`, and `mode`. Paths must be relative POSIX paths (use forward slashes, including on Windows); the prefix must name a directory and the manifest must be outside that directory. Use your normal Git review flow to approve the manifest.

### pre-commit

Install [pre-commit](https://pre-commit.com/), then add this hook to your repository's `.pre-commit-config.yaml`:

```yaml
repos:
  - repo: https://github.com/llwwx/StageDataPact
    rev: 73fe73e81b6a92a79320e2a88ee6df45bd47e06b
    hooks:
      - id: staged-data-pact
        args: [--prefix, data, --manifest, data-index.json]
```

```bash
pre-commit install
pre-commit run staged-data-pact --all-files
```

The revision shown is a reviewed commit containing the hook. Pin revisions intentionally when upgrading. For an already installed local executable, see the [local hook example](examples/pre-commit-config.yaml). The hook always runs, receives no filenames and checks the Git index.

## Exit codes

| Exit | Meaning |
| --- | --- |
| 0 | Manifest matches the staged inventory, or explicit write succeeded |
| 1 | Valid manifest differs from staged data |
| 2 | Invalid input or Git/filesystem error |

## Boundaries

StageDataPact tracks Git metadata, not independent SHA-256 checksums or external Git LFS payload integrity. Unstaged changes are intentionally ignored. Manifest writes reject symlink/reparse-point paths and replace the named file atomically; use a trusted repository and stable filesystem. The tool does not validate the scientific quality or labels of a dataset.

See the [actual local pre-commit receipt](examples/integration-receipt.json) (passing fixture and staged-mutation failure).

## Development and verification

```bash
python -m unittest discover -s tests -v
python -m pip install build
python -m build
```

[GitHub Actions](https://github.com/llwwx/StageDataPact/actions/workflows/ci.yml) checks builds and tests on Linux, Windows, and macOS. See [Contributing](CONTRIBUTING.md), [Changelog](CHANGELOG.md), and the [0BSD license](LICENSE).

Issues with reproducible counterexamples are welcome; please do not share private datasets, keys, or sensitive artifacts.
