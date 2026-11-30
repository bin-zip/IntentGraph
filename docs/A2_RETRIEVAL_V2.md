# BM25 v2 开发实验（2026-11-28）

本轮针对 A 的10条试标反馈，增加可选的英文预处理；默认仍为 bm25-v1。没有调用 Acemap、LLM 或嵌入模型。代码与数据均在 WSL2 项目内。

## 改动与边界

- 论文与查询过滤固定英文常见虚词，保留 no/not/nor/without 等否定词和数字。
- 查询额外过滤 paper、recommend 等请求用语，减少长问题中的措辞干扰。
- 使用 snowballstemmer==3.0.1 的纯 Python EnglishStemmer，统一部分单复数、派生形式。例如 embeddings 与 embedding 都变为 embed。
- BM25 参数仍为 k1=1.2、b=0.75，标题与摘要等权；返回字段、同分排序和候选预算不变。

词干化不是语义理解，也不能保证严格区分技术架构。它可能合并不同含义的词；请求用语过滤也可能误删有实质含义的词。原始论文文本不改写，仅改变索引和查询处理。

算法依据：[Snowball English 官方说明](https://snowballstem.org/algorithms/english/stemmer.html)；依赖说明：[snowballstemmer](https://pypi.org/project/snowballstemmer/)。固定词表和具体版本记录在每次运行的 config 中。

## 同条件开发对比

相同64,183篇语料、相同10条已批准的 a3_dev_v2 查询，每条取前30篇。10条查询仅来自5个主题，均已用于开发，不是独立测试集。

| 项目 | bm25-v1 | bm25-v2 |
| --- | --- | --- |
| 前30篇至少命中一篇官方参考论文的查询数 | 3/10 | 4/10 |
| 返回候选对 | 300 | 300 |
| 本次完整重跑与各自固定池完全相同 | 10/10 | 10/10 |

0004、0006从未命中变为命中；0010从命中变为未命中，其余命中状态不变。0010第一篇仍是人工评为2分的 P09，说明官方参考列表并不涵盖所有相关论文。

旧人工样本的排序只作诊断：P05（言语行为解释，0分）从第1名退出前30；P06（句子压缩，0分）从第1名降至第3名；P08（Siamese CBOW，0分）仍第1名。没有给新论文自动评分，也没有修改旧评分。短查询隐去了完整目标的部分约束，单凭查询通常无法恢复这些约束，这也是后续意图澄清需要研究的问题。

本轮不能得出“相关性提升”“nDCG提升”或整体效果更好的结论。官方参考ID不是完整相关性判断，未收录不等于不相关；10条人工试标也不是随机样本。预处理设计已经参考本开发集，后续需新增并按主题隔离测试任务。

## 文件与运行

旧候选池：`results/candidate_pools/a3_dev_v2/`。
新候选池：`results/candidate_pools/a3_dev_v2_bm25_v2/`。
本轮对比及复现核验：`results/retrieval_comparison/20261128T071042989489Z/`。

查询版本仍叫 a3_dev_v2；bm25-v2 是算法版本。旧300条标注模板仍对应旧候选池，没有自动迁移或覆盖。以上数据和结果目录被 Git 忽略，组员需要另行共享同版本数据。

在 WSL 项目根目录安装依赖并搜索：

```bash
uv pip install --python .venv/bin/python -r requirements-retrieval.txt
.venv/bin/python scripts/search_papers.py "multi-hop question answering" \
  --papers data/processed/litsearch_corpus/20261126T094214302110Z/papers.jsonl \
  --profile bm25-v2 --limit 10
```

省略 `--profile` 仍运行原版。新池已生成；需要重做时使用不同的输出目录（工具拒绝覆盖已有目录）：

```bash
.venv/bin/python scripts/freeze_candidate_pools.py \
  --queries data/queries/a3_dev_v2/queries.jsonl \
  --papers data/processed/litsearch_corpus/20261126T094214302110Z/papers.jsonl \
  --output results/candidate_pools/a3_dev_v2_bm25_v2_replay \
  --profile bm25-v2 --limit 30

.venv/bin/python scripts/compare_retrieval_pools.py \
  --old results/candidate_pools/a3_dev_v2 \
  --new results/candidate_pools/a3_dev_v2_bm25_v2 \
  --tasks data/evaluation/a3_dev_v2/tasks.jsonl \
  --pilot data/evaluation/a3_dev_v2/pilot_review/pilot_review_A.jsonl
```

检索和冻结脚本只使用公开查询及论文；对比脚本才读取评测区参考ID，用于事后诊断。它不是 A4 的完整相关性评分器。

## 验证与下一步

38项测试通过，包括单复数匹配、请求词过滤、否定词保留、空输入、默认版本兼容、对比输入一致性和禁止产生新标签。完整语料上，新旧版本各10条查询的候选、顺序和分数均精确复现；旧池及A人工评分文件SHA256与原记录一致。

本机生成新版索引、检索10条查询并输出300候选约7.31秒，峰值内存559,516 KiB（约546 MiB）；这是单次完整流程耗时，不是单查询延迟或严格性能基准。

先保留两个版本用于开发，不据这一小组结果切换默认值。下一步 A4 可独立实现评分工具，用手算样例验证 nDCG 等指标和缺失标签处理；真实实验评分要等对应候选的相关性审核完成。B/C仍需独立试标并共同校准“部分满足”和“架构不符”等边界，再决定正式冻结哪套候选池。
