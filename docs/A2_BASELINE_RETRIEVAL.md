# A2：本地基础检索入口

2026-11-26。负责人：A 牛鹏斌。状态：基础入口已实现，并已扩充至64,183篇完整固定语料，见 [全库运行说明](A2_FULL_CORPUS.md)。下文保留首100篇样本的最初检查记录；检索质量评估仍未完成。

## 与 Acemap 的关系

当前入口检索本地 LitSearch 的标题和摘要，不调用 Acemap。固定语料与输入文件哈希使三人能对同一批论文复现实验；B 在候选论文中构图并产生澄清选项，C 根据选择重排。Acemap 可在后续作为另一种召回来源，但实时结果不能混入当前固定语料的对照而不作记录。

本步只有“查询 → 候选论文”，尚无追问或重排功能。

## 快速运行

在 WSL2 Ubuntu 终端执行：

```bash
cd /home/binshen/projects/IntentGraph
.venv/bin/python scripts/search_papers.py "federated learning" \
  --papers data/processed/litsearch_sample/20261126T080708255655Z/papers.jsonl \
  --query-id demo-federated --limit 5
```

默认返回上限10；共享 Python 接口默认上限30。上限是最多返回数量，匹配不足不补造结果。换用其他规范化语料时显式更换 `--papers`，不自动选择最新目录。

每次输出到独立的 `results/baseline_retrieval/<时间戳>/`：

- `candidates.jsonl`：每行一个 Candidate，包含原始 Paper、从1开始的 initial_rank 和 retrieval_score。
- `run.json`：查询、语料文件哈希与篇数、检索参数、代码文件哈希、候选顺序、候选文件哈希和耗时。

这是 `stage=retrieval_only` 的运行记录，不是假装完成了澄清/重排的全流程记录。运行时间和目录随执行改变；同一输入与代码的候选文件可重复。读取失败或无效输入退出非零，不能当作正常空结果；未匹配到词时正常保存 status=empty 和空候选文件。

## B / C 的调用方式

入口脚本需把工程 `src` 加入 Python 导入路径（当前命令行脚本已处理）。应用启动时调用一次：

```python
from intentgraph.retrieval import configure_retrieval, retrieve

configure_retrieval("data/processed/litsearch_sample/20261126T080708255655Z/papers.jsonl")
candidates = retrieve({"query_id": "demo", "text": "federated learning"}, limit=5)
```

语料路径相对于进程工作目录解析，也可使用绝对路径。默认索引未初始化时明确报错。若需在同一进程比较不同语料，可保存 `configure_retrieval` 返回的索引对象并调用其 `retrieve`；不要在每个用户请求中切换全局索引。重新配置失败会清空默认索引，避免误用上一次语料。

Paper 和 Candidate 字段不变，原文未修改。算法只读显式提供的四字段论文文件，不访问网络、不读取查询标签或隐藏目标。

## 算法约定

使用标准库实现的 BM25 词项匹配基线，参数 k1=1.2、b=0.75。标题与摘要拼成一个字段、权重相同；小写化后以 `[a-z0-9]+` 分词；不做词干化、停用词移除、同义词扩展或翻译。查询重复词只计一次。

对查询中每个不同的匹配词 t，使用：

```text
IDF(t) = ln(1 + (N - df(t) + 0.5) / (df(t) + 0.5))
score(d,q) = Σ IDF(t) × tf(t,d) × (k1+1)
             / [tf(t,d) + k1 × (1-b + b × len(d)/avglen)]
```

N 包括所有输入论文；avglen 是标题和摘要的平均词数。空文本论文参与文档总数，但没有匹配词，不返回候选。只返回正分候选，按分数降序排列，同分按 paper_id 字符串升序。得分不是相关性概率，也不能跨不同语料直接比较。

IDF 和默认参数参考 [Lucene BM25Similarity 官方说明](https://lucene.apache.org/core/10_2_2/core/org/apache/lucene/search/similarities/BM25Similarity.html)。这里是自有的简化词法实现，没有调用 Lucene，不声称分词、归一化或绝对得分与 Lucene 完全一致。

第一版面向英文关键词。中文、纯标点或全未登录词可能没有候选；当前没有跨语言检索能力。自然语言长问题中的常用词也会参与排序。

## 已验证结果

新增7项检索单元测试，加上 A1 的8项，共15项通过。覆盖手算 BM25 得分、长度归一化、稀有词、同分稳定性、词形大小写、空摘要、无候选、无效输入、重复 ID、输入输出隔离和初始化失败。另用实际命令行验证真实候选字段与原文、唯一 ID、连续排名、有限正分、语料及结果哈希；重复查询结果逐字节一致，无匹配返回空列表，空查询退出非零。

以下5条查询由开发者结合样本中的论文主题选择，只用于功能检查，不是独立测试集，也没有相关性标签：

| 查询 | 返回数 | 首篇标题 |
| --- | --- | --- |
| federated learning | 5 | What Do We Mean by Generalization in Federated Learning? |
| text video generation | 5 | PHENAKI: VARIABLE LENGTH VIDEO GENERATION FROM OPEN DOMAIN TEXTUAL DESCRIPTIONS |
| similarity search | 5 | DEEP AUTOAUGMENT |
| reinforcement learning | 5 | Offline Reinforcement Learning with Differentiable Function Approximation is Provably Efficient |
| transformer attention | 5 | LITE TRANSFORMER WITH LONG-SHORT RANGE ATTENTION |

`similarity search` 首篇为 DEEP AUTOAUGMENT，说明当前排序不能仅凭有返回结果便认定有效。这一观察需要后续相关性评估，当前不调参去迎合某一个展示案例。

查询文件：`data/queries/a2_smoke_queries.jsonl`。功能验证汇总：`results/a2_smoke/20261126T084509956895Z/summary.json`。

对应真实候选目录：

- `a2-smoke-01`：`results/baseline_retrieval/20261126T084509726988Z/`。
- `a2-smoke-02`：`results/baseline_retrieval/20261126T084509790086Z/`。
- `a2-smoke-03`：`results/baseline_retrieval/20261126T084509825235Z/`。
- `a2-smoke-04`：`results/baseline_retrieval/20261126T084509856051Z/`。
- `a2-smoke-05`：`results/baseline_retrieval/20261126T084509886270Z/`。

## 完成范围与下一步

A2 基础入口和真实候选样例已完成。当前首100篇仅用于流程开发；正式实验语料、任务划分、相关性标签尚未确定。后续需根据目标任务选定更有覆盖面的固定语料，在开发集检查候选质量，再冻结候选池预算。现阶段不声称提高召回率或 nDCG。
