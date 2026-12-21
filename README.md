# StageDataPact

[![CI](https://github.com/llwwx/StageDataPact/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/llwwx/StageDataPact/actions/workflows/ci.yml)

> Guard an exact staged dataset inventory before commit.

![Actual verification receipt](assets/demo.svg)

[中文说明](README.zh-CN.md) · [Tests](tests/) · [License](LICENSE)

## Install

Python 3.11+.

```sh
python -m pip install .
```

## Use

From the repository root run `stagedatapact --prefix data --manifest data-index.json --write`, review and stage the generated manifest, then run `stagedatapact --prefix data --manifest data-index.json`.
A manifest is regenerated only on explicit request. Inspect its diff before staging it. The pre-commit hook is declared in .pre-commit-hooks.yaml; after publishing, use repo URL and a pinned revision with hook id staged-data-pact. It always runs and does not receive filenames.

## Scope and limits

Git index only, not working-tree files. The manifest must be outside the data prefix. Rejects intent-to-add placeholders, unmerged or non-regular staged entries, and an invalid staged manifest. The prefix must name a directory. Manifest writes reject symlinks/reparse points and atomically replace the named file rather than modify aliases. Uses Git blob identifiers, not independent SHA256 or external LFS payload integrity. --write updates only the explicitly named manifest.

## Verification

```sh
python -m unittest discover -s tests -v
python -m pip install build
python -m build
```



License: 0BSD.

See [actual local integration receipt](examples/integration-receipt.json).
