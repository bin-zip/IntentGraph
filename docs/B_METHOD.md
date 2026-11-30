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

## b-v2：面向自由检索的选项质量（2026-11-30）

b-v1 的方向词表围绕开发集的三个主题。全库或 Acemap 自由检索时，许多选项来自单篇标题里的 “via / using X” 短语，出现 “Explicitly Excluding”“Large Language” 这类截断或空泛的标签。`b-v2` 在不改变打分公式和阈值的前提下做了三处修改，现为默认配置：

1. **扩充方向词表**：在方法、目标、任务、应用四个维度加入约 170 个计算机科学常见方向（如关系抽取、思维链、指令微调、校准、社交媒体）。“natural language processing” 在计算机论文库中属于背景领域，不再作为选项。
2. **过滤截断与空泛短语**：全大写标题里的标签改为首字母大写（如 IN-CONTEXT LEARNING → In-Context Learning），原文引文不变。标题线索短语若停在 model / network / framework 等中心词之前（短语被截断），或以 perspective / information / paradigm 等空泛词结尾，则丢弃。
3. **线索短语需要复现**：不在词表中、只靠标题线索得到的短语，至少要在两篇主题相关论文中出现才可作为选项。

`b-v1` 原样保留，`Clarifier(profile="b-v1")` 或 `b_evaluate.py propose --profile b-v1` 可复现上文和 `results/b_development.json` 的开发结果。提案文件记录 `b_profile`，应用的 `config_version` 也包含该配置。

下表是在 ACL Anthology 2021–2024 主会与 Findings 的 13,462 篇论文（标题与摘要，仅用于本地检查）上，BM25 取前 30 篇后两个配置给出的选项。表格只用于检查选项是否可读，不代表排序质量。可用 `python scripts/b_compare_profiles.py --papers <papers.jsonl>` 在项目全库上重跑。

| 查询 | b-v1 选项 | b-v2 选项 |
| --- | --- | --- |
| model compression | Quantization / Pruning | Quantization / Pruning |
| language model compression | Quantization / Bayesian Optimization | Faithfulness / Fairness |
| retrieval augmented generation | Question Answering / Code generation | Question Answering / Code generation |
| hallucination in large language models | Vision-Guided Direct Preference Optimization / Internal States | Attention Mechanism / Active Learning |
| machine translation | Domain Adaptation / Robustness | Domain Adaptation / Robustness |
| question answering | Contrastive Learning / Targeted Fact Extraction | Data Augmentation / Chain-of-Thought |
| text summarization | BRIO Training Paradigm / Reinforcement Learning | Calibration / Uncertainty Estimation |
| named entity recognition | Explicitly Excluding / Fine-tuning | In-context Learning / Graph Neural Networks |
| knowledge distillation | Contrastive Learning / Calibrated Activation Boundary Distillation | Speech Translation / Text Classification |
| code generation | Online Modification / Comment Perspective | Instruction Tuning / Diffusion Model |
| sentiment analysis | Contrastive Learning / Machine Translation | Contrastive Learning / Self-training |
| dialogue systems | Natural Language Processing / Conversational Systems | Conversational Systems / Healthcare |
| prompt learning | Contrastive Learning / Fine-tuning | Few-Shot Learning / Contrastive Learning |
| information extraction | Span-extractive Perspective / Reinforcement Learning | Event Extraction / Relation Extraction |
| federated learning | Fine-tuning / Prompt Tuning | Text Classification / Named Entity Recognition |
| data augmentation | Contrastive Learning / Slot Information | Text Classification / Named Entity Recognition |
| instruction tuning | （不提问） | Alignment / Diversity |
| low resource languages | Machine Translation / Fine-Tuning | Machine Translation / Named Entity Recognition |
| adversarial attacks on NLP models | Label Smoothing / Randomizing Latent Representations | Adversarial training / Ensemble |
| privacy in language models | Differential Privacy / Activation Patching | Federated Learning / Fine-Tuning |
| reinforcement learning | Question Answering / Text Summarization | Named Entity Recognition / Question Answering |
| graph neural networks | Contrastive Learning / Nearest Examples | Text Classification / Link Prediction |
| speech recognition | Large Language / Maintaining Multi-Modality Alignment | Robustness / Alignment |
| multimodal large language models | Prior-LLM Context Fusion / Prompt Tuning | Reasoning / Alignment |

提问次数：b-v1 23/24，b-v2 24/24

### 目标论文模拟（两套语料）

没有人工标签时，用 `scripts/b_profile_eval.py simulate` 做 Qulac 式的答案重放：50 条宽泛查询各取前 30 篇候选，依次把每篇候选当作用户心里要找的论文（共 1,500 个目标）。模拟用户选择在目标论文标题或摘要中出现次数最多的选项，都不出现时选“先看全貌”。表中 MRR 为目标论文名次的倒数平均，“不提问”即初始排序。

| 语料 | 配置 | 提问查询 | MRR | 目标在前十 | 名次上升 / 下降 | 提问时能作答 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 项目全库（64,183 篇） | 不提问 | 0/50 | 0.1332 | 33.3% | — | — |
| 项目全库 | b-v1 | 36/50 | 0.1799 | 38.5% | 7.0% / 0.1% | 10.3% |
| 项目全库 | **b-v2** | 44/50 | **0.1936** | **43.4%** | 15.1% / 1.9% | 20.0% |
| ACL 测试库（13,462 篇） | 不提问 | 0/50 | 0.1332 | 33.3% | — | — |
| ACL 测试库 | b-v1 | 43/50 | 0.1902 | 41.1% | 12.1% / 0.7% | 15.3% |
| ACL 测试库 | **b-v2** | 47/50 | **0.2020** | **45.7%** | 18.2% / 1.5% | 21.7% |

两套语料上 b-v2 都更好，代价是名次下降的目标从 0.1% 增到 1.9%（用户选了一个方向，而目标论文属于另一个方向）。这是模拟用户、词面作答规则下的结果，不能替代人工标签评测；有了与固定池匹配的人工标签后，用 `b_profile_eval.py pool --pool <固定池> --labels <标签>` 对比两种配置在每个选项上的 nDCG@10。

曾试过两种更严格的变体，在 ACL 测试库上都没有留下：所有选项至少两篇论文支撑（提问降到 37/50，MRR 0.192）；按选项覆盖的候选比例加权（MRR 0.205，提升太小，且与模拟用户的作答规则有循环之嫌）。

### 可解释视图

`intentgraph.insight.concept_map` 把同一张论文—概念图压缩为最多 16 个概念节点：先放澄清选项，再放有维度的研究方向，最后用共享短语补足。每条边都带原文引文。页面通过 `GET /api/insight/<run_id>` 取得概念图、每个选项的预览排序（同一重排器预先计算）以及提问分数和阈值。这个接口只做解释，不写入运行记录，也不改变排序。

## b-v3 / b-v4：按期望收益选问题，并与常见基线对比（2026-11-30）

b-v2 用启发式提问分数（不确定性 × 支持度 × √(前十变化 × 区分度)）挑选项。`b-v3` 换成直接估计“问这一次能让用户要找的论文前进多少”，即一步前瞻的期望收益（EVPI 思路，见 Rao 与 Daumé 2018）。`b-v4` 在 b-v3 上改了两个设置，现为默认配置（见下）；`b-v1`、`b-v2`、`b-v3` 保留，用于复现前面的结果。

1. **候选方向**：沿用 b-v2 的四个维度和过滤规则，另加一组“研究方向”问题，允许候选池中复现的多词短语（至少 3 篇主题相关论文），并去掉截断短语（如 “word error” 后面几乎总跟 rate）、两端是虚词或空泛修饰的短语，以及论文套话（如 “equal contribution”“simple yet”）。
2. **期望收益**：把每篇主题相关候选都当作用户可能要找的论文，B 用自己的证据预测用户会选哪个选项（该论文提到最强的那个；都没提到就是“先看全貌”），再让 C 的重排器算出该论文的新名次。期望收益 = 这些论文倒数名次变化的平均值。B 在 2–3 个选项的所有组合中选收益最大的一组，收益不低于 0.005 才提问。
   - 作答预测分两档：方向写在标题里（或被标为强提及）时算用户一定会选它；只在摘要里出现时只算一半，另一半按“用户答不上来，排序不变”处理。只看标题的真人往往认不出摘要里的方向，旧版把这部分当成必答，会高估一些只在摘要中出现的方向。
   - 用户选定方向后，C 的意图文本是“查询 — focus on 方向，方向”，即方向词在意图向量中的权重是查询词的两倍。旧版两者等权，选了方向后排序动得太少。
   - 这两处改动和权重（0.5、两倍）只在开发集上选定。另试过给每个选项补几个扩展词再交给 C，lexical 用户变好、title 用户变差，没有采用。
3. **界面**：提问仪表改为显示预计能作答比例、不确定性、证据支持、前十变化和预期收益，并给出“问完后平均倒数名次 0.13 → 0.31”这样的说明。
4. **b-v4**：目标先验从“主题相关候选”改为整个候选池（每篇等权），复现短语只需 2 篇主题相关论文支持（b-v3 要 3 篇）。仍是 2–3 个选项，符合演示界面的约定。`b-v4-wide` 最多给 4 个选项，只用于评测。也试过允许单个词当方向：项目全库上分数更高，但另一份语料上会出现 “Context / Prompt / Beyond” 这样的选项，最终没有采用。

### 对比基线与评测设置

`scripts/b_baselines.py` 在同一套目标论文模拟下比较所有方法。80 条宽泛查询按序号奇偶分为开发集和测试集；参数只在项目全库的开发集上选定，下面报告测试集（40 条，每条 30 个目标）。ACL 测试库是另一份语料，没有在上面调过参。

- **公平性**：所有提问方法共用 C 的重排器和同一种意图文本（“查询 — focus on 选项，选项”），差别只在于问什么。选项越多，模拟用户越容易命中，所以按选项数对齐：b-v3、b-v4 对最多 3 个选项的基线，b-v4-wide 对 4 簇聚类。
- **不提问类**：初始 BM25 排序、只按查询重排、RM3 伪相关反馈。在“候选池里每篇都轮流当目标”的设定下，任何重新排列的 MRR 都等于不提问（倒数名次之和不变），它们只作对照。
- **提问类**：随机两个短语、出现最多的两到四个短语、TF-IDF k-means 聚类（k=2、3、4，每簇取最有区分度的词作选项，即 Scatter/Gather 式提问）、最大化候选划分熵的一对短语（信息增益），以及 b-v1、b-v2。
- **大模型基线**（gpt-6.2-sol，脚本不在仓库中）：大模型读查询和 30 篇候选后直接给出 3 个方向；或先做三簇聚类，再由大模型给每簇命名。
- **四种模拟用户**：lexical 数选项词在目标论文标题和摘要中出现的次数（主设定）；title 只看标题；noisy 有四分之一的回答随机；example 不看标签，按选项第一条证据论文与目标论文的 TF-IDF 相似度作答。
- 显著性用按查询配对的 bootstrap（2,000 次）。

### 结果

测试集 MRR。不提问为 0.1332。“对三簇”一列是 b-v4 对三簇聚类的结论。

| 语料 · 模拟用户 | b-v2 | 三簇聚类 | b-v3 | **b-v4** | b-v4 对三簇 |
| --- | ---: | ---: | ---: | ---: | --- |
| 项目全库 · lexical | 0.1848 | 0.2665 | 0.2575 | **0.2665** | 持平 |
| 项目全库 · title | 0.1755 | 0.2360 | 0.2302 | **0.2398** | 持平（p=0.27） |
| 项目全库 · noisy | 0.1740 | **0.2320** | 0.2227 | 0.2276 | 持平（p=0.75） |
| 项目全库 · example | 0.1746 | 0.1998 | 0.2260 | **0.2326** | 胜，p<0.001，28/40 |
| ACL 测试库 · lexical | 0.2008 | 0.2659 | 0.2669 | **0.2724** | 略高（p=0.10） |
| ACL 测试库 · title | 0.1906 | 0.2265 | 0.2442 | **0.2485** | 胜，p<0.001，34/40 |
| ACL 测试库 · noisy | 0.1779 | 0.2253 | **0.2415** | 0.2399 | 胜，p=0.02 |
| ACL 测试库 · example | 0.1854 | 0.2024 | 0.2314 | **0.2334** | 胜，p<0.001，33/40 |

最多 4 个选项时，b-v4-wide 对四簇聚类：项目全库 lexical 0.2968 / 0.2983、title 0.2650 / 0.2639、noisy 0.2534 / 0.2522，都持平；example 0.2611 / 0.2305，胜（p<0.001）。ACL 测试库上 title、example 显著胜，lexical 持平，noisy 略低（0.2631 / 0.2688）。

大模型基线（项目全库测试集）：在按字面作答的三种用户下几乎没有帮助（MRR 0.137–0.148），因为大模型写的是 “Neural Network Parameter Reduction” 这类概括性说法，论文原文里很少出现，模拟用户匹配不上。在不看字面的 example 用户下，大模型直接给方向得 0.2055，略高于三簇聚类（0.1998），低于 b-v3（0.2260，p=0.003）。

如实地说：

- **b-v4 是目前最好的配置**。它在每一组里都比 b-v3 高 0.005–0.01，比 b-v2 高 0.05–0.08。
- **和三簇聚类比**：选项数相同时，8 组里 4 组显著胜、4 组持平，没有显著输的；项目全库上主要是持平。之前看到的更大领先，有一部分来自只有 b-v3 用了加重方向的意图文本，统一之后差距变小。
- **b-v4 的优势在于选项能读懂、能核查**。同一条查询 model compression，三簇聚类给出 “Free / Deletion / noisy”，b-v4 给出 “Summarization / Bits Back / Pruning”，并且每个选项都附原文引文。b-v4 让目标论文名次下降的比例也低得多（项目全库 lexical 下 1.8%，聚类 8.0%）。
- 这些都是模拟用户下的结果。按字面作答的模拟用户偏向从原文抽取的标签，对大模型改写的标签不公平。它们也不能替代 A4 的人工标签评测。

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
