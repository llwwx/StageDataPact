<h1 align="center">StageDataPact</h1>

<p align="center"><strong>让 Git 真正提交的数据与清单保持一致。</strong></p>

<p align="center">
  <a href="https://github.com/llwwx/StageDataPact/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/llwwx/StageDataPact/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <img alt="Python 3.11+" src="https://img.shields.io/badge/Python-3.11%2B-3776AB">
  <a href="LICENSE"><img alt="License: 0BSD" src="https://img.shields.io/badge/License-0BSD-27A07D"></a>
</p>

<p align="center"><a href="README.md">English</a> · <strong>简体中文</strong> · <a href="examples/">示例</a> · <a href="tests/">测试</a></p>

<p align="center"><img src="assets/demo.svg" alt="真实本地验证结果" width="850"></p>

## 安装

需要 Python 3.11+；从源码安装：

```bash
git clone https://github.com/llwwx/StageDataPact.git
cd StageDataPact
python -m pip install .
```

## 为什么需要 StageDataPact？

如果数据清单依据工作区生成，Git 暂存区却包含不同内容，即使清单检查通过，实际提交的数据仍可能不一致。StageDataPact 直接读取 **Git 暂存区** 的路径、blob 标识和文件模式；只在明确要求时生成清单，核验不会自动更新清单。

| 能力 | 作用 |
| --- | --- |
| 暂存区清单 | 发现已暂存数据的新增、删除与内容变化 |
| 显式更新 | 生成清单后单独审查、暂存，避免无意认可变化 |
| 严格输入检查 | 拒绝冲突项、非普通文件、intent-to-add 占位项与无效清单 |
| 提交前检查 | 提供 pre-commit 钩子，不依赖额外 Python 运行库 |

## 快速体验

先在新的临时 Git 仓库中运行。以下采用 POSIX Shell，Windows 可使用 Git Bash：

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

实际样例输出：

```text
wrote staged inventory 1
PASS 1
```

再修改数据并暂存，但不更新清单：

```bash
printf 'changed\n' > data/a.txt
git add data/a.txt
stagedatapact
```

```text
REVIEW: staged dataset or manifest differs 1
```

程序退出码为 1。确认变更是否符合预期后，使用 `--write` 重新生成清单、审查并暂存，然后复核。

## 接入实际项目

```bash
git add datasets/train
stagedatapact --prefix datasets/train --manifest train-index.json --write
git add train-index.json
git diff --cached -- train-index.json
stagedatapact --prefix datasets/train --manifest train-index.json
```

清单采用 JSON，包括版本、仓库相对目录，以及按路径排序的 `files` 条目；每项记录 `path`、`blob`、`mode`。使用相对 POSIX 路径，即使在 Windows 也使用正斜杠。数据前缀应为目录，清单必须存放在该目录之外。

### pre-commit 集成

安装 [pre-commit](https://pre-commit.com/) 后，在项目的 `.pre-commit-config.yaml` 中配置：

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

上面的 revision 固定到包含钩子的已核验提交，后续升级时显式更新。如果使用本机已安装的程序，参见[本地钩子配置示例](examples/pre-commit-config.yaml)。钩子总是运行、不接收文件名参数，直接核对暂存区。

## 退出码

| 退出码 | 含义 |
| --- | --- |
| 0 | 暂存区与清单一致，或显式生成成功 |
| 1 | 清单合法但与暂存数据不一致 |
| 2 | 输入错误、Git 错误或文件系统错误 |

## 适用边界

工具记录 Git blob 标识，不是独立 SHA-256 校验，也不验证 Git LFS 的外部实际载荷；工作区未暂存的修改会被有意忽略。清单写入拒绝符号链接和重解析点，并原子替换目标文件。应在可信仓库及稳定文件系统中使用。工具不判断科研数据质量或标签正确性。

[真实 pre-commit 验证记录](examples/integration-receipt.json)包含清单一致通过和暂存数据变化后拒绝两个示例。

## 开发与验证

```bash
python -m unittest discover -s tests -v
python -m pip install build
python -m build
```

[GitHub Actions](https://github.com/llwwx/StageDataPact/actions/workflows/ci.yml) 验证 Linux、Windows、macOS 上的构建与测试。查看[贡献指南](CONTRIBUTING.md)、[更新记录](CHANGELOG.md)及[开源许可证](LICENSE)。

欢迎提交可独立复现的缺陷与最小测试样例；请勿附带私有数据、密钥或敏感工件。
