<h1 align="center">StageDataPact</h1>

<p align="center"><strong>核对生成清单之后又暂存了哪些数据变化。</strong></p>

<p align="center"><img src="assets/banner.zh-CN.svg" alt="data/a.txt 前后都是三个字节，内容从 one 变成 two。" width="960"></p>

<p align="center"><a href="README.md">English</a> · <strong>简体中文</strong> · <a href="examples/">示例</a> · <a href="tests/">测试</a></p>

<p align="center"><img src="assets/badges.zh-CN.svg" alt="Python 3.11+ · 运行依赖 0 · 版本 0.1.0 · Ruff 0.17.8 · 许可 0BSD" width="531"></p>

**一分钟 Git 示例** · [演示脚本](examples/review.py) 在临时仓库中先暂存内容 `one` 对应的清单，再把同一路径的 `two` 暂存。运行后查看 `--diff` 指出的变化字段。

```bash
python examples/review.py
```

```text
data/a.txt changed in the index: blob
```

示例已处理预期的退出码 `1`。在自己的项目中执行 `stagedatapact --diff`，即可只读检查暂存区。尚未暂存的编辑不会参与比较。

[快速开始](#快速开始) · [集成方式](#集成方式) · [输入与输出](#输入与输出) · [命令行参考](#命令行参考) · [适用范围与限制](#适用范围与限制) · [开发与验证](#开发与验证)

## 为什么使用 StageDataPact

先暂存一份数据文件和清单。只在工作区修改文件时，校验仍然通过。把改动也暂存后，清单中的对象 ID 就会失效，同一命令以 `1` 退出。

- 清单审阅后，数据文件又发生了变化。
- 已暂存删除操作，旧清单却还保留该文件。
- 文件只有稍后添加的标记，实际内容尚未暂存。

![只在磁盘上修改时核验通过，暂存新内容后与清单不符。](assets/concept.zh-CN.svg)

## 快速开始

在仓库根目录运行，使用 Python 3.11+ · 仅需标准库。

需要 Git。请使用新建的 `sample-repo`。第二次验证预期退出 `1`，暂存清单保留原样，供检查差异。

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

![普通命令先返回 0 再返回 1，示例处理预期差异并指出 blob 已变化。](assets/demo.zh-CN.svg)

原始示例见[集成记录](examples/integration-receipt.json)。

## 集成方式

读取指定前缀下的 Git 暂存条目，拒绝意向添加、未解决冲突和非常规文件，按仓库相对路径排序。校验时与暂存清单比较。`--write` 仅写工作区清单，之后需要单独审阅并暂存。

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

[钩子](.pre-commit-hooks.yaml) 始终运行，不接收文件名。将下述配置合入 pre-commit 配置，或参考[本地示例](examples/pre-commit-config.yaml)。升级时请复查所固定的提交。

```yaml
repos:
  - repo: https://github.com/llwwx/StageDataPact
    rev: 73fe73e81b6a92a79320e2a88ee6df45bd47e06b
    hooks:
      - id: staged-data-pact
        args: [--prefix, data, --manifest, data-index.json]
```

执行 `pre-commit install` 后运行 `pre-commit run staged-data-pact --all-files`。从源码仓库直接运行可用 `python stagedatapact.py --help`。

安装完成后，可在工作流中加入这一步。

```yaml
- name: Check the committed dataset inventory
  run: stagedatapact --prefix data --manifest data-index.json
```

### 复核失败原因

`--diff` 以暂存清单为基准，对当前索引输出 JSON。`added` 与 `removed` 列出增删路径。`modified` 会列明 `blob`、`mode` 或两者，因此相同内容的文件发生权限变更也能被发现。`manifest_fields` 标出元数据和文件排序变化。重命名会显示为删除与新增。

Python 中可先调用 `ok, expected, actual = verify(root, "data", "data-index.json")`，再调用 `diff_inventory(expected, actual)`。详细比较会拒绝重复路径、前缀外条目、无效模式与格式错误的 Git 对象 ID。

## 输入与输出

| 字段 | 约束与含义 |
|---|---|
| `version, prefix` | 整数版本 1 与使用正斜杠的仓库相对目录。 |
| `files` | 按路径排序的列表，包含 `path`、Git 对象 ID `blob` 和 `mode`（`100644` 或 `100755`）。 |
| `manifest` | 必须是数据前缀之外的常规已合并暂存条目。不允许重复 JSON 键。 |
| `verify` | 返回是否匹配、重算清单以及解析后的暂存清单。 |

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

## 命令行参考

| 参数 | 作用 |
|---|---|
| `--prefix DIR` | 数据目录，默认 `data`。 |
| `--manifest FILE` | 清单路径，默认 `data-index.json`。 |
| `--diff` | 用 JSON 解释差异，与 `--write` 互斥。 |
| `--write` | 原子替换指定工作区清单，暂存前请审阅。 |
| `--version` | 显示版本号。 |
| `-h, --help` | 查看参数和用法。 |

| 退出码 | 含义 |
|---|---|
| `0` | 清单吻合或写入成功。 |
| `1` | 暂存清单与当前索引不同。 |
| `2` | 路径、清单或 Git 状态无效。 |

## 适用范围与限制

Git 对象 ID 描述暂存文件，也可能只是 LFS 指针。外部 LFS 载荷、未暂存内容与数据质量需另行检查。替换清单时拒绝符号链接和重解析点。请使用可信且稳定的文件系统。

## 开发与验证

请在独立环境中运行，并确保 `dist/` 为空。[CI](.github/workflows/ci.yml) 覆盖 Linux、Windows 和 macOS 上的 Python 3.11、3.12。

```bash
python -m pip install build "ruff==0.17.8"
ruff check .
ruff format --check .
python -m build
python -m pip install dist/*.whl
python -m unittest discover -s tests -v
python tools/check_release.py
```

上面的 wheel 通配符适用于 Bash。在 PowerShell 中请填写生成的 wheel 文件完整路径。

[贡献说明](CONTRIBUTING.md) · [变更记录](CHANGELOG.md) · [GitHub Actions](https://github.com/llwwx/StageDataPact/actions/workflows/ci.yml)

## 许可证

[0BSD](LICENSE)
