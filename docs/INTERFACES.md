# 共享接口 v0.1

状态：三人开发的初始约定。Python 字段见 `src/intentgraph/contracts.py`；实例见 `examples/flow.json`。类型声明不自动验证真实输入，模块实现时需要按以下约定检查。

## 1. 在线可见数据

### Query

- `query_id`：字符串，稳定任务 ID。
- `text`：非空原始查询；不得拼入人工隐藏目标。

### Paper 与 Candidate

Paper：`paper_id`、`title`、`abstract`、`source` 均为字符串。缺摘要用空字符串，不能虚构；`source` 记录来源或链接。

Candidate：`paper`、`initial_rank`、`retrieval_score`。候选列表按初始排名排序，排名从 1 连续编号；论文 ID 唯一。分数必须有限，含义由检索配置记录。统一数据 ID 可带来源前缀，确定后不随模块改变。

### Evidence 与 Option

Evidence：`paper_id`、`field`（`title` 或 `abstract`）、`quote`。片段必须是对应字段中可定位的原文子串，不能把模型总结当引文；原文本身也不能因匹配困难被悄悄修改。

Option：`option_id`、`label`、`intent_text`、`evidence`。ID 在当前决策内唯一；标签给人读，意图文本给重排器使用；每个有效选项至少一个依据，且论文必须属于当前候选池。

### Decision

- `ask`：是否提问。
- `question`：若提问则非空，否则为空字符串。
- `options`：第一版提问时 2—3 个有效意图；不提问时空列表。
- `reason`：可读的决策原因。
- `scores`：数值字典，记录实际采用的启发式分数；不是已知真实收益。

跳过/全貌由页面统一提供，不塞入研究意图列表。候选为空或无法区分至少两个有依据的方向时返回不提问。不得读取人工任务类型来判断是否追问。

### Choice

- `action`：`select`、`skip` 或 `overview`。
- `option_id`：选择时是当前决策中的 ID，其他动作时为 null。

系统不提问时不产生用户 Choice，运行记录使用 `choice: null`。实验回答模拟器在独立评测区域，根据预先固定的用户目标产生 Choice；不能把完整目标直接交给排序器。

### RankedPaper

`paper_id` 与 `score`。列表顺序表示最终排名；是候选 ID 的完整排列。只展示前十篇时也保留完整日志。分数并列采用明确的稳定规则（建议原始排名优先），不得随机改变结果。

## 2. Python 入口

```python
# A
retrieve(query: Query, limit: int = 30) -> list[Candidate]
# B
decide(query: Query, candidates: list[Candidate], policy: str = "selective") -> Decision
# C
rerank(query: Query, candidates: list[Candidate], option: Option | None) -> list[RankedPaper]
```

首版 `limit=30` 是骨架默认值，真实预算由开发集与标注成本确定，冻结后各方法一致。若结果不足不能伪造补齐。

数据索引、图、模型和阈值以明确的初始化/配置方式接入，不能在函数内部悄悄下载模型或读取评测标签。A2 检索已实现：先调用 `configure_retrieval(papers_path)` 显式加载规范化论文，再调用 `retrieve(query, limit)`。返回格式不变；未初始化时报错，见 [A2 基础检索](A2_BASELINE_RETRIEVAL.md)。B 的 `decide` 已实现，见 [B 方法说明](B_METHOD.md)。C 的 `rerank` 已实现，见 [网页与统一重排](../app/README.md)。

`option=None` 仅用于原查询重排基线。跳过、全貌和不提问分支在应用层直接保留初始排序。无效 option_id 应报错或提示重选，不能自动选择第一项。

A3 开发固定池已提供：`load_frozen_pool(directory)` 返回查询与候选，并检查候选文件哈希。所有方法使用同一池版本，不在澄清或重排时重新召回；详见 [A3 开发说明](A3_QUERY_POOLS.md)。这批任务尚待人工审核，不是正式测试集。

## 3. 运行记录

最终至少保存：`schema_version`、`run_id`、`query`、`method`、`dataset_version`、`config_version`、`candidate_ids`、`initial_order`、`decision`、`choice`、`final_order`、`timings_ms`、`status`、失败信息（如适用）。

记录所用代码提交号或代码快照哈希。`status` 区分成功、失败、空候选等；失败不能静默作为普通零分结果。明确分别记录检索、决策、重排和用户等待时间。

模拟样例用 `synthetic: true`，仅演示输入输出，不是完整正式运行记录。实时与缓存记录也应区分；不记录令牌、cookie、密钥。

## 4. 评测数据隔离

- `data/queries/`：算法可见的 query_id 与 text。
- `data/evaluation/`：完整目标、回答规则、人工任务类型、group_id、split、相关性等级、理由和复核信息。
- `data/processed/`：公开论文语料与图数据。
- `results/`：方法输出，不包含隐藏目标作为算法输入。

目录隔离是一项工程约定，不是权限安全保证。代码评审还要检查算法是否越界读取。开发标签可用于校准；测试标签不能进入模型、图或阈值选择。

## 5. 指标约定（建议版）

建议等级 0=不相关、1=部分相关、2=高度相关，先共同试标再冻结。nDCG@10 使用增益 `2^grade - 1`、折扣 `log2(rank + 1)`，IDCG 在该任务完整标注的固定候选池中排序计算。因此名称应注明“固定候选池内 nDCG@10”，不冒充全库检索效果。

- 少于十篇时使用实际数量。
- IDCG=0 时记为不可定义，单独计数，不纳入平均值；各方法使用同一有效任务集合。
- 缺失标注时报出待补任务；不得自动按 0 处理。
- 退步比例用同一批有效任务的最终 nDCG 与指定基线逐任务比较，记录基线名称。
- 提问率报告全体任务的明确分母；明确需求提问率的任务类型只由评测端使用。
- 报告失败数量、覆盖率和有效任务数；不能只汇总成功样例。

正式评测前冻结这些约定。若改动，所有方法统一重算。

## 6. A4核心评测入口（2026-11-28）

`ndcg_at_k(ranking, relevance, k=10)` 已按上述增益/折扣实现，要求ranking为完整标注池的排列；缺标报错、IDCG=0返回None。`scripts/score_fixed_pool.py`读取固定池、人工标签和可选排序导出，报告同一有效集合上的初始/最终nDCG及变化、缺标、失败和提问计数。现有人工试标不足以完成真实评分。

应用的完整日志字段不变；评分用精简导出及运行命令见 [A4说明](A4_EVALUATION.md)。本轮实现的是建议指标约定，正式实验前仍需团队冻结标准。
