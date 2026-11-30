# B 部分的澄清算法与复现

B 从原始查询和固定候选池生成一次可选澄清。A 提供候选池和独立评分，C 负责交互和统一重排。直接调用 `decide(query, candidates, policy="selective")`。需要澄清时，C 展示选项及论文依据，并把用户选中的选项交给重排器。直接返回、跳过和全貌均展示初始排序。 [入口](../src/intentgraph/clarification.py) · [共享接口](INTERFACES.md)

## 问题如何选出

~~~mermaid
flowchart LR
    A["查询与固定候选池"] --> B["论文—概念边及原文"]
    B --> C["同一维度上的 2–3 个方向"]
    C --> D["评估不确定性、证据与排名差异"]
    D -->|达到阈值| E["一次澄清、用户选择、C 重排"]
    D -->|分数低或证据不足| F["显示初始排序"]
~~~

1. 从标题和摘要提取短语，归一化大小写、简单词形和文本明确给出的缩写。分优先级保留原文证据。共享且相对罕见的概念连接候选论文。
2. 在方法、目标、任务或应用等维度寻找对比方向，结合文本相似度和共享概念在候选间传播一次权重。来源证据必须直接包含短语或其已确认别名。计算查询与论文的词法相似度时去掉请求套话，只有相似度达到当前池最大值一半的论文才提供直接支持。方向还要通过候选重叠、排名差异和查询条件检查。
3. 提问分数由意图权重的归一化熵、最弱选项的支持度和前十位估计排序差异组成。开发集的答案重放用来检验这种排序变化是否对读者有利。
4. `always_ask` 与 `selective` 共享选项和分数。前者在存在有效选项时提问，后者还应用价值阈值。`semantic_only` 和 `semantic_always_ask` 使用相同证据抽取、文本表示和问题筛选，关闭候选间共享概念权重。

文献中的字面对应可自动检查，证据是否支持整个选项需要人工复核。方法借鉴科研文献关键短语抽取、开放域澄清评价和提问价值建模。 [PositionRank](https://aclanthology.org/P17-1102/) · [Qulac](https://arxiv.org/abs/1907.06554) · [Rao 与 Daumé](https://aclanthology.org/P18-1255/)

## 复现开发结果

Python 3.11 可运行词法版本和测试。开发脚本每个主题取 arXiv 检索的前 40 条，再用 TF-IDF 取每条查询的前 30 篇。XML 缓存和候选文件的 SHA-256 记录在结果中。从 API 重新下载时论文版本与排序可能变化。 [arXiv API](https://info.arxiv.org/help/api/user-manual.html) · [五条决策与对照结果](../results/b_development.json)

~~~bash
python -m unittest discover -s tests -v
python scripts/verify_scaffold.py
python scripts/b_public_cases.py --snapshot data/raw/b-arxiv-dev --output data/processed/b-cases.json
python scripts/b_evaluate.py propose --cases data/processed/b-cases.json --output results/b-development/proposals.json
~~~

可选 MiniLM 向量使用 `onnxruntime==1.23.2` 和 `tokenizers==0.22.1`。编码脚本锁定模型修订，生成文件通过 `propose --embeddings <文件>` 提供给所有策略。 [MiniLM 模型](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)

~~~bash
python scripts/b_embed.py --cases data/processed/b-cases.json --model-cache data/raw/b-minilm --output data/processed/b-embeddings.json
~~~

运行 `propose --llm` 时，`llm_direct` 直接读取查询和候选标题摘要决定问什么，`graph_llm` 负责措辞并保留图谱选择的证据、选项 ID 和重排输入。两种方式使用相同的候选文本。模型连接通过 `INTENTGRAPH_MODEL_URL`、`INTENTGRAPH_MODEL`、`INTENTGRAPH_MODEL_KEY` 和 `INTENTGRAPH_MODEL_PROTOCOL`（`chat` 或 `responses`）提供。模型输出包含运行状态，程序检查结构与逐字引文。

## 以独立标注评分

- 完成 `propose` 后，用 `review --cases <候选> --proposals <决策> --output <匿名评阅文件> --method-map <方法对照>` 导出材料。相同的公开问题和选项只评一次。评阅人员从评测负责人取得固定目标和匿名评阅文件。盲审人员在隐藏方法身份和排序结果的条件下判断三个维度：选项是否沿同一维度、引文是否支持选项含义、固定用户目标是否覆盖。基于该目标记录选择、跳过或全貌。另一轮独立标注给固定池所有论文评为 0/1/2。
- `score` 接收独立评测 JSON，其中 `proposals_sha256` 绑定实际选项，`split` 取 `development` 或 `test`，正式的 `evidence_class` 为 `human`。`cases` 按 query ID 映射到 `group_id`、`task_type`（明确需求为 `clear`）、`relevance`（paper ID 到等级）和 `choices`（方法到 `Choice`）。程序调用 C 的重排器和 A 的指标，逐个重放选项并记录事后最优诊断值。`--proxy` 运行词法重排与评分代理。
- 用 `calibrate --scored <开发分数> --question-cost <单次交互代价> --output <冻结配置>` 得到阈值扫描和选中配置。测试的 `propose --calibration` 和 `score --calibration` 使用同一文件，程序核对哈希并检查主题划分。

## 使用 A 的固定池做联合对照

固定池目录包含 `manifest.json` 和 `pools.jsonl`。先生成问题与选项，然后把 `review.json` 和各查询的预定目标交给回答者，保留方法映射文件供评分使用。从评阅文件中填写 `judgment.choice`，其中 `action` 为 `select`、`skip` 或 `overview`，仅在选择时填写当前 `option_id`。把文件、人工标签和输出留在本地。

~~~bash
python scripts/b_evaluate.py propose --pool "$POOL" --output "$RUN/proposals.json"
python scripts/b_evaluate.py review --pool "$POOL" --proposals "$RUN/proposals.json" \
  --output "$RUN/review.json" --method-map "$RUN/method-map.json"
python scripts/b_evaluate.py assemble-judgments --pool "$POOL" --proposals "$RUN/proposals.json" \
  --labels "$LABELS" --reviewed "$RUN/reviewed.json" --method-map "$RUN/method-map.json" \
  --response-source human --output "$RUN/judgments.json"
python scripts/b_evaluate.py score --pool "$POOL" --proposals "$RUN/proposals.json" \
  --judgments "$RUN/judgments.json" --output "$RUN/scores.json"
~~~

`LABELS` 指向经裁决后的人类 0/1/2 分标注文件。使用模型模拟作答时填写 `--response-source model-simulation`，报告保留来源。提供 `--tasks` 可保留小组的主题分组和已确认的用户类型。不同候选池、缺标或旧选项会被拒绝。优先比较 `no_ask`、`semantic_only` 与 `selective` 的成对 nDCG@10、提问与实际选择次数，再用原查询重排与始终问定位收益来源。

## 前期开发结果

10 条查询覆盖 3 个主题，其中 9 条可评分。6 条明确需求均直接返回。图谱策略提问 2 次，平均固定池内 nDCG@10 为 0.836，直接检索为 0.647，关闭共享概念权重为 0.725。加入 MiniLM 得到相同汇总分数。默认阈值与始终问的行为相同。这批结果采用探索性相关性判断、脚本回答和词法重排代理。

- **压缩** 宽泛查询给出有标题依据的「剪枝」「量化」。选择剪枝后，开发重放从 0.221 提升到 0.925。明确指定剪枝后直接返回。有图和无图在该例中取得相同分数。
- **RAG** 图谱发现「工程设计」「化学」，无图漏掉化学。候选池只有一篇高度相关的化学论文，单题分数对其名次非常敏感。
- **联邦学习** 图谱没有找到足以提问的选项。直接 LLM 给出了隐私保护方向，经代理重排将该题从 0.282 提到 0.439。该例可用于检查图谱的意图覆盖。

五例同池模型对照中，直接 LLM 提问四次，图谱约束表述提问两次。直接 LLM 在明确指定剪枝的一例询问剪枝粒度，经脚本作答后排名退步。正式结论依赖独立人工判断和 A/C 实现交接。 [完整开发结果](../results/b_development.json)
