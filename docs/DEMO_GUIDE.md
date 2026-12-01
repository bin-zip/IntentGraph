# 课堂演示脚本（约 5 分钟）

目标：让听众在一次搜索里看到 IntentGraph 的三件事：**系统为什么要问**、**选项从哪些论文来**、**回答后排序怎么变**。

## 准备

```bash
python app/server.py --papers data/processed/demo_corpus/papers.jsonl   # 本地全库，最稳
# 或：python app/server.py --papers <papers.jsonl> --acemap              # 另加在线来源
```

Windows 上也可以直接双击 `app\start-demo.cmd`（中文版）或 `app\start-demo-en.cmd`（英文版），服务就绪后会自动打开浏览器。

浏览器打开 http://127.0.0.1:8765/?lang=zh（中文版）或 http://127.0.0.1:8765/?lang=en（英文版）。两版只差界面文字，检索和澄清结果完全相同；演示中途也可以点右上角 “English / 中文” 原地切换，当前结果不会丢。投影建议用浅色主题（右上角切换）和 1280px 以上宽度。演示前先把下面几条查询各跑一次，确认在你们的库里会提问，并记下效果最好的一条作为主线。

**中文查询。** 两版都可以直接输入中文，页面会显示实际英文检索词。下表的中文写法都会先按术语表译成与英文列相同的查询，结果一致，例如 `表格问答`、`对比学习`、`语言模型中的偏见`、`模型压缩综述`（不提问的对照）。

## 流程

1. **输入宽泛需求**，例如 `text summarization` 或 `table question answering`。系统会给出一次澄清，比如「生成式摘要 / 长文本 / 多文档摘要」或「多跳 / 数值推理 / 开放域」。
2. **讲「为什么问」**：澄清卡片顶部的仪表显示 B 的**预期收益**。B 把每篇相关候选都当作你可能要找的那篇，预测你会选哪个选项，再用同一个重排器算出它的新名次，取平均得到“问完后平均倒数名次 0.13 → 0.3”这样的估计。收益超过门槛（黄线）才提问。上面四条细项是预计能作答的比例、方向不确定性、证据支持和前十变化。可以对比 `overview of model compression`：查询明确要求全貌，系统不提问，图谱右侧显示不提问的原因。
3. **讲「选项从哪来」**：向下滚到**意图图谱**。两个高亮大圆是本轮选项，小圆是候选论文（数字为初始名次），连线是标题或摘要里的原文证据。把鼠标移到选项卡片上，图谱只高亮该方向的论文；点击任一节点可查看引用原文。
4. **讲「选了会怎样」**：每个选项卡片里都有「选它之后的前三名」预览和「前十名新面孔」数量，回答前就能看到两种选择的差别。
5. **做出选择**，切到右上角的「前后对比」视图：**名次流向图**用绿线标出上升、红线标出下降，并统计有几篇论文从十名外进入前十。
6. 收尾：点击「核查依据」展开单篇论文的原文片段，说明系统不生成摘要，所有依据都可在原文中定位。

## 演示时可能被问到

- **为什么最多只问一次？** 每多问一次都增加用户成本。B 先估计这一次提问的预期收益，不值得问就直接返回。
- **选项是 LLM 生成的吗？** 默认不是。选项来自候选论文里复现的短语和一份可审查的方向词表（默认配置 b-v4），每个选项至少有一条原文引文。另有可选的 LLM 对照臂（`llm_direct`、`graph_llm`），见 [B 方法](B_METHOD.md)。
- **比别的做法强吗？** 我们在两份语料、四种模拟用户下，比较了 RM3 伪相关反馈、随机短语、高频短语、信息增益、聚类提问和大模型（gpt-6.2-sol）直接给选项，所有方法用同一个重排器。b-v4 比 b-v2 高 0.05–0.08（MRR），胜过除聚类外的所有基线。和选项数相同的三簇聚类比，8 组里 4 组显著胜、4 组持平，没有显著输的。聚类给出的是 “Free / Deletion / noisy” 这类单词，真人很难回答；b-v4 给的是 “Summarization / Bits Back / Pruning”，每个都能点开原文。大模型的选项读起来最顺，但没有原文依据，在模拟评测里也不如 b-v4。详见 [B 方法](B_METHOD.md) 中 b-v3 / b-v4 一节。
- **分数代表检索质量吗？** 不代表。仪表上的数值是 B 自己的估计，正式质量需要用 A4 的人工标签评测。

## 备用查询（项目全库 64,183 篇上会提问）

按预期收益从高到低排列。三簇聚类一列用来现场对比“同样问一次，聚类会问什么”。

| 查询 | 中文写法 | b-v4 给出的方向 | 预期收益 | 三簇聚类的选项 |
| --- | --- | --- | ---: | --- |
| table question answering | 表格问答 | 多跳 / 数值推理 / 开放域 | 0.158 | semantic / tabular / system |
| contrastive learning | 对比学习 | 句子嵌入 / 关系抽取 / 负样本 | 0.151 | Sentence / latent / Relation |
| event extraction | 事件抽取 | 生物医学 / 论元抽取 / 事件角色 | 0.148 | supervised / Biomedical / Document |
| dialogue systems | 对话系统 | 对话管理 / 对话行为 / 对话中断 | 0.138 | Adaptive / Evaluation / errors |
| text summarization | 文本摘要 | 生成式摘要 / 长文本 / 多文档摘要 | 0.134 | knowledge / Long / using |
| math reasoning | 数学推理 | 数学应用题求解 / 数值推理 / 思维链 | 0.132 | MWPs / Explanation / Step |
| bias in language models | 语言模型中的偏见 | 文本分类 / 公平性 / 去偏方法 | 0.131 | Classification / generation / Reducing |
| misinformation detection | 虚假信息检测 | 欺骗检测 / 立场检测 / 事实核查 | 0.129 | bias / Identification / claims |
| knowledge graph completion | 知识图谱补全 | 知识库补全 / 时间感知 / 逻辑规则 | 0.122 | relation / Framework / simple |

不提问的对照：`overview of model compression` / `模型压缩综述`（明确要全貌）。不建议演示 `hallucination in large language models`（全库上给出的方向和查询关系不大）、`explainable AI` 和 `neural machine translation`（预期收益太低）。`model compression` 在全库上问的是「摘要 / 比特回传编码 / 剪枝」，因为这批候选里有不少是句子压缩的论文。代码或语料版本变化后选项可能不同，演示前请实际跑一遍。
