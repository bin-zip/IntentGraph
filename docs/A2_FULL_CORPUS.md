# A2 扩充：完整 LitSearch 语料

2026-11-26。当前已从首100篇开发样本扩充为64,183篇论文。固定版本的全部 corpus_clean 数据已下载、规范化并用于本地 BM25 检索；尚未建立正式查询划分或相关性评测。

## 数据与位置

- 固定版本：`9573fb284a1026c998df47024b888a163f0f0e25`。
- 原始文件：`data/raw/litsearch_corpus/9573fb284a1026c998df47024b888a163f0f0e25/`。
- 当前处理结果：`data/processed/litsearch_corpus/20261126T094214302110Z/`。
- 原始六个 Parquet 共1,257,084,104字节，含全文列；处理时只读取 corpusid、title、abstract、citations 四列。
- papers.jsonl 为70,087,587字节，citations.jsonl 为12,811,246字节。原始响应、处理结果和索引均不提交 Git。

下载通过 Windows 的正常 HTTPS 连接直接写入 WSL 路径，实际存储在 D 盘；规范化和检索均在 WSL Ubuntu-22.04 完成。本次 WSL 直接访问 Hugging Face 失败，因此不能声称 WSL 网络问题已解决。

每个原始文件均核对固定版本接口给出的 LFS SHA256 和字节数；manifest.json 保存清单，tree.json 保存来源元数据。部分文件下载失败时，可重新运行下载脚本，已存在且校验通过的文件会复用；未完成的 .part 文件会重新下载，不是断点续传。

## 质量与边界

| 项目 | 实际结果 |
| --- | --- |
| 输入 / 唯一论文 | 64,183 / 64,183 |
| 相同重复行 | 0 |
| 空标题 | 6,760 |
| 空摘要 | 7,989 |
| 标题摘要都为空 | 6,197 |
| 至少有一个非空标题或摘要 | 57,986 |
| 有引用列表的论文 | 47,237 |
| 引用关系 | 344,703，目标全部位于当前语料 |

不补写缺失文本、不随意删除论文 ID；标题摘要都为空的记录保留在语料中，但当前 BM25 不能召回它们。现有 BM25 的 N 和平均长度包含这些空记录，此约定已在算法说明中列明。不能把完整导入64,183篇等同于每篇都可通过文本检索命中；也不能把至少有一项非空等同于内容质量达标。

首100篇 Paper 与 A1 样本完全一致；全部64,183篇的标题、摘要、引用和原始行号已逐条与 Parquet 核对。查询配置、gold paper IDs 和评测标签没有下载或读取。

## 现在如何搜索

在 WSL 中执行：

```bash
cd /home/binshen/projects/IntentGraph
.venv/bin/python scripts/search_papers.py "federated learning" \
  --papers data/processed/litsearch_corpus/20261126T094214302110Z/papers.jsonl \
  --limit 5
```

Python 调用方式不变：`configure_retrieval(论文文件路径)` 后调用 `retrieve(query, limit)`。B/C 只需将输入路径从小样本切换到此全库文件。应用启动时建立一次索引，之后重复查询复用该索引，不要每次请求重新加载。

## 实测性能与查询

规范化约2.37秒，峰值内存约326 MiB；不同机器和磁盘状态会变化。搜索进程峰值约629 MiB。下面每次命令行搜索都重新建立索引，因此分别列出建索引和查询耗时：

| 查询 | 首篇标题 | 建索引（秒） | 查询（毫秒） |
| --- | --- | --- | --- |
| federated learning | Federated Learning of N-gram Language Models | 4.35 | 16.43 |
| text video generation | MAKE-A-VIDEO: TEXT-TO-VIDEO GENERATION WITHOUT TEXT-VIDEO DATA | 3.68 | 29.96 |
| similarity search | Using Web-Search Results to Measure Word-Group Similarity | 3.63 | 6.96 |
| reinforcement learning | Deep Reinforcement Learning for NLP | 4.35 | 21.42 |
| transformer attention | Attention over Heads: A Multi-Hop Attention for Neural Machine Translation | 3.91 | 6.87 |

这是5条人工选择的英文关键词功能检查，并非独立相关性评测、并发测试或服务延迟承诺。扩大语料后排名变化，不代表已证明相关性提升。重复运行 federated learning 的候选文件逐字节一致。

结果汇总：`results/a2_full_corpus/20261126T094354477814Z/summary.json`。

真实候选目录：

- `a2-smoke-01`：`results/baseline_retrieval/20261126T094327857086Z/`。
- `a2-smoke-02`：`results/baseline_retrieval/20261126T094332674456Z/`。
- `a2-smoke-03`：`results/baseline_retrieval/20261126T094337434645Z/`。
- `a2-smoke-04`：`results/baseline_retrieval/20261126T094343244898Z/`。
- `a2-smoke-05`：`results/baseline_retrieval/20261126T094348477427Z/`。

## 复现全量处理

WSL 环境已安装 PyArrow 26.0.1，锁定在 requirements-data.txt；基础检索本身仍仅依赖标准库。新环境先安装数据处理依赖：

```bash
uv pip install --python .venv/bin/python -r requirements-data.txt
```

网络正常的 WSL 可直接运行下载脚本：

```bash
.venv/bin/python scripts/download_litsearch_corpus.py
```

本机当前采用 Windows PowerShell 下载，仍直接落盘到 WSL：

```powershell
python -u '\\wsl.localhost\Ubuntu-22.04\home\binshen\projects\IntentGraph\scripts\download_litsearch_corpus.py'
```

文件齐备后在 WSL 处理及测试：

```bash
.venv/bin/python scripts/prepare_litsearch_corpus.py
.venv/bin/python -m unittest discover -s tests -v
```

处理会生成新的时间戳目录，请把搜索命令中的路径改为实际输出。无需再次下载已校验文件。共19项测试通过，新增检查涉及跨文件读取、只读取指定列、流式输入、文件损坏、行数不一致和来源清单不一致。

## 后续工作

当前使用完整固定语料作为下一阶段基础。A3 再确定查询任务、分组划分与固定候选池，并安排相关性标注。先不要根据这5条演示查询调参数或宣称效果优于 Acemap；它们仅验证检索能在全库运行。

来源：[LitSearch 官方数据说明](https://huggingface.co/datasets/princeton-nlp/LitSearch/blob/9573fb284a1026c998df47024b888a163f0f0e25/README.md)、[PyArrow Parquet 分批读取文档](https://arrow.apache.org/docs/python/generated/pyarrow.parquet.ParquetFile.html)。
