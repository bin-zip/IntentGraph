# A3 人工任务审核与 v2 修订

2026-11-27。审核人：Pengbin Niu。用户提交10条任务审核记录，其中8条 approved=true，2条 approved=false；user_type、expected_action、answer_rule 仍为 null。

用户原始意见已保存：`data/evaluation/a3_dev_v1/review/task_review_human.jsonl`。query_id、full_goal、variant、public_query 与 v1 对齐；审核者姓名、批准结果和 notes 按用户提交保留，没有替用户改写审核结论。

2026-11-27 后续确认：用户回复“可以我确认”，已批准0006、0010的v2改写。当前10个任务均已通过任务措辞审核；原始8条审核不变，所有论文相关性分数仍为null。最新人工审核文件为 `data/evaluation/a3_dev_v2/review/task_review_human.jsonl`，确认前状态已保存在 review/history/before_confirmation_20261127。下文“待复核”描述为生成v2时的历史状态，以此更新为准。

## 修订内容

| 任务 | v1 查询 | v2 查询 | 当前审核状态 |
| --- | --- | --- | --- |
| ig-dev-0006 | question answering | multi-hop question answering | 待人工复核 |
| ig-dev-0010 | relation extraction | dependency-based relation extraction | 待人工复核 |

第一个改写增加多跳限定，仍未写明“分解成单跳子问题并复用单跳模型”的全部条件；第二个增加基于依存关系的限定，仍未写明非局部句法关系的全部条件。改写来自用户意见，但不是用户已经批准的新文本。

其余8条查询、完整目标、主题组、来源和候选结果不变。两条被修改任务保留 previous_human_review 与 query_revision；新 human_review.status 为 pending、reviewer 为 null。不能把旧文本的审核结果直接用于新文本。

## 新版文件

- 公开查询：`data/queries/a3_dev_v2/queries.jsonl`。
- 私有任务与来源审计：`data/evaluation/a3_dev_v2/`。
- 固定候选池：`results/candidate_pools/a3_dev_v2/`。
- 任务审核表：`data/evaluation/a3_dev_v2/review/task_review.jsonl`。其中8条已保留人工批准和姓名，仅0006、0010待确认。
- 新版相关性标注模板：同目录 `review_A.jsonl`、`review_B.jsonl`、`review_C.jsonl`，每人100条，grade 与 cross_grade 全为 null。
- 本次验证：`data/evaluation/a3_dev_v2/validation.json`。

不要将 v1 与 v2 的候选或标注模板混用。任务 ID 保持稳定，因此比较结果时必须同时记录任务/候选池版本与文件哈希。v1 查询、任务、原候选和原审核模板均保留。

## 检查结果

29项自动测试通过，包括旧文本与审核不一致时报错、重复/缺失任务ID检查、已批准查询不能被悄悄改写、改写后需要重新审核、原对象不被修改。

真实文件核验：8个未改写任务的候选与 v1 完全相同；每个池30个唯一候选、连续排名；新版300条待标注记录恰好覆盖新版候选池。两版的论文库、BM25参数和预算相同。

官方参考论文覆盖由2/10变为3/10，其中0010在新版前30篇命中1篇；0006仍未命中。由于查询发生变化，这不是同一任务上检索算法改进的对照实验，也不是完整相关性指标。不据此自动批准任务或填入标签。

## 下一步

两条新查询已获用户确认，无需重复审核。接下来对候选质量做小规模抽查，再决定检索改进与正式标注；不要立即把新版300条全部标完。当前仍是10个开发任务，正式测试集尚未划分和冻结。

## 生成命令

以下为本次已执行的命令，脚本拒绝覆盖已有版本。后续修订需使用新版本名：

```bash
.venv/bin/python scripts/revise_a3_tasks.py \
  --parent a3_dev_v1 --name a3_dev_v2 \
  --review data/evaluation/a3_dev_v1/review/task_review_human.jsonl \
  --revisions data/evaluation/a3_dev_v1/review/query_revisions_v2.json
.venv/bin/python scripts/freeze_candidate_pools.py \
  --queries data/queries/a3_dev_v2/queries.jsonl \
  --papers data/processed/litsearch_corpus/20261126T094214302110Z/papers.jsonl \
  --output results/candidate_pools/a3_dev_v2 --limit 30
.venv/bin/python scripts/prepare_a3_review.py \
  --tasks data/evaluation/a3_dev_v2/tasks.jsonl \
  --pools results/candidate_pools/a3_dev_v2 \
  --output data/evaluation/a3_dev_v2/review
```
