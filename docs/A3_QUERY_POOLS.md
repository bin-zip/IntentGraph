# A3：开发任务、数据隔离与固定候选池

2026-11-26。**已完成 A3 开发试运行；正式测试划分与正式实验候选池尚未冻结。** 按总体计划先试做约10个开发任务，再依据任务审核、候选质量和标注成本决定60—100个正式任务的规模。

2026-11-27 更新：用户已完成首轮任务审核，8条通过、2条拒绝。已生成 v2，两条改写待复核，见 [人工审核与v2修订](A3_REVIEW_V2.md)。下文为 v1 开发记录，未覆盖旧文件。

## 本次实际交付

- 取得固定版本 LitSearch 的597条官方查询及参考论文ID，文件50,621字节，经官方 LFS SHA256 核验后存入 data/evaluation。
- 从5条原始查询构造5个主题组，每组“完整查询 + 缩短查询”，共10个开发任务。
- 每个任务只用公开查询在64,183篇固定语料中检索，保留前30篇；10个池共300个查询—论文对。
- 三人标注模板各100条；按文本词数估算阅读量约18,487 / 18,481 / 18,421，A→B、B→C、C→A交叉复核。
- 25项测试通过；10个池均与重新检索结果完全一致，候选字段、ID、排名、校验值和标注覆盖均已检查。

五个主题：语言模型压缩、生成文本幻觉检测、问答、句子表示、关系抽取。主题由开发者归组；缩短查询由 AI 辅助改写，尚待人工确认，不能称为自然用户行为样本或已确认的歧义任务。

## 为什么没有立即划一个“正式测试集”

当前10个任务全部是开发集；两种查询变体在同一主题组，不允许分到不同集合。我们已经查看并调试这些任务，不能再把其中几个改名为独立测试集。

额外建立了官方查询的关联组：共享参考论文或规范化查询相同的记录通过传递关系归为一组，597条得到534组。与本次选用来源相连的记录保留在开发范围，包括原始行0、2、6、9、18、70、79、96。设计时已查看前35条原始查询，范围记录在 source_audit.json。

这种关联只检测部分重复，不保证语义主题不重叠；正式划分还需人工主题检查。其余来源记录当前未分配，不能称为未经接触的测试集。后续先扩展和审核主题组，再整组划分开发/测试，最后冻结正式版本。

## 本次发现的召回问题

10个任务中只有2个前30篇包含至少一篇官方参考论文；相关目标论文均存在且有标题摘要。另8个任务中参考论文排在30名以外。这是**对开发任务的参考目标覆盖诊断**，不是完整相关性准确率、nDCG或独立测试成绩。

未进入官方参考列表的论文仍可能相关。因此没有把它们标成0，没有把参考论文自动标成2，也没有向候选池硬塞答案。未删除未命中任务，未按命中情况替换5个主题。

**先不要完整标注这300条。** 先共同审阅10个任务的目标/改写，再抽查少量候选是否能满足完整目标。如果候选质量不足，应在开发阶段改进检索或调整候选预算，生成全新的版本，并让全部方法重新使用同一个池；不能在方法运行过程中各自增加论文。当前 v1 保留为诊断记录。

## 文件与可见范围

| 文件 | 使用范围 |
| --- | --- |
| data/queries/a3_dev_v1/queries.jsonl | 公开算法输入，仅 query_id、text |
| results/candidate_pools/a3_dev_v1/pools.jsonl | B/C 共用的查询与 Candidate[]；没有隐藏目标或参考ID列表 |
| results/candidate_pools/a3_dev_v1/manifest.json | 语料/查询/代码/候选哈希、参数与每池数量 |
| data/evaluation/a3_dev_v1/tasks.jsonl | 评测端：完整目标、来源、组别、参考ID、待审核状态 |
| data/evaluation/a3_dev_v1/splits.json | 当前 dev=10、test=0 及分组信息 |
| data/evaluation/a3_dev_v1/source_audit.json | 来源关联组、接触范围、文件校验和局限 |
| data/evaluation/a3_dev_v1/reference_diagnostic.json | 仅评测端查看的参考论文覆盖与排名诊断 |
| data/evaluation/a3_dev_v1/review/task_review.jsonl | 人工确认任务合理性，approved/user_type/answer_rule 均未自动填充 |
| data/evaluation/a3_dev_v1/review/review_A.jsonl 等 | 待人工标注，grade 与 cross_grade 均为 null |
| data/evaluation/a3_dev_v1/validation.json | 本次验收结果 |

data/evaluation 和 results 下的数据被 Git 忽略。目录隔离是工程约定，不是操作系统权限隔离；B/C 的算法不得读取隐藏目标、参考ID、划分元数据或标注文件。

## B / C 使用方式

入口脚本将 src 加入导入路径后：

```python
from intentgraph.task_prep import load_frozen_pool

pools, manifest = load_frozen_pool("results/candidate_pools/a3_dev_v1")
for item in pools:
    query = item["query"]
    candidates = item["candidates"]
    # B: decide(query, candidates)
    # C: rerank(query, candidates, selected_option)
```

loader 会检查候选文件哈希。no_ask、always_ask、selective、semantic_only、no_ask_rerank 都从相同版本加载；每次方法运行应重新加载或复制列表，避免原地修改污染其他方法。重排必须是原候选ID的完整排列。此处尚未执行 B/C 算法。

## 人工审核顺序

1. 先看 task_review.jsonl：确认完整目标与缩短查询的关系是否合理，填写 approved、reviewer、notes。user_type 不从官方 specificity 自动映射；需要人工判断。answer_rule 在澄清选项/回答流程明确后再确认。
2. 三人共同抽查5—10条论文记录，统一0/1/2标准。依据 full_goal 判断，不能只看短查询的字面匹配。
3. 若任务和候选质量可接受，再决定是否对这版完成主标；若要改查询或预算，先生成新版、重新划分标注工作，保留旧版本记录。
4. 完成主标后按 A→B、B→C、C→A 交叉复核。分歧共同裁决，保留原始意见。

暂定标准：2=直接满足核心需求；1=部分满足或对目标有实质帮助但缺关键条件；0=不满足目标。证据不足时保留 grade=null、status=uncertain，并在 reason 解释缺什么信息，不强行给0。成功标注可设 status=labeled。cross_grade/cross_reason 由交叉复核者填写。

标注模板不包含 BM25 得分、初始排名、方法名称或参考ID列表，顺序经确定性打散；这只能减少排序提示，不能保证完全盲评。本文没有生成任何相关性标签或评估提升结论。

## 复现

下载官方查询数据（可联网环境；本机当前从 Windows 调用同一脚本并直接写 WSL）：

```bash
.venv/bin/python scripts/download_litsearch_corpus.py --config query
```

以下命令复现生成流程。现有 v1 已生成，脚本会拒绝覆盖；修改任务后使用新 name 和输出目录：

```bash
.venv/bin/python scripts/prepare_a3_tasks.py --name a3_dev_v1
.venv/bin/python scripts/freeze_candidate_pools.py \
  --queries data/queries/a3_dev_v1/queries.jsonl \
  --papers data/processed/litsearch_corpus/20261126T094214302110Z/papers.jsonl \
  --output results/candidate_pools/a3_dev_v1 --limit 30
.venv/bin/python scripts/prepare_a3_review.py \
  --tasks data/evaluation/a3_dev_v1/tasks.jsonl \
  --pools results/candidate_pools/a3_dev_v1 \
  --output data/evaluation/a3_dev_v1/review
```

官方来源：[LitSearch 固定版本数据说明](https://huggingface.co/datasets/princeton-nlp/LitSearch/blob/9573fb284a1026c998df47024b888a163f0f0e25/README.md)。本次查询改写、归组及开发划分为本项目设计，不是 LitSearch 官方划分。
