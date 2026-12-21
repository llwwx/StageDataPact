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
The pre-commit hook is declared in .pre-commit-hooks.yaml; after publishing, use repo URL and a pinned revision with hook id staged-data-pact. It always runs and does not receive filenames.

## Scope and limits

Git index only, not working-tree files. The manifest must be outside the data prefix. Rejects unmerged stages and non-regular modes inside the prefix. Uses Git blob identifiers, not independent SHA256 or external LFS payload integrity. --write updates only the explicitly named manifest.

## Verification

```sh
python -m unittest discover -s tests -v
python -m pip install build
python -m build
```



License: 0BSD.

See [actual local integration receipt](examples/integration-receipt.json).
