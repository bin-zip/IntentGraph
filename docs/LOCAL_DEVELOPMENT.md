# WSL2 本地开发

2026-11-26 起，A 同学在本机 WSL2 中开发与运行。GitHub 继续用于三人协作，HPC 留作后续计算资源备选。

## 工程位置

- 发行版：Ubuntu-22.04（WSL2）。
- 项目：`/home/binshen/projects/IntentGraph`。
- 发行版虚拟磁盘位于 Windows `D:\WSL`，项目不放在 C 盘或 `/mnt/c`。
- Python：3.11.16，由已有 uv 安装；项目独立环境为 `.venv`。
- 分支：`feat/data-loader`，保留 Git 历史和未提交的说明修改，尚未合并 main。

在 Windows 终端进入 WSL：

```powershell
wsl -d Ubuntu-22.04
```

随后在 Ubuntu 终端打开工程：

```bash
cd /home/binshen/projects/IntentGraph
code .
```

VS Code 应通过 WSL 扩展连接 Ubuntu，Python 解释器选择 `/home/binshen/projects/IntentGraph/.venv/bin/python`。默认 bm25-v1 仅依赖 Python 标准库；可选 bm25-v2 需要 requirements-retrieval.txt 中的 snowballstemmer 3.0.1；全库准备另需 requirements-data.txt 中的 PyArrow 26.0.1，当前环境已安装。无需 GPU。不要使用 Windows 的旧虚拟环境。

当前已扩充至完整64,183篇语料，日常搜索使用 [全库说明](A2_FULL_CORPUS.md) 的路径；下文样本命令保留用于小规模检查。其他成员运行完整测试前需安装 requirements-data.txt 和 requirements-retrieval.txt（可用 `uv pip install --python .venv/bin/python -r requirements-data.txt -r requirements-retrieval.txt`）。当前51项测试通过；新检索选项见 [检索改进实验](A2_RETRIEVAL_V2.md)。

## 验证与运行

在 WSL 工程根目录执行，无需激活环境：

```bash
.venv/bin/python scripts/verify_scaffold.py
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python scripts/prepare_litsearch.py --snapshot data/raw/litsearch_snapshots/20261126T072158247609Z
```

其他成员使用自己的独立环境。若已有 uv，可执行 `uv venv --python 3.11 .venv`；没有快照时执行 `.venv/bin/python scripts/prepare_litsearch.py --limit 100` 联网准备小样本。严格复现本次数据应共享同一份快照及校验清单，后续在线下载未必对应相同数据版本。

## WSL 实际结果

输出目录：`data/processed/litsearch_sample/20261126T080708255655Z/`。

| 项目 | 结果 |
| --- | --- |
| 数据集 | princeton-nlp/LitSearch，corpus_clean / full |
| 数据版本 | 9573fb284a1026c998df47024b888a163f0f0e25 |
| 获取方式 | offline_snapshot，读取已校验的官方原始快照 |
| 输入 / 唯一论文 | 100 / 100 |
| 删除的相同重复行 | 0 |
| 空标题 / 空摘要 | 0 / 1 |
| 引用关系 | 305条，样本内2条、样本外303条 |
| 验证 | 骨架检查与8项测试通过 |

迁移时已逐文件核对代码、Git 历史及数据；Windows 虚拟环境没有复制，Linux 环境独立重建。原 Windows 处理结果随工程保留，WSL 重跑的论文与引用输出应与之完全一致。

`papers.jsonl` 为算法输入，`citations.jsonl` 保存引用，`summary.json` 保存来源、版本、质量统计与文件哈希。缺失摘要保持为空。数据和虚拟环境被 Git 忽略，不提交论文原始响应或密钥。

A1 小样本验收完成。这100行不是正式检索测试集，不能代表全库质量。下一步 A2 确定开发语料范围、实现基础检索并交付3—5条查询的候选列表。构图、提问、重排和网页仍待实现。
