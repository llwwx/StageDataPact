# StageDataPact · Git 暂存区数据清单钩子

![实际验证结果](assets/demo.svg)

Git 暂存区数据清单钩子。Python 3.11+，先在仓库目录执行 `python -m pip install .`。接入和运行方式见[英文完整说明](README.md)。附带测试、源码和 0BSD 许可证。

先执行 `git add data`，再运行 `stagedatapact --write` 生成清单，检查并暂存 `data-index.json`，最后执行 `stagedatapact`。仅核对 Git 暂存区，不读取尚未暂存的文件内容。
