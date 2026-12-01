/* IntentGraph 界面脚本：查询、一轮澄清选择、排序前后对比与原文依据展示。
   只调用本地 /api 接口，无外部依赖；排序完全由后端计算，前端仅渲染与解释。 */
"use strict";

/* ---- 界面语言 ----
   中文版与英文版共用同一页面：地址加 ?lang=en / ?lang=zh，或点右上角切换。只影响界面文字，
   检索、澄清、重排与运行记录完全相同。 */
const LANG_KEY = "intentgraph-lang";
let lang = (() => {
  const fromUrl = new URLSearchParams(location.search).get("lang");
  if (fromUrl === "en" || fromUrl === "zh") return fromUrl;
  try { const saved = localStorage.getItem(LANG_KEY); if (saved === "en" || saved === "zh") return saved; } catch (_) { /* Storage may be disabled. */ }
  return "zh";
})();
const tr = (zh, english) => lang === "en" ? english : zh;

/* index.html 里的固定文字（中文为源文本）。 */
const STATIC_EN = {
  "跳到搜索框": "Skip to search", "快捷导航": "Quick navigation", "打开导航": "Open navigation", "新检索": "New search",
  "论文搜索": "Paper search", "查看意图与原文映射": "View intents and source evidence", "意图与原文映射": "Intent–evidence map",
  "实验设置": "Experiment settings", "使用说明": "Help", "IntentGraph 首页": "IntentGraph home",
  "从研究问题出发，找到有依据的论文。": "Start from a research question, end with papers you can verify.",
  "研究问题": "Research question", "输入中文或英文研究问题…": "Type a research question in English or Chinese…",
  "筛选结果": "Filter results", "筛选": "Filter", "开始检索": "Search", "论文来源": "Paper source", "可用示例": "Examples",
  "正在连接论文库…": "Connecting to the paper library…", "正在检索与分析": "Searching and analysing",
  "获取候选论文，并判断是否需要确认研究方向。": "Fetching candidate papers and deciding whether a direction needs confirming.",
  "当前进度": "Progress", "检索与分析": "Search & analyse", "确认方向": "Confirm direction", "查看结果": "Results",
  "进一步聚焦": "Narrow it down", "选择你关心的方向，或保持当前结果。每个选项都附有论文原文。":
    "Pick the direction you care about, or keep the current results. Every option is backed by quotes from the papers.",
  "仅此一问": "Only one question", "正在根据你的选择重排…": "Re-ranking for your choice…", "还没确定方向？": "Not sure yet?",
  "先看全貌": "Show me everything", "当前研究意图": "Current intent", "系统状态": "System status",
  "返回主页": "Back to home", "结果视图": "Result view", "前后对比": "Before / after", "单列": "Single list",
  "意图图谱：候选论文与研究概念": "Intent graph: candidate papers and research concepts", "收起": "Collapse",
  "候选论文与研究概念的关系图": "Graph of candidate papers and research concepts", "重新布局": "Re-layout",
  "把鼠标移到节点上查看论文标题或概念；点击节点可固定高亮，再点论文标题即可打开原文，再次点击节点取消。可拖动节点。":
    "Hover a node to see the paper title or concept; click to pin it, then click a paper title to open the paper. Click the node again to release. Nodes can be dragged.",
  "最终排序": "Final ranking", "初始排序": "Initial ranking", "名次流向": "Rank flow",
  "左侧为澄清前前十，右侧为澄清后前十；绿色上升，红色下降。": "Left: top 10 before clarifying. Right: top 10 after. Green rose, red fell.",
  "澄清前后前十名的名次变化": "Top-10 rank changes before and after clarification",
  "澄清前 · 初始排序": "Before · initial ranking", "检索返回的顺序": "Order returned by retrieval",
  "澄清后 · 保留初始排序": "After · initial ranking kept", "同一候选池": "Same candidate pool",
  "调整检索问题": "Refine the question", "显示更多论文": "Show more papers", "下载运行记录": "Download run log",
  "导出评测输入": "Export evaluation input", "查看本次运行信息": "Run details",
  "让每一次检索，都有迹可循。": "Every search, traceable to its sources.", "AI3602 课程项目": "AI3602 course project", "本地试验": "local prototype",
  "关闭导航": "Close navigation", "应用导航": "App navigation", "检索论文，确认方向，查看原文依据。": "Search papers, confirm a direction, check the source quotes.",
  "筛选当前结果": "Filter current results", "关闭筛选": "Close filter", "标题或摘要包含": "Title or abstract contains", "例如 diffusion": "e.g. diffusion",
  "只筛选列表中的论文，不改变原始排序或评测记录。": "Only filters the papers shown; rankings and logs are unchanged.",
  "清除筛选": "Clear filter", "完成": "Done", "关闭实验设置": "Close settings", "下一次检索的策略": "Strategy for the next search",
  "选择性提问": "Ask selectively", "有有效选项就提问": "Ask whenever options exist", "去掉图结构的对照": "Ablation: no graph structure",
  "直接返回初始排序": "Never ask (initial ranking)", "仅按原查询重排": "Never ask, re-rank by query",
  "所有策略使用同一重排器。设置在下一次搜索时生效。": "All strategies share one re-ranker. Takes effect on the next search.",
  "意图选项与代表论文原文依据": "Intent options and their source quotes", "关闭依据关系图": "Close evidence map",
  "开始你的第一轮检索": "Your first search", "如何使用 IntentGraph": "How to use IntentGraph", "关闭使用指南": "Close help",
  "输入研究问题": "Type a research question",
  "支持中英文研究问题；中文会先翻译为英文，页面显示实际检索词。系统根据候选论文判断是否值得追问；有合适选项时，会在结果上方出现一次澄清。":
    "English or Chinese both work; Chinese is translated locally and the actual English query is shown. The system decides from the candidate papers whether a follow-up question is worth asking; if so, one clarification appears above the results.",
  "最多确认一次方向": "Confirm a direction at most once",
  "每个选项标注「基于几篇相关论文」，可展开代表论文与原文片段。如果暂不确定方向，可选择「先看全貌」保留初始排序。":
    "Each option shows how many papers support it, and you can expand the quotes. Not sure? Choose “Show me everything” to keep the initial ranking.",
  "切换对比，核查依据": "Compare and verify",
  "用「前后对比」视图并排查看澄清前后的排序；点击论文的「查看依据」展开原文片段与名次变化说明。":
    "Use the Before / after view to see both rankings side by side; click “Check evidence” on a paper for its quotes and why it moved.",
  "正在读取数据模式…": "Reading data mode…"
};

/* 服务端返回的中文提示（错误、数据源说明、对照原因）在英文版中的说法。 */
const SERVER_EN = [
  [/^本地真实论文库 · (.+)$/, (_, profile) => `Local paper library · ${profile}`],
  [/^Acemap 在线搜索 · 需要联网，结果可能随时间变化$/, () => "Acemap online search · needs internet, results may change over time"],
  [/^模拟开发样例 · 论文、问题与初始分数均为人工构造$/, () => "Synthetic demo · papers, question and scores are hand-made"],
  [/^真实固定候选池 · 候选来自缓存，澄清与重排实时计算$/, () => "Frozen candidate pool · cached candidates, live clarification and re-ranking"],
  [/^Acemap 在线搜索失败（HTTP (\d+)）.*$/, (_, code) => `Acemap search failed (HTTP ${code}). Try again later or switch to the local library.`],
  [/^无法连接 Acemap.*$/, () => "Cannot reach Acemap. Check the network, or switch to the local library."],
  [/^Acemap .*$/, () => "Acemap returned data the app could not read. Try again later."],
  [/^没有候选论文，直接显示空结果。?$/, () => "No candidate papers; showing an empty result."],
  [/^当前对照策略不进行澄清。?$/, () => "This baseline strategy never asks."],
  [/^请输入 1–2000 个字符的检索需求。?$/, () => "Please enter a request of 1–2000 characters."],
  [/^中文查询需要启用本地翻译.*$/, () => "Chinese queries need the local translation models. Install them and restart the server."],
  [/^本地翻译模型尚未就绪.*$/, () => "Local translation models are not ready. Run scripts/prepare_translation.py."],
  [/^查询过长.*$/, () => "The query is too long to translate. Please shorten it."],
  [/^(?:本地翻译失败|未能得到完整的英文译文).*$/, () => "Local translation failed. Rephrase the Chinese or type the query in English."],
  [/^这次查询不存在或服务已重启.*$/, () => "This search no longer exists (the server may have restarted). Please search again."],
  [/^这次查询已结束.*$/, () => "This search has finished. Search again to choose."],
  [/^模拟模式只支持.*$/, () => "Synthetic mode only supports the preset examples on the page."],
  [/^模拟场景：.*$/, () => "Synthetic case: the need is already specific or asks for an overview, so the original order is kept."],
  [/^模拟问题：.*$/, () => "Synthetic question reused from the interface sample, not real B output."],
];
function serverText(message) {
  if (lang !== "en" || !message) return message;
  for (const [pattern, render] of SERVER_EN) {
    const match = message.match(pattern);
    if (match) return render(...match);
  }
  return message;
}
/* 记下页面里可翻译的固定文字及其中文原文，切换语言时原地替换，不必刷新页面。 */
const STATIC_TEXT = [], STATIC_ATTRS = [];
(() => {
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    if (STATIC_EN[node.nodeValue.trim()]) STATIC_TEXT.push([node, node.nodeValue]);
  }
  for (const node of document.querySelectorAll("[aria-label], [title], [placeholder]")) {
    for (const attribute of ["aria-label", "title", "placeholder"]) {
      const value = node.getAttribute(attribute);
      if (value && STATIC_EN[value]) STATIC_ATTRS.push([node, attribute, value]);
    }
  }
})();
function applyStaticLanguage() {
  document.documentElement.lang = tr("zh-CN", "en");
  document.title = tr("IntentGraph · 学术检索助手", "IntentGraph · Research Paper Assistant");
  document.querySelector('meta[name="description"]').content = tr("检索论文，必要时澄清一次研究方向，并排比较澄清前后的排序与原文依据。",
    "Search papers, clarify the research direction once when it helps, and compare rankings and source quotes before and after.");
  for (const [node, zh] of STATIC_TEXT) node.nodeValue = lang === "en" ? zh.replace(zh.trim(), STATIC_EN[zh.trim()]) : zh;
  for (const [node, attribute, zh] of STATIC_ATTRS) node.setAttribute(attribute, tr(zh, STATIC_EN[zh]));
  const toggle = document.getElementById("lang-toggle");
  toggle.textContent = tr("English", "中文");
  toggle.setAttribute("aria-label", tr("Switch to English", "切换到中文界面"));
  toggle.lang = tr("en", "zh-CN");
}

/* 预设示例按钮：英文版直接显示英文查询。 */
const exampleLabel = example => lang === "en" ? example.text.replace(/^./, first => first.toUpperCase()) : example.label;

/* ---- 常量 ---- */

/* 问题和模拟样例的界面翻译，保留运行记录中的原文。 */
const TRANSLATIONS = {
  "Which approach would you like to focus on?": "你更想关注哪种研究方法？",
  "How is the data distributed across the participants?": "参与方之间的数据是如何分布的？",
  "Which research goal matters most for your search?": "你更关注哪个研究目标？",
  "Which task are you trying to solve?": "你希望解决哪类任务？",
  "Which application would you like to focus on?": "你更关注哪个应用方向？",
  "Which research direction is closest to what you are looking for?": "哪个研究方向最接近你要找的？",
  "Which objective would you like to focus on?": "你更关注哪一个目标？",
  "Reduce model storage": "减少模型存储占用",
  "Reduce inference latency": "降低推理延迟",
  "Model compression for reducing storage requirements": "面向降低存储占用的模型压缩",
  "Model compression for reducing inference latency": "面向降低推理延迟的模型压缩"
};
const translate = value => lang === "en" ? value : TRANSLATIONS[value] || value;
/* B 方向词表的固定中文译名：本地翻译模型缺失或译得生硬时优先使用，不改变运行记录。 */
const GLOSSARY = {
  "bits back": "比特回传编码", "intermediate representations": "中间表示", "sequence tagging": "序列标注",
  "translation evaluation": "翻译评测", "long text": "长文本", "nested named entity": "嵌套命名实体",
  "commit message": "提交信息", "dialogue breakdowns": "对话中断", "instruction generation": "指令生成",
  "policy text": "隐私政策文本", "automatic text summarization": "自动文本摘要", "time series": "时间序列",
  "recognition rates": "识别率", "word segmentation": "分词", "global correspondence": "全局对应",
  "fact-checked claims": "已核查声明", "debiasing techniques": "去偏方法", "comprehension tests": "阅读理解测验",
  "base completion": "知识库补全", "time-aware": "时间感知", "logical rules": "逻辑规则",
  "forward transfer": "前向迁移", "visual tokenization": "视觉分词", "retrieval-augmented": "检索增强",
  "novelty detection": "新颖性检测", "causal reasoning": "因果推理", "chinese reading comprehension": "中文阅读理解",
  "tracking challenge": "追踪评测挑战", "writing prompts": "写作提示", "learner corpora": "学习者语料",
  "translation pair": "翻译语对", "quality estimation": "质量估计", "rhetorical roles": "修辞角色",
  "dialogue history": "对话历史", "user profiles": "用户画像", "microblog post": "微博帖子",
  "lexical conceptual structure": "词汇概念结构", "word similarity": "词语相似度", "static embeddings": "静态词向量",
  "key information": "关键信息", "active retrieval": "主动检索", "hallucination detection": "幻觉检测",
  "long input": "长输入", "bert compression": "BERT 压缩", "repository-level code": "仓库级代码",
  "essay scoring": "作文评分", "self-supervised": "自监督", "neuro-symbolic": "神经符号",
  "rich documents": "富格式文档", "bias calibration": "偏差校准",
  "random fields": "随机场", "intermediate layer": "中间层", "code-mixed": "语码混合", "sentiment scores": "情感分数",
  "posterior averaging": "后验平均", "ensemble distillation": "集成蒸馏", "adversarial text": "对抗文本",
  "function approximation": "函数逼近", "modality-specific": "模态特定", "semantic analysis": "语义分析",
  "combinatory categorial grammar": "组合范畴语法", "bias mitigation": "偏见缓解", "event role": "事件角色",
  "word alignment": "词对齐", "statistical machine translation": "统计机器翻译", "sentence extraction": "句子抽取",
  "entity ranking": "实体排序", "explicit mention-mention coreference modeling": "显式指称间共指建模",
  "weakly supervised": "弱监督", "differential equations": "微分方程", "architecture selection": "结构选择",
  "inverse problems": "逆问题", "sample quality": "样本质量", "long document": "长文档",
  "generated stories": "生成的故事", "story ending": "故事结局", "event graph": "事件图",
  "emotion database": "情感数据库", "massively multilingual": "大规模多语言", "search space": "搜索空间",
  "personalized response generation": "个性化回复生成", "background knowledge": "背景知识",
  "scientific articles": "科学文献", "paraphrase corpus": "复述语料", "multi-modal": "多模态",
  "sub-word": "子词", "corpus mining": "语料挖掘", "weight pruning": "权重剪枝",
  "quantization": "量化", "pruning": "剪枝", "knowledge distillation": "知识蒸馏", "tensor decomposition": "张量分解",
  "sparse optimization": "稀疏优化", "low rank approximation": "低秩近似", "weight sharing": "权重共享",
  "differential privacy": "差分隐私", "secure aggregation": "安全聚合", "robust aggregation": "鲁棒聚合",
  "graph retrieval": "图检索", "graph rag": "图增强检索生成", "dense retrieval": "稠密检索", "sparse retrieval": "稀疏检索",
  "query rewriting": "查询改写", "query expansion": "查询扩展", "iterative retrieval": "迭代检索",
  "contrastive learning": "对比学习", "reinforcement learning": "强化学习", "supervised learning": "监督学习",
  "prompt tuning": "提示调优", "fine tuning": "微调", "in context learning": "上下文学习", "self training": "自训练",
  "vertical federated learning": "纵向联邦学习", "horizontal federated learning": "横向联邦学习",
  "memory footprint": "内存占用", "inference latency": "推理延迟", "energy efficiency": "能效",
  "communication efficiency": "通信效率", "privacy preservation": "隐私保护", "privacy protection": "隐私保护",
  "robustness": "鲁棒性", "fairness": "公平性", "factual accuracy": "事实准确性", "hallucination": "幻觉",
  "interpretability": "可解释性", "domain adaptation": "领域自适应", "data heterogeneity": "数据异质性", "reasoning": "推理",
  "question answering": "问答", "text summarization": "文本摘要", "information extraction": "信息抽取", "code generation": "代码生成",
  "medical imaging": "医学影像", "healthcare": "医疗健康", "edge devices": "边缘设备", "mobile devices": "移动设备",
  "scientific literature": "科学文献", "software engineering": "软件工程", "chemistry": "化学", "finance": "金融",
  "robotics": "机器人", "natural language processing": "自然语言处理", "conversational systems": "对话系统", "engineering design": "工程设计",
  "graph neural network": "图神经网络", "diffusion model": "扩散模型", "data augmentation": "数据增强",
  "adversarial training": "对抗训练", "active learning": "主动学习", "meta learning": "元学习", "transfer learning": "迁移学习",
  "few shot learning": "小样本学习", "zero shot learning": "零样本学习", "chain of thought": "思维链", "instruction tuning": "指令微调",
  "low rank adaptation": "低秩适配", "adapter": "适配器", "mixture of experts": "混合专家", "retrieval augmented generation": "检索增强生成",
  "curriculum learning": "课程学习", "multi task learning": "多任务学习", "self supervised learning": "自监督学习",
  "semi supervised learning": "半监督学习", "unsupervised learning": "无监督学习", "preference optimization": "偏好优化",
  "reinforcement learning from human feedback": "基于人类反馈的强化学习", "prompt engineering": "提示工程", "synthetic data": "合成数据",
  "knowledge graph": "知识图谱", "continual learning": "持续学习", "federated learning": "联邦学习", "attention mechanism": "注意力机制",
  "variational autoencoder": "变分自编码器", "generative adversarial network": "生成对抗网络", "pre training": "预训练", "pretraining": "预训练",
  "data selection": "数据选择", "beam search": "束搜索", "decoding strategy": "解码策略", "sparse attention": "稀疏注意力",
  "early exit": "早退机制", "speculative decoding": "推测解码", "model merging": "模型合并", "ensemble": "集成学习",
  "graph convolution": "图卷积", "contrastive decoding": "对比解码", "self consistency": "自洽性", "multi agent": "多智能体",
  "tool learning": "工具学习", "self reflection": "自我反思", "human feedback": "人类反馈", "weak supervision": "弱监督",
  "distant supervision": "远程监督", "back translation": "回译", "masked language modeling": "掩码语言建模", "word embedding": "词向量",
  "convolutional neural network": "卷积神经网络", "recurrent neural network": "循环神经网络", "lstm": "长短期记忆网络",
  "bayesian inference": "贝叶斯推断", "gradient descent": "梯度下降", "evolutionary algorithm": "进化算法",
  "monte carlo tree search": "蒙特卡洛树搜索", "imitation learning": "模仿学习", "offline reinforcement learning": "离线强化学习",
  "policy gradient": "策略梯度", "q learning": "Q 学习", "neural architecture search": "神经架构搜索",
  "efficiency": "效率", "calibration": "校准", "explainability": "可解释性", "safety": "安全性", "toxicity": "毒性内容",
  "social bias": "社会偏见", "generalization": "泛化能力", "faithfulness": "忠实性", "scalability": "可扩展性",
  "uncertainty estimation": "不确定性估计", "data efficiency": "数据效率", "memory efficiency": "内存效率", "long context": "长上下文",
  "alignment": "对齐", "jailbreak": "越狱攻击", "factuality": "事实性", "out of distribution": "分布外泛化",
  "compositional generalization": "组合泛化", "sample efficiency": "样本效率", "convergence": "收敛性", "trustworthiness": "可信性",
  "controllability": "可控性", "diversity": "多样性", "consistency": "一致性", "accessibility": "无障碍",
  "machine translation": "机器翻译", "named entity recognition": "命名实体识别", "sentiment analysis": "情感分析",
  "text classification": "文本分类", "relation extraction": "关系抽取", "dialogue generation": "对话生成", "speech recognition": "语音识别",
  "image captioning": "图像描述", "visual question answering": "视觉问答", "semantic parsing": "语义解析", "fact checking": "事实核查",
  "commonsense reasoning": "常识推理", "mathematical reasoning": "数学推理", "text generation": "文本生成", "document retrieval": "文档检索",
  "event extraction": "事件抽取", "entity linking": "实体链接", "natural language inference": "自然语言推理",
  "reading comprehension": "阅读理解", "summarization": "摘要生成", "speech translation": "语音翻译", "text to sql": "文本转 SQL",
  "keyphrase extraction": "关键短语抽取", "stance detection": "立场检测", "hate speech detection": "仇恨言论检测",
  "misinformation detection": "虚假信息检测", "paraphrase generation": "复述生成", "grammatical error correction": "语法纠错",
  "dependency parsing": "依存句法分析", "coreference resolution": "指代消解", "image classification": "图像分类",
  "object detection": "目标检测", "semantic segmentation": "语义分割", "link prediction": "链接预测", "node classification": "节点分类",
  "recommendation": "推荐", "anomaly detection": "异常检测", "time series forecasting": "时间序列预测",
  "text to image generation": "文生图", "story generation": "故事生成", "data to text generation": "数据到文本生成",
  "biomedical": "生物医学", "clinical": "临床", "legal": "法律", "education": "教育", "social media": "社交媒体",
  "e commerce": "电子商务", "mental health": "心理健康", "news articles": "新闻", "autonomous driving": "自动驾驶",
  "low resource languages": "低资源语言", "scientific discovery": "科学发现", "customer service": "客户服务",
  "cybersecurity": "网络安全", "climate": "气候", "law": "法律", "medicine": "医学", "drug discovery": "药物发现",
  "electronic health records": "电子病历", "smart contracts": "智能合约", "internet of things": "物联网",
  "recommender systems": "推荐系统", "search engines": "搜索引擎", "programming": "编程",
  "conditional random field": "条件随机场", "heterogeneous graph": "异构图", "hybrid retrieval": "混合检索",
  "bayesian optimization": "贝叶斯优化", "language agents": "语言智能体", "activation patching": "激活修补",
  "contrastive pretraining": "对比预训练", "data distillation": "数据蒸馏", "prompt compression": "提示压缩",
  /* b-v3 常见的复现短语方向 */
  "zero shot": "零样本", "few shot": "少样本", "low resource": "低资源", "cross lingual": "跨语言", "cross lingual transfer": "跨语言迁移",
  "cross modal": "跨模态", "cross document": "跨文档", "multi hop": "多跳", "adversarial examples": "对抗样本",
  "catastrophic forgetting": "灾难性遗忘", "math word problems": "数学应用题", "message passing": "消息传递",
  "event arguments": "事件论元", "event triggers": "事件触发词", "event mentions": "事件提及", "event understanding": "事件理解",
  "entity mentions": "实体提及", "entity boundary": "实体边界", "unseen entities": "未见实体", "error rate": "错误率",
  "emotion recognition": "情感识别", "extractive summarization": "抽取式摘要", "fact verification": "事实验证",
  "open domain question answering": "开放域问答", "long document question answering": "长文档问答", "knowledge base": "知识库",
  "external knowledge": "外部知识", "information seeking": "信息寻求", "complex questions": "复杂问题",
  "commonsense inference": "常识推断", "temporal knowledge graph": "时序知识图谱", "safety alignment": "安全对齐",
  "alignment training": "对齐训练", "bias detection": "偏见检测", "decision making": "决策", "privacy preserving": "隐私保护",
  "differentially private": "差分隐私", "dialogue policy": "对话策略", "dialogue context": "对话上下文",
  "response generation": "回复生成", "empathetic response": "共情回复", "evaluation metric": "评价指标",
  "automatic metric": "自动评价指标", "reference free": "无参考评价", "translation quality": "翻译质量",
  "generation quality": "生成质量", "story evaluation": "故事评价", "story visualization": "故事可视化",
  "multimodal hallucination": "多模态幻觉", "visually grounded": "视觉落地", "hard negative": "难负例",
  "label representations": "标签表示", "word representations": "词表示", "embedding spaces": "嵌入空间",
  "computational cost": "计算开销", "self attention": "自注意力", "multilingual bert": "多语言 BERT", "pos tagging": "词性标注",
  "rating prediction": "评分预测", "public opinion": "舆情", "sentiment intensity": "情感强度", "hate speech": "仇恨言论",
  "hateful content": "仇恨内容", "code snippets": "代码片段", "code switched": "语码转换", "asr transcripts": "语音识别转写",
  "joint goal accuracy": "联合目标准确率", "salient content": "显著内容", "context compression": "上下文压缩",
  "coherent topics": "连贯主题", "open ended": "开放式生成", "high fidelity": "高保真", "continuous space": "连续空间",
  "generative approaches": "生成式方法", "chinese gec": "中文语法纠错",
  "math word problem solver": "数学应用题求解", "numerical reasoning": "数值推理", "multi step reasoning": "多步推理",
  "open domain": "开放域", "sentence embeddings": "句子嵌入", "negative samples": "负样本", "deception detection": "欺骗检测",
  "emerging events": "新兴事件", "clinical notes": "临床记录", "entity recognition": "实体识别",
  "dense passage retrieval": "稠密段落检索", "multi document summarization": "多文档摘要", "abstractive summarization": "生成式摘要",
  "dialogue management": "对话管理", "dialogue acts": "对话行为", "argument extraction": "论元抽取", "entity typing": "实体类型标注",
  "evaluation metrics": "评价指标", "human evaluation": "人工评价", "semantic textual similarity": "语义文本相似度",
  "product reviews": "商品评论", "legal documents": "法律文书", "source code": "源代码"
};
/* 与后端 normalize_word 相同的简单词形归一，使 Fine-Tuning / fine tuning / Recommendations 命中同一译名。 */
function glossaryKey(label) {
  return (label.toLowerCase().match(/[\p{L}\p{N}]+/gu) || []).map(word =>
    word.length > 4 && word.endsWith("ies") ? word.slice(0, -3) + "y"
      : word.length > 3 && word.endsWith("s") && !/(ss|us|is)$/.test(word) ? word.slice(0, -1) : word
  ).join(" ");
}
const GLOSSARY_INDEX = new Map(Object.entries(GLOSSARY).map(([term, zh]) => [glossaryKey(term), zh]));
const glossary = label => GLOSSARY_INDEX.get(glossaryKey(label || ""));

function optionLabel(option, run = currentRun) {
  if (lang === "en") return option.label;
  const chinese = glossary(option.label) || run?.translation?.labels_zh?.[option.option_id] || translate(option.label);
  return chinese === option.label ? option.label : `${chinese}（${option.label}）`;
}
function optionIntent(option, run = currentRun) {
  const label = lang === "en" ? null : glossary(option.label) || run?.translation?.labels_zh?.[option.option_id];
  if (label) return `研究方向：${label}`;
  /* b-v3 在意图文本末尾重复一次方向名，用于加重该方向；界面上不重复显示。 */
  const text = option.intent_text || option.label, repeat = `, ${option.label}`.toLowerCase();
  return translate(text.toLowerCase().endsWith(repeat) ? text.slice(0, -repeat.length) : text);
}

/* 与后端 TF-IDF 重排相同的停用词口径，仅用于解释匹配概念，不参与排序。 */
const RERANK_STOPWORDS = new Set("a an and are as at be by for from in is it of on or that the this to with".split(" "));

/* 摘要关键词提取的英文停用词，仅用于「核查依据」抽屉里的展示性关键词。 */
const KEYWORD_STOPWORDS = new Set("about after based been between both demonstrate different from have into more most other paper present proposed results show study than that their these this those through using which with".split(" "));

/* ---- 页面状态 ---- */

/* 当前配置、最近一次运行与进行中的请求序号；
   originalOrder 记录主列表当前展示初始排序（true）还是最终排序（false）。 */
let config;
let currentRun = null;
let requestNumber = 0;
let busy = false;
let compareMode = false;
let originalOrder = false;

/* ---- DOM 工具 ---- */

const byId = id => document.getElementById(id);
const show = (id, visible) => { byId(id).hidden = !visible; };

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.classList.add("icon");
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
  use.setAttribute("href", `#icon-${name}`);
  svg.append(use);
  return svg;
}

/* LitSearch 的 corpusid 就是 Semantic Scholar 的 Corpus ID，可直接跳到单篇论文页；
   本地库的 source 字段只指向整个数据集目录，作为没有 ID 时的后备。 */
function sourceLink(paper) {
  const corpus = /^litsearch:(\d+)$/.exec(paper.paper_id || "");
  if (corpus) return `https://api.semanticscholar.org/CorpusID:${corpus[1]}`;
  try {
    const url = new URL(paper.source);
    if (url.protocol === "http:" || url.protocol === "https:") return url.href;
  } catch (_) { /* 来源不一定是链接。 */ }
  return null;
}

/* 论文标题链接：意图图谱详情、选项依据、选项预览与依据关系图都和结果列表一样可点开原文。 */
function paperTitle(paper, text, {className, withIcon = true} = {}) {
  const href = sourceLink(paper);
  if (!href) return element("span", text, className);
  const link = element("a", text, className ? `${className} paper-link` : "paper-link");
  link.href = href;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  link.title = paper.title ? tr(`在新标签页打开：${paper.title}`, `Open in a new tab: ${paper.title}`) : "";
  if (withIcon) link.append(icon("external"));
  return link;
}

/* ---- 运行数据取用 ---- */

const candidateMap = run => new Map(run.candidates.map(candidate => [candidate.paper.paper_id, candidate]));

function selectedOption(run) {
  return run.choice?.action === "select"
    ? (run.decision?.options || []).find(option => option.option_id === run.choice.option_id) || null
    : null;
}

const optionPaperCount = option => new Set(option.evidence.map(evidence => evidence.paper_id)).size;

/* 是否真正发生了重排：只有确认方向或对照重排策略才标注名次变化。 */
const rerankActive = run => run.status === "success" && (!!selectedOption(run) || run.method === "no_ask_rerank");

/* 用完整词展示标题和摘要中的匹配。 */
const tokenize = text => (text.toLowerCase().match(/[\p{L}\p{N}]+/gu) || []).filter(term => !RERANK_STOPWORDS.has(term));

function matchedConcepts(run, paper) {
  const option = selectedOption(run);
  if (!option) return [];
  const paperTerms = new Set(tokenize(`${paper.title} ${paper.abstract}`));
  return [...new Set(tokenize(option.label))].filter(term => paperTerms.has(term)).slice(0, 4);
}

/* B 的决策原因为英文，界面显示中文；运行记录保留原文。 */
const REASONS = [
  [/^Fewer than two candidate papers\.?/, () => "候选论文不足两篇，无法比较方向。"],
  [/^The query explicitly requests an overview\.?/, () => "查询明确要求综述或全貌，直接返回结果。"],
  [/^Fewer than two candidates support the query topic\.?/, () => "与查询主题足够相关的候选不足两篇。"],
  [/^No two contrastive directions with sufficient paper evidence\.?/, () => "候选池里找不到两个都有足够原文证据、又彼此可区分的方向。"],
  [/^The query specifies a focus and the pool supports no other clear distinction\.?/, () => "查询已经指定了研究重点，候选池中没有其他清晰可区分的方向。"],
  [/^Found (\d) literature-supported directions for (\w+)\.?/, (_, n, role) => `在候选论文中找到 ${n} 个有原文依据的「${roleName(role)}」方向。`],
  [/^ ?Ask score (\d+\.\d+), threshold (\d+\.\d+)\.?/, (_, score, threshold) => `提问价值 ${score}，阈值 ${threshold}。`],
  [/^ ?Expected reciprocal-rank gain (-?\d+\.\d+), minimum (\d+\.\d+)\.?/, (_, gain, minimum) => `预期名次收益 ${gain}，门槛 ${minimum}。`],
  [/^ ?An eligible question is always asked by this policy\.?/, () => "当前策略在有有效选项时总是提问。"],
];
function reasonText(reason) {
  if (!reason) return reason;
  if (lang === "en") return serverText(reason);
  let rest = reason, output = "";
  while (rest) {
    const match = REASONS.map(([pattern, render]) => [rest.match(pattern), render]).find(([found]) => found);
    if (!match) return output + rest;
    output += match[1](...match[0]);
    rest = rest.slice(match[0][0].length);
  }
  return output;
}

/* ---- 状态与意图文案 ---- */

/* 诚实的系统状态：按真实运行情况描述，不渲染「深度思考」。 */
function statusLine(run) {
  if (run.status === "awaiting_choice") {
    return {badge: tr("待确认", "Needs input"), tone: "warn", text: tr("检测到多个可能方向，建议确认一次", "Several plausible directions found; one quick question"), note: reasonText(run.decision?.reason) || ""};
  }
  if (run.status === "error") {
    return {badge: tr("运行失败", "Failed"), tone: "warn", text: tr("本次运行失败", "This run failed"), note: serverText(run.error?.message) || tr("未生成有效的排序。", "No valid ranking was produced.")};
  }
  if (run.status === "empty") {
    return {badge: tr("无结果", "No results"), tone: "neutral", text: tr("没有候选论文", "No candidate papers"), note: reasonText(run.decision?.reason) || tr("可以换一种说法再试。", "Try wording it differently.")};
  }
  const option = selectedOption(run);
  if (option) {
    return {badge: "", tone: "", text: tr(`已按「${optionLabel(option, run)}」重排`, `Re-ranked for “${optionLabel(option, run)}”`),
      note: tr("同一候选池内重排；仅使用标题、摘要与你确认的意图文本。", "Re-ranked within the same pool, using only titles, abstracts and the intent you confirmed.")};
  }
  if (run.choice?.action === "skip") {
    return {badge: tr("已跳过", "Skipped"), tone: "neutral", text: tr("用户选择跳过，保留原始排序", "You skipped; the original ranking is kept"), note: reasonText(run.decision?.reason) || ""};
  }
  if (run.choice?.action === "overview") {
    return {badge: tr("先看全貌", "Overview"), tone: "neutral", text: tr("用户选择先看全貌，保留原始排序", "You chose the overview; the original ranking is kept"), note: reasonText(run.decision?.reason) || ""};
  }
  if (run.method === "no_ask") {
    return {badge: tr("对照策略", "Baseline"), tone: "neutral", text: tr("按对照策略直接返回结果", "Baseline strategy: results returned directly"), note: tr("当前策略不提问，保留检索得到的初始排序。", "This strategy never asks and keeps the retrieval order.")};
  }
  if (run.method === "no_ask_rerank") {
    return {badge: tr("对照策略", "Baseline"), tone: "neutral", text: tr("不提问，仅按原查询重排", "No question; re-ranked by the original query"), note: tr("对照策略：同一候选池，仅用原始查询重新打分。", "Baseline: same pool, re-scored with the original query only.")};
  }
  return {badge: tr("无需澄清", "No question needed"), tone: "", text: tr("本轮直接返回初始排序", "Initial ranking returned directly"), note: reasonText(run.decision?.reason) || ""};
}

function intentText(run) {
  const option = selectedOption(run);
  if (option) return optionIntent(option, run);
  if (run.choice?.action === "overview") return tr("了解整体研究方向", "An overview of the field");
  return run.query.text;
}

function setStep(current) {
  ["step-search", "step-clarify", "step-results"].forEach((id, index) => {
    const step = byId(id);
    step.classList.toggle("active", index === current);
    step.classList.toggle("complete", index < current);
    if (index === current) step.setAttribute("aria-current", "step");
    else step.removeAttribute("aria-current");
  });
}

function setBusy(value) {
  busy = value;
  byId("search-button").disabled = value || !config;
  byId("search-button-label").textContent = value ? tr("处理中…", "Working…") : tr("开始检索", "Search");
  document.querySelectorAll(".option-button, #overview, .example-button, #retry-query, #search-source")
    .forEach(node => { node.disabled = value; });
  byId("search-form").setAttribute("aria-busy", String(value));
}

function showError(message) {
  byId("error-message").dataset.raw = message;
  byId("error-message").textContent = serverText(message);
  byId("error").hidden = false;
}

function clearError() {
  byId("error").hidden = true;
  byId("error-message").textContent = "";
}

/* ---- 本地 API ---- */

async function post(path, body) {
  const response = await fetch(path, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || tr("请求失败，请重试。", "Request failed. Please try again."));
  return result;
}

/* ---- 渲染：状态条 ---- */

function renderStatus(run) {
  const status = statusLine(run);
  byId("current-intent").textContent = intentText(run);
  const badge = byId("intent-status-badge");
  badge.textContent = status.badge;
  badge.className = "system-chip" + (status.tone ? ` ${status.tone}` : "");
  badge.hidden = !status.badge || !!selectedOption(run);
  byId("system-status").textContent = status.text;
  byId("system-reason").textContent = status.note;
  show("status-bar", true);
  byId("live-status").textContent = status.text;
}

/* ---- 渲染：澄清卡片 ---- */

function renderClarification(run) {
  byId("question").textContent = translate(run.decision.question);
  const container = byId("options");
  container.replaceChildren();
  const papers = candidateMap(run);
  for (const option of run.decision.options) {
    const card = element("div", undefined, "option");
    const button = element("button", undefined, "option-button");
    button.type = "button";
    const direction = element("div", undefined, "option-direction");
    direction.append(element("strong", optionLabel(option, run)));
    if (option.intent_text) direction.append(element("span", optionIntent(option, run), "option-meta"));
    button.append(direction, element("span", tr("按此方向重排", "Re-rank this way"), "option-select-indicator"));
    button.addEventListener("click", () => choose(run.run_id, "select", option.option_id));
    card.append(button);
    if (option.evidence.length) {
      const details = element("details", undefined, "option-evidence-details");
      details.append(element("summary", tr(`选项依据（${optionPaperCount(option)} 篇论文原文）`, `Evidence (quotes from ${optionPaperCount(option)} papers)`)));
      for (const evidence of option.evidence) {
        const block = element("div", undefined, "evidence-item");
        const candidate = papers.get(evidence.paper_id);
        const heading = element("p");
        heading.append(paperTitle(candidate?.paper || {paper_id: evidence.paper_id}, candidate?.paper.title || evidence.paper_id));
        block.append(heading);
        block.append(element("blockquote", evidence.quote));
        details.append(block);
      }
      card.append(details);
    }
    container.append(card);
  }
}

/* ---- 渲染：论文条目与依据抽屉 ---- */

function deltaBadge(run, candidate, position) {
  const delta = candidate.initial_rank - position;
  const badge = element("span", undefined, `rank-delta${delta > 0 ? " up" : delta < 0 ? " down" : ""}`);
  if (delta !== 0) badge.append(icon("arrow"));
  badge.append(element("span", delta > 0 ? `+${delta}` : delta < 0 ? String(delta) : "—"));
  badge.title = delta > 0 ? tr(`较初始排序上升 ${delta} 位`, `Up ${delta} from the initial ranking`)
    : delta < 0 ? tr(`较初始排序下降 ${-delta} 位`, `Down ${-delta} from the initial ranking`) : tr("名次不变", "Unchanged");
  return badge;
}

function citingOptions(run, paperId) {
  return (run.decision?.options || []).filter(option => option.evidence.some(evidence => evidence.paper_id === paperId));
}

function buildDrawer(run, candidate) {
  const paper = candidate.paper;
  const drawer = element("div", undefined, "paper-inline-drawer");

  const facts = element("dl", undefined, "evidence-facts");
  const addFact = (term, value) => {
    const row = element("div");
    row.append(element("dt", term), element("dd", value));
    facts.append(row);
  };
  addFact(tr("初始排名", "Initial rank"), tr(`第 ${candidate.initial_rank} 位`, `#${candidate.initial_rank}`));
  const finalIndex = run.final_order.indexOf(paper.paper_id);
  if (run.status === "success" && finalIndex >= 0) {
    const delta = candidate.initial_rank - (finalIndex + 1);
    addFact(tr("最终排名", "Final rank"), tr(
      `第 ${finalIndex + 1} 位（${delta > 0 ? `上升 ${delta}` : delta < 0 ? `下降 ${-delta}` : "名次不变"}）`,
      `#${finalIndex + 1} (${delta > 0 ? `up ${delta}` : delta < 0 ? `down ${-delta}` : "unchanged"})`));
  }
  if (paper.source) addFact(tr("来源", "Source"), paper.source);

  const citing = citingOptions(run, paper.paper_id);
  if (citing.length) {
    drawer.append(element("p", tr("原文依据", "Source quotes"), "evidence-subtitle"));
    for (const option of citing) {
      for (const evidence of option.evidence.filter(item => item.paper_id === paper.paper_id)) {
        const card = element("div", undefined, "quote-card");
        card.append(element("span", tr(`选项依据 · ${optionLabel(option, run)}`, `Evidence for · ${optionLabel(option, run)}`)));
        card.append(element("blockquote", evidence.quote));
        drawer.append(card);
      }
    }
  } else if (run.decision?.options.length) {
    drawer.append(element("p", tr("原文依据", "Source quotes"), "evidence-subtitle"));
    drawer.append(element("p", tr("本轮澄清未引用这篇论文作为任何选项的代表文献。", "This paper is not quoted as evidence for any option in this question.")));
  }

  const abstractText = paper.abstract.trim();
  if (abstractText) {
    const sentences = Array.from(new Intl.Segmenter(undefined, {granularity: "sentence"}).segment(paper.abstract), part => part.segment);
    const summary = sentences.find(sentence => /\b(we (?:propose|present|introduce|show)|this (?:paper|study) (?:presents|proposes|investigates))\b/i.test(sentence)) || sentences[0];
    drawer.append(element("p", tr("一句话概括", "In one sentence"), "evidence-subtitle"), element("p", summary.trim()));
    const terms = new Map();
    for (const term of paper.abstract.toLowerCase().match(/\b[a-z][a-z-]{3,}\b/g) || []) {
      if (!KEYWORD_STOPWORDS.has(term)) terms.set(term, (terms.get(term) || 0) + 1);
    }
    const keywords = [...terms.keys()].sort((a, b) => terms.get(b) - terms.get(a)).slice(0, 5);
    if (keywords.length) drawer.append(element("p", tr("摘要关键词", "Abstract keywords"), "evidence-subtitle"), element("p", keywords.join(" · ")));
    drawer.append(element("p", tr("摘要", "Abstract"), "evidence-subtitle"));
    const abstract = element("div", undefined, "paper-abstract-full");
    abstract.append(element("p", paper.abstract));
    drawer.append(abstract);
  }

  drawer.append(facts);
  const option = selectedOption(run);
  const explanation = element("div", undefined, "ranking-explanation");
  if (rerankActive(run) && finalIndex >= 0) {
    const delta = candidate.initial_rank - (finalIndex + 1);
    const from = candidate.initial_rank, to = finalIndex + 1;
    explanation.append(element("p", lang === "en"
      ? `After re-ranking this paper ${delta > 0 ? `rose from #${from} to #${to}` : delta < 0 ? `fell from #${from} to #${to}` : `stayed at #${to}`}.`
      : `重排后，这篇论文${delta > 0 ? `从第 ${from} 位上升到第 ${to} 位` : delta < 0 ? `从第 ${from} 位下降到第 ${to} 位` : `仍在第 ${to} 位`}。`));
    const paperTerms = new Set(tokenize(`${paper.title} ${paper.abstract}`));
    const queryMatches = [...new Set(tokenize(run.query.text))].filter(term => paperTerms.has(term));
    const none = tr("无", "none"), joiner = tr("、", ", ");
    explanation.append(element("p", tr(`原查询匹配词：`, "Query words matched: ") + (queryMatches.join(joiner) || none)));
    const concepts = matchedConcepts(run, paper);
    if (option) {
      explanation.append(element("p", tr(`所选方向「${optionLabel(option, run)}」的匹配词：`, `Words matched from “${optionLabel(option, run)}”: `) + (concepts.join(joiner) || none)));
    }
    explanation.append(element("p", tr("重排比较同一批候选论文的文本相关性，系统给出的原文引用用于佐证澄清选项。",
      "Re-ranking compares text relevance within the same candidates; the quotes only back up the clarification options.")));
  } else {
    explanation.textContent = tr("当前为检索得到的初始顺序。确认一个方向后，可在此查看重排带来的名次变化。",
      "This is the initial retrieval order. Confirm a direction to see how re-ranking moves this paper.");
  }
  drawer.append(explanation);
  return drawer;
}

function renderPaper(run, candidate, position, {titleTag = "h3", withDelta, withDrawer}) {
  const paper = candidate.paper;
  const item = element("li", undefined, "paper");

  const rankColumn = element("div", undefined, "paper-rank");
  rankColumn.append(element("span", String(position).padStart(2, "0"), "rank"));
  if (withDelta) rankColumn.append(deltaBadge(run, candidate, position));
  item.append(rankColumn);

  const content = element("div");
  const heading = element(titleTag, undefined, titleTag === "h3" ? "paper-title" : undefined);
  const href = sourceLink(paper);
  if (href) {
    const link = element("a", paper.title || tr("无标题", "Untitled"));
    link.href = href;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.append(icon("external"));
    heading.append(link);
  } else {
    heading.textContent = paper.title || tr("无标题", "Untitled");
  }
  content.append(heading);

  const meta = element("div", undefined, "paper-meta");
  meta.append(element("span", paper.paper_id));
  meta.append(element("span", tr(`初始第 ${candidate.initial_rank} 位`, `Initially #${candidate.initial_rank}`)));

  if (paper.abstract) content.append(element("p", paper.abstract, "paper-summary"));

  if (withDelta) {
    const concepts = matchedConcepts(run, paper);
    if (concepts.length) {
      const match = element("div", undefined, "paper-match");
      match.append(element("span", tr("匹配概念", "Matched")));
      for (const concept of concepts) match.append(element("span", concept, "concept-chip"));
      match.title = tr("这些词来自你确认的意图文本，与该论文标题或摘要存在词面匹配，是重排分数的一部分依据。",
        "Words from the intent you confirmed that also appear in this paper's title or abstract; part of the re-ranking score.");
      content.append(match);
    }
  }

  if (withDrawer) {
    const footer = element("div", undefined, "paper-footer");
    const inspect = element("button", undefined, "paper-inspect-btn");
    inspect.type = "button";
    inspect.setAttribute("aria-expanded", "false");
    inspect.append(icon("quote"), element("span", tr("核查依据", "Check evidence")));
    footer.append(meta, inspect);
    content.append(footer);
    item.append(content);
    inspect.addEventListener("click", () => {
      const alreadyOpen = !!item.querySelector(".paper-inline-drawer");
      item.querySelector(".paper-inline-drawer")?.remove();
      inspect.setAttribute("aria-expanded", String(!alreadyOpen));
      inspect.lastChild.textContent = alreadyOpen ? tr("核查依据", "Check evidence") : tr("收起依据", "Hide evidence");
      if (!alreadyOpen) {
        item.append(buildDrawer(run, candidate));
        inspect.setAttribute("aria-expanded", "true");
      }
    });
  } else {
    item.append(content);
  }
  return item;
}

/* ---- 渲染：列表、对比与排序切换 ---- */

/* 排序切换按钮的按下状态与 originalOrder 保持一致。 */
function markOrder() {
  byId("initial-order").setAttribute("aria-pressed", String(originalOrder));
  byId("final-order").setAttribute("aria-pressed", String(!originalOrder));
}

function filterCandidates(papers) {
  const term = byId("filter-text").value.trim().toLowerCase();
  if (!term) return papers;
  return new Map([...papers].filter(([, {paper}]) =>
    `${paper.title} ${paper.abstract}`.toLowerCase().includes(term)
  ));
}

function visibleRanks(order, papers) {
  return order.map((id, index) => [papers.get(id), index + 1])
    .filter(([candidate]) => candidate).slice(0, 10);
}

function renderMainList(run) {
  const list = byId("paper-list");
  list.replaceChildren();
  const papers = filterCandidates(candidateMap(run));
  const awaiting = run.status === "awaiting_choice";
  const order = !originalOrder && !awaiting && run.final_order.length ? run.final_order : run.initial_order;
  for (const [candidate, position] of visibleRanks(order, papers)) {
    list.append(renderPaper(run, candidate, position, {
      titleTag: "h3", withDelta: !originalOrder && !awaiting && rerankActive(run), withDrawer: true
    }));
  }
}

function renderCompare(run) {
  const papers = filterCandidates(candidateMap(run));
  const fill = (listId, order, isFinal) => {
    const list = byId(listId);
    list.replaceChildren();
    for (const [candidate, position] of visibleRanks(order, papers)) {
      list.append(renderPaper(run, candidate, position, {
        titleTag: "h4", withDelta: isFinal && rerankActive(run), withDrawer: false
      }));
    }
  };
  fill("compare-initial-list", run.initial_order, false);
  fill("compare-final-list", run.final_order.length ? run.final_order : run.initial_order, true);
  const option = selectedOption(run);
  byId("final-label").textContent = option
    ? tr(`澄清后 · 按「${optionLabel(option, run)}」重排`, `After · re-ranked for “${optionLabel(option, run)}”`)
    : run.method === "no_ask_rerank" ? tr("澄清后 · 仅按原查询重排", "After · re-ranked by query only") : tr("澄清后 · 保留初始排序", "After · initial ranking kept");
  byId("final-note").textContent = option || run.method === "no_ask_rerank"
    ? tr("同一候选池，名次变化已标明", "Same pool; rank changes marked")
    : tr("与初始排序一致", "Same as the initial ranking");
}

function refreshFilter(run) {
  const term = byId("filter-text").value.trim();
  const count = filterCandidates(candidateMap(run)).size;
  byId("filter-summary").textContent = tr(`「${term}」匹配 ${count} 篇候选${count > 10 ? "，各视图显示前 10 篇" : ""}`,
    `“${term}” matches ${count} candidates${count > 10 ? "; each view shows the top 10" : ""}`);
  show("filter-summary", Boolean(term));
  renderMainList(run);
  renderCompare(run);
}

function setView(compare) {
  compareMode = compare;
  show("order-tabs", !compare);
  byId("view-single").setAttribute("aria-pressed", String(!compare));
  byId("view-compare").setAttribute("aria-pressed", String(compare));
  show("paper-list", !compare);
  show("compare-view", compare);
  if (currentRun) renderRankFlow(currentRun);
}

/* ---- 渲染：结果区与意图映射 ---- */

function renderResults(run) {
  const awaiting = run.status === "awaiting_choice";
  const hasList = (awaiting || run.status === "success") && run.candidate_ids.length > 0;
  const count = run.candidate_ids.length;

  byId("candidate-count").textContent = tr(`${count} 篇候选`, `${count} candidates`);
  byId("filter-open").disabled = !hasList;
  document.querySelector(".view-toggle").hidden = !hasList;

  byId("download-log").hidden = awaiting;
  byId("download-log").href = `/api/log/${run.run_id}`;
  byId("download-log-label").textContent = run.synthetic ? tr("模拟运行日志", "Synthetic run log") : tr("运行日志", "Run log");
  byId("download-evaluation").hidden = awaiting || !run.pools_sha256 || !["success", "error", "empty"].includes(run.status);
  byId("download-evaluation").href = `/api/evaluation/${run.run_id}`;
  show("run-details", !awaiting);

  const meta = byId("run-meta");
  meta.replaceChildren();
  const fields = [
    [tr("用户输入", "Your input"), run.input_text || run.query.text], [tr("检索查询", "Search query"), run.query.text],
    [tr("策略", "Strategy"), run.method], [tr("状态", "Status"), run.status],
    [tr("澄清判断", "Clarification decision"), reasonText(run.decision?.reason) || tr("未生成决策", "No decision")],
    [tr("系统计算", "System time"), `${run.timings_ms.system_total} ms`], [tr("用户等待", "User wait"), `${run.timings_ms.user_wait} ms`],
    [tr("论文来源", "Paper source"), sourceName(run.data_mode)], [tr("数据版本", "Dataset version"), run.dataset_version], [tr("运行 ID", "Run ID"), run.run_id]
  ];
  fields.forEach(([term, value]) => { meta.append(element("dt", term), element("dd", value)); });

  const hasGraph = !!(run.decision?.ask && (run.decision.options || []).some(option => option.evidence.length));
  byId("graph-open").hidden = !hasGraph;
  byId("sidebar-graph-btn").disabled = !hasGraph;

  show("results-empty", !hasList);
  if (hasList) {
    refreshFilter(run);
    setView(false);
    byId("list-note").textContent = awaiting
      ? tr("当前为检索得到的初始顺序；确认方向后将在此处更新。", "This is the initial retrieval order; it updates here once you pick a direction.")
      : count > 10
        ? tr(`页面各视图显示前 10 篇，完整排序（共 ${count} 篇）保存在运行记录中。`, `Each view shows the top 10; the full ranking of ${count} papers is in the run log.`)
        : tr(`共 ${count} 篇候选，已全部显示；所有视图使用同一候选池。`, `All ${count} candidates shown; every view uses the same pool.`);
    byId("list-note").hidden = false;
  } else {
    show("filter-summary", false);
    byId("paper-list").replaceChildren();
    byId("compare-initial-list").replaceChildren();
    byId("compare-final-list").replaceChildren();
    show("paper-list", true);
    show("compare-view", false);
    byId("list-note").hidden = true;
    const failed = run.status === "error";
    byId("empty-title").textContent = failed ? tr("本次运行失败", "This run failed") : tr("没有找到候选论文", "No candidate papers found");
    byId("empty-description").textContent = failed
      ? (serverText(run.error?.message) || tr("请调整检索问题后重试。", "Adjust the question and try again."))
      : tr("换一种说法，或检查数据来源后再试。", "Try different wording, or check the paper source.");
  }
  show("results", true);
}

function buildGraph(run) {
  const content = byId("graph-content");
  content.replaceChildren();
  const papers = candidateMap(run);
  const options = run.decision?.options || [];
  content.append(element("p", tr(`共 ${options.length} 个方向，连线指向作为依据的候选论文。`,
    `${options.length} directions; arrows point to the candidate papers quoted as evidence.`), "graph-summary"));
  for (const option of options) {
    const row = element("div", undefined, "relation-row");
    const intent = element("div", undefined, "relation-intent");
    intent.append(element("h3", optionLabel(option, run)));
    if (option.intent_text) intent.append(element("p", optionIntent(option, run)));
    intent.append(element("p", tr(`基于 ${optionPaperCount(option)} 篇相关论文`, `Backed by ${optionPaperCount(option)} papers`)));
    row.append(intent, icon("arrow"));
    const papersList = element("ul", undefined, "relation-papers");
    for (const evidence of option.evidence) {
      const entry = element("li", undefined, "relation-paper");
      const candidate = papers.get(evidence.paper_id);
      const heading = element("h4");
      heading.append(paperTitle(candidate?.paper || {paper_id: evidence.paper_id}, candidate?.paper.title || evidence.paper_id));
      entry.append(heading);
      entry.append(element("blockquote", evidence.quote));
      papersList.append(entry);
    }
    row.append(papersList);
    content.append(row);
  }
}

function render(run) {
  originalOrder = run.status === "awaiting_choice";
  byId("final-order").disabled = originalOrder;
  markOrder();
  currentRun = run;
  const missing = run.retrieval_metadata?.missing_abstracts || 0;
  byId("result-source").textContent = tr(`本轮来源：${sourceName(run.data_mode)}`, `Source: ${sourceName(run.data_mode)}`) +
    (run.data_mode === "acemap" ? tr(`；在线返回 ${run.candidate_ids.length} 篇候选，${missing} 篇未提供摘要。`,
      `; ${run.candidate_ids.length} candidates online, ${missing} without an abstract.`) : "");
  show("result-source", true);
  updateModeBadge(run.data_mode);
  const translation = run.translation;
  /* 英文版不显示方向中译失败的提示：英文界面本来就用英文方向名。 */
  byId("translation-note").textContent = [
    translation?.applied ? tr(`已将中文转换为英文检索：${run.query.text}`, `Translated from Chinese; searched for: ${run.query.text}`) : "",
    translation?.warning && lang !== "en" ? `方向翻译暂不可用：${translation.warning}` : ""
  ].filter(Boolean).join("；");
  show("translation-note", !!byId("translation-note").textContent);
  const awaiting = run.status === "awaiting_choice";
  show("welcome", false);
  show("loading", false);
  show("steps", true);
  setStep(awaiting ? 1 : 2);
  renderStatus(run);
  renderResults(run);

  if (awaiting) {
    renderClarification(run);
    show("clarification", true);
  } else {
    byId("options").replaceChildren();
    show("clarification", false);
  }

  if (run.status === "error") showError(run.error?.message || tr("本次运行失败。", "This run failed."));
  if (!byId("graph-open").hidden) buildGraph(run);
  loadInsight(run);
  byId(awaiting ? "question" : "results-title").focus({preventScroll: true});
}

/* ---- 意图图谱、提问价值与名次流向（只读解释，不影响排序与记录） ---- */

const SVG_NS = "http://www.w3.org/2000/svg";
let currentInsight = null;
let insightToken = 0;
let mapState = null;

function svgNode(tag, attributes = {}, className) {
  const node = document.createElementNS(SVG_NS, tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  if (className) node.setAttribute("class", className);
  return node;
}

const conceptLabel = label => {
  const zh = lang === "en" ? null : glossary(label);
  return zh ? `${zh} · ${label}` : label;
};
const shortTitle = (title, size = 46) => title.length > size ? title.slice(0, size - 1) + "…" : title;
const optionIndex = (run, optionId) => (run.decision?.options || []).findIndex(option => option.option_id === optionId);

async function loadInsight(run) {
  const token = ++insightToken;
  currentInsight = null;
  show("intent-map", false);
  show("ask-meter", false);
  if (!run.candidate_ids.length || run.status === "error") return;
  try {
    const response = await fetch(`/api/insight/${run.run_id}`);
    if (!response.ok) return;
    const insight = await response.json();
    if (token !== insightToken || currentRun?.run_id !== run.run_id) return;
    currentInsight = insight;
    renderInsight(run, insight);
  } catch (_) { /* 解释视图失败不影响检索主流程。 */ }
}

function renderInsight(run, insight) {
  renderMeter(byId("ask-meter"), run, insight, true);
  show("ask-meter", run.status === "awaiting_choice" && !!insight.scores?.ask_score);
  renderMeter(byId("decision-meter"), run, insight, false);
  if (run.status === "awaiting_choice") renderPreviews(run, insight);
  renderIntentMap(run, insight);
  renderRankFlow(run);
}

/* 提问价值 = 不确定性 × 证据支持 × √(前十变化 × 方向区分度)，与阈值比较后决定是否提问。 */
function renderMeter(container, run, insight, compact) {
  container.replaceChildren();
  const scores = insight.scores || {};
  if (scores.ask_score === undefined) {
    if (!compact) {
      container.append(element("p", tr("为什么没有提问", "Why no question"), "meter-title"));
      container.append(element("p", reasonText(run.decision?.reason) || tr("当前策略不进行澄清。", "This strategy never clarifies."), "meter-note"));
    }
    return;
  }
  const asked = !!run.decision?.ask;
  const title = element("p", undefined, "meter-title");
  title.append(element("span", compact ? tr("为什么值得问这一次", "Why this question is worth asking")
    : asked ? tr("为什么提问", "Why ask") : tr("为什么没有提问", "Why no question")));
  const verdict = element("span", asked ? tr("提问", "Ask") : tr("不提问", "Skip"), `meter-verdict ${asked ? "ask" : "skip"}`);
  title.append(verdict);
  container.append(title);
  if (scores.expected_gain !== undefined) return renderGainMeter(container, scores, insight, compact);
  const rows = [
    [tr("方向不确定性", "Uncertainty"), scores.uncertainty, tr("候选论文在各方向上的分布越均匀，越难替你决定", "The more evenly candidates spread across directions, the less the system can guess for you")],
    [tr("证据支持", "Evidence"), scores.support, tr("最弱选项也有足够论文原文支撑", "Even the weakest option is backed by enough quotes")],
    [tr("前十变化", "Top-10 change"), scores.estimated_top10_movement, tr("选择后前十名预计变化的幅度", "How much the top 10 is expected to change after you choose")],
    [tr("方向区分度", "Separation"), scores.estimated_top10_separation, tr("不同选项带来的前十名彼此差异", "How different the top 10 looks for each option")],
  ];
  const list = element("div", undefined, "meter-rows");
  for (const [label, value, hint] of rows) {
    const row = element("div", undefined, "meter-row");
    row.title = hint;
    row.append(element("span", label, "meter-label"));
    const track = element("span", undefined, "meter-track");
    const fill = element("span", undefined, "meter-fill");
    fill.style.width = `${Math.round(Math.max(0, Math.min(1, value || 0)) * 100)}%`;
    track.append(fill);
    row.append(track, element("span", (value || 0).toFixed(2), "meter-value"));
    list.append(row);
  }
  container.append(list);
  const total = element("div", undefined, "meter-total");
  const scale = Math.max(0.5, scores.ask_score * 1.25, insight.threshold * 2);
  const track = element("span", undefined, "meter-track big");
  const fill = element("span", undefined, `meter-fill ${scores.ask_score >= insight.threshold ? "pass" : "fail"}`);
  fill.style.width = `${Math.min(100, scores.ask_score / scale * 100)}%`;
  const mark = element("span", undefined, "meter-threshold");
  mark.style.left = `${insight.threshold / scale * 100}%`;
  mark.title = tr(`阈值 ${insight.threshold.toFixed(2)}`, `Threshold ${insight.threshold.toFixed(2)}`);
  track.append(fill, mark);
  total.append(element("span", tr("提问价值", "Ask score"), "meter-label strong"), track,
    element("span", tr(`${scores.ask_score.toFixed(3)} / 阈值 ${insight.threshold.toFixed(2)}`, `${scores.ask_score.toFixed(3)} / threshold ${insight.threshold.toFixed(2)}`), "meter-value wide"));
  container.append(total);
  if (!compact) container.append(element("p", tr("提问价值 = 不确定性 × 证据支持 × √(前十变化 × 区分度)", "Ask score = uncertainty × evidence × √(top-10 change × separation)"), "meter-note"));
}

/* b-v3：按「期望收益」决定问不问、问什么。把每篇相关候选都当作你可能要找的那篇，
   预测你会选哪个选项，再用同一个重排器算出它的名次变化，取平均。 */
function renderGainMeter(container, scores, insight, compact) {
  const rows = [
    [tr("预计能作答", "Answerable"), scores.expected_answer_rate, tr("相关候选中，标题或摘要里出现某个选项的比例：这些论文的作者会知道选哪个", "Share of relevant candidates whose title or abstract mentions an option, so their authors would know what to pick"), true],
    [tr("方向不确定性", "Uncertainty"), scores.uncertainty, tr("候选论文在各方向上的分布越均匀，越难替你决定", "The more evenly candidates spread across directions, the less the system can guess for you")],
    [tr("证据支持", "Evidence"), scores.support, tr("最弱选项也有足够论文原文支撑", "Even the weakest option is backed by enough quotes")],
    [tr("前十变化", "Top-10 change"), scores.estimated_top10_movement, tr("选择后前十名预计变化的幅度", "How much the top 10 is expected to change after you choose")],
  ];
  const list = element("div", undefined, "meter-rows");
  for (const [label, value, hint, percent] of rows) {
    const row = element("div", undefined, "meter-row");
    row.title = hint;
    row.append(element("span", label, "meter-label"));
    const track = element("span", undefined, "meter-track");
    const fill = element("span", undefined, "meter-fill");
    fill.style.width = `${Math.round(Math.max(0, Math.min(1, value || 0)) * 100)}%`;
    track.append(fill);
    row.append(track, element("span", percent ? `${Math.round((value || 0) * 100)}%` : (value || 0).toFixed(2), "meter-value"));
    list.append(row);
  }
  container.append(list);
  const gain = scores.expected_gain, before = scores.expected_rr_before || 0;
  const total = element("div", undefined, "meter-total");
  const scale = Math.max(0.25, gain * 1.25, insight.threshold * 2);
  const track = element("span", undefined, "meter-track big");
  const fill = element("span", undefined, `meter-fill ${gain >= insight.threshold ? "pass" : "fail"}`);
  fill.style.width = `${Math.max(0, Math.min(100, gain / scale * 100))}%`;
  const mark = element("span", undefined, "meter-threshold");
  mark.style.left = `${insight.threshold / scale * 100}%`;
  mark.title = tr(`门槛 ${insight.threshold.toFixed(3)}`, `Threshold ${insight.threshold.toFixed(3)}`);
  track.append(fill, mark);
  const after = (before + gain).toFixed(2);
  total.append(element("span", tr("预期收益", "Expected gain"), "meter-label strong"), track,
    element("span", compact ? tr(`+${gain.toFixed(3)} / 门槛 ${insight.threshold.toFixed(3)}`, `+${gain.toFixed(3)} / threshold ${insight.threshold.toFixed(3)}`) : `+${gain.toFixed(3)}`,
      compact ? "meter-value wide" : "meter-value"));
  container.append(total);
  container.append(element("p", compact
    ? tr(`问完后，你要找的论文平均倒数名次预计 ${before.toFixed(2)} → ${after}`,
      `After answering, the paper you want is expected to move from mean reciprocal rank ${before.toFixed(2)} → ${after}`)
    : tr(`预期收益 = 把每篇相关候选当作目标，预测你的选择并重排后，倒数名次的平均提升（${before.toFixed(2)} → ${after}；门槛 ${insight.threshold.toFixed(3)}）`,
      `Expected gain = treat each relevant candidate as the target, predict your answer, re-rank, and average the gain in reciprocal rank (${before.toFixed(2)} → ${after}; threshold ${insight.threshold.toFixed(3)})`),
    "meter-note"));
}

/* 每个选项「选了会怎样」：同一重排器提前算出的前三名，并标出相对初始排序的升降。 */
function renderPreviews(run, insight) {
  const papers = candidateMap(run);
  document.querySelectorAll("#options .option").forEach((card, index) => {
    card.querySelector(".option-preview")?.remove();
    const option = run.decision.options[index];
    const order = insight.previews?.[option?.option_id];
    if (!order) return;
    const box = element("div", undefined, "option-preview");
    box.append(element("p", tr("选它之后的前三名", "Top 3 if you pick this"), "option-preview-title"));
    const list = element("ol");
    order.slice(0, 3).forEach((paperId, position) => {
      const candidate = papers.get(paperId);
      if (!candidate) return;
      const item = element("li");
      const delta = candidate.initial_rank - (position + 1);
      item.append(element("span", delta > 0 ? `↑${delta}` : delta < 0 ? `↓${-delta}` : "—", `preview-delta${delta > 0 ? " up" : delta < 0 ? " down" : ""}`));
      item.append(paperTitle(candidate.paper, shortTitle(candidate.paper.title, 70), {className: "preview-title", withIcon: false}));
      item.title = tr(`${candidate.paper.title}（初始第 ${candidate.initial_rank} 位）`, `${candidate.paper.title} (initially #${candidate.initial_rank})`);
      list.append(item);
    });
    const moved = order.slice(0, 10).filter(id => !run.initial_order.slice(0, 10).includes(id)).length;
    box.append(list, element("p", tr(`前十名中将有 ${moved} 篇新面孔`, `${moved} new ${moved === 1 ? "paper" : "papers"} in the top 10`), "option-preview-note"));
    card.addEventListener("mouseenter", () => highlightOption(option.option_id));
    card.addEventListener("mouseleave", () => highlightOption(null));
    card.querySelector(".option-button").after(box);
  });
}

/* ---- 意图图谱：论文—概念二部图的力导向布局（原生 SVG，无外部依赖） ---- */

function renderIntentMap(run, insight) {
  const graph = insight.graph;
  if (!graph || graph.concepts.length < 2) { show("intent-map", false); return; }
  const finalRank = new Map((run.final_order.length ? run.final_order : run.initial_order).map((id, index) => [id, index + 1]));
  const width = 720, height = 460;
  const options = run.decision?.options || [];
  const nodes = [], lookup = new Map();
  graph.concepts.forEach((concept, index) => {
    const angle = (index / graph.concepts.length) * Math.PI * 2;
    const node = {kind: "concept", id: concept.concept_id, data: concept, option: optionIndex(run, concept.option_id),
      x: width / 2 + Math.cos(angle) * 180, y: height / 2 + Math.sin(angle) * 140, vx: 0, vy: 0};
    nodes.push(node); lookup.set(node.id, node);
  });
  const linked = new Set(graph.edges.map(edge => edge.paper_id));
  graph.papers.filter(paper => linked.has(paper.paper_id)).forEach((paper, index) => {
    const angle = index * 2.399963;
    const node = {kind: "paper", id: paper.paper_id, data: paper, final: finalRank.get(paper.paper_id),
      x: width / 2 + Math.cos(angle) * (40 + index * 6), y: height / 2 + Math.sin(angle) * (30 + index * 4), vx: 0, vy: 0, options: new Set()};
    nodes.push(node); lookup.set(node.id, node);
  });
  const links = graph.edges.filter(edge => lookup.has(edge.paper_id) && lookup.has(edge.concept_id)).map(edge => {
    const paper = lookup.get(edge.paper_id), concept = lookup.get(edge.concept_id);
    if (concept.option >= 0) paper.options.add(concept.option);
    return {source: paper, target: concept, data: edge};
  });
  // 选项概念固定在不同方位，使「方向对比」在图上直接可见。
  const anchors = [[0.2, 0.5], [0.8, 0.5], [0.5, 0.15]];
  nodes.filter(node => node.option >= 0).forEach(node => {
    const [ax, ay] = anchors[node.option % anchors.length];
    node.ax = ax * width; node.ay = ay * height; node.x = node.ax; node.y = node.ay;
  });
  mapState = {run, nodes, links, width, height, pinned: null, dragging: null, frame: 0};
  buildMapSvg();
  simulate(true);
  renderLegend(run, insight);
  const optionCount = options.length;
  document.getElementById("intent-map-note").textContent = lang === "en"
    ? `${graph.papers.length} candidates, ${graph.concepts.length} research concepts, ${links.length} quote edges` +
      (optionCount ? `; the ${optionCount} highlighted concepts are this round's options.` : "; no question this time, so the graph shows the main directions in the pool.")
    : `${graph.papers.length} 篇候选、${graph.concepts.length} 个研究概念、${links.length} 条原文证据边` +
      (optionCount ? `；高亮的 ${optionCount} 个概念就是本轮澄清的选项。` : "；本轮未提问，图中展示候选池里的主要研究方向。");
  show("intent-map", true);
}

function nodeRadius(node) {
  if (node.kind === "concept") return node.option >= 0 ? 15 : 8 + Math.min(6, node.data.papers);
  return node.data.initial_rank <= 10 ? 8 : 5.5;
}

function simulate(animate) {
  const state = mapState;
  const {nodes, links, width, height} = state;
  const step = alpha => {
    for (let i = 0; i < nodes.length; i++) {
      for (let j = i + 1; j < nodes.length; j++) {
        const a = nodes[i], b = nodes[j];
        let dx = a.x - b.x, dy = a.y - b.y;
        let distance = Math.hypot(dx, dy) || 0.01;
        const strength = (a.kind === "concept" && b.kind === "concept" ? 5200 : 900) / (distance * distance);
        dx /= distance; dy /= distance;
        a.vx += dx * strength * alpha; a.vy += dy * strength * alpha;
        b.vx -= dx * strength * alpha; b.vy -= dy * strength * alpha;
        const minimum = nodeRadius(a) + nodeRadius(b) + 6;
        if (distance < minimum) {
          const push = (minimum - distance) / 2;
          a.x += dx * push; a.y += dy * push; b.x -= dx * push; b.y -= dy * push;
        }
      }
    }
    for (const link of links) {
      const dx = link.target.x - link.source.x, dy = link.target.y - link.source.y;
      const distance = Math.hypot(dx, dy) || 0.01;
      const force = (distance - 70) * 0.02 * alpha * (link.data.field === "title" ? 1.4 : 1);
      link.source.vx += dx / distance * force; link.source.vy += dy / distance * force;
      link.target.vx -= dx / distance * force * 0.3; link.target.vy -= dy / distance * force * 0.3;
    }
    for (const node of nodes) {
      if (node === state.dragging) { node.vx = node.vy = 0; continue; }
      const tx = node.ax ?? width / 2, ty = node.ay ?? height / 2;
      const pull = node.ax !== undefined ? 0.08 : 0.012;
      node.vx += (tx - node.x) * pull * alpha; node.vy += (ty - node.y) * pull * alpha;
      node.vx *= 0.82; node.vy *= 0.82;
      node.x = Math.max(24, Math.min(width - 24, node.x + node.vx));
      node.y = Math.max(22, Math.min(height - 22, node.y + node.vy));
    }
  };
  cancelAnimationFrame(state.frame);
  const reduce = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
  if (!animate || reduce) { for (let i = 0; i < 320; i++) step(1 - i / 340); drawMap(); return; }
  let tick = 0;
  const loop = () => {
    for (let k = 0; k < 3; k++) step(Math.max(0.05, 1 - tick / 240));
    tick += 3;
    drawMap();
    if (tick < 300 && mapState === state) state.frame = requestAnimationFrame(loop);
  };
  loop();
}

function buildMapSvg() {
  const state = mapState;
  const svg = document.getElementById("intent-map-svg");
  svg.replaceChildren();
  const linkLayer = svgNode("g", {}, "map-links");
  const nodeLayer = svgNode("g", {}, "map-nodes");
  svg.append(linkLayer, nodeLayer);
  for (const link of state.links) {
    link.el = svgNode("line", {}, `map-link${link.target.option >= 0 ? ` opt-${link.target.option}` : ""}${link.data.field === "title" ? " title" : ""}`);
    linkLayer.append(link.el);
  }
  for (const node of state.nodes) {
    const group = svgNode("g", {tabindex: "0", role: "button"}, `map-node ${node.kind}`);
    if (node.kind === "concept") {
      if (node.option >= 0) group.classList.add("option", `opt-${node.option}`);
      group.append(svgNode("circle", {r: nodeRadius(node)}));
      const label = svgNode("text", {y: nodeRadius(node) + 13, "text-anchor": "middle"});
      label.textContent = shortTitle((lang !== "en" && glossary(node.data.label)) || node.data.label, 18);
      group.append(label);
      group.setAttribute("aria-label", tr(`概念 ${conceptLabel(node.data.label)}，${node.data.papers} 篇论文提及`, `Concept ${conceptLabel(node.data.label)}, mentioned by ${node.data.papers} papers`));
    } else {
      const optionsHit = [...node.options];
      if (optionsHit.length === 1) group.classList.add(`opt-${optionsHit[0]}`);
      if (optionsHit.length > 1) group.classList.add("mixed");
      if (node.data.initial_rank <= 10) group.classList.add("top");
      group.append(svgNode("circle", {r: nodeRadius(node)}));
      if (node.data.initial_rank <= 10) {
        const label = svgNode("text", {dy: "0.35em", "text-anchor": "middle"}, "rank-label");
        label.textContent = node.data.initial_rank;
        group.append(label);
      }
      group.setAttribute("aria-label", tr(`论文：${node.data.title}，初始第 ${node.data.initial_rank} 位`, `Paper: ${node.data.title}, initially #${node.data.initial_rank}`));
    }
    group.addEventListener("pointerenter", () => { if (!state.pinned) focusNode(node); });
    group.addEventListener("pointerleave", () => { if (!state.pinned) focusNode(null); });
    group.addEventListener("focus", () => focusNode(node));
    group.addEventListener("keydown", event => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); togglePin(node); } });
    group.addEventListener("pointerdown", event => startDrag(event, node));
    node.el = group;
    nodeLayer.append(group);
  }
}

function drawMap() {
  for (const link of mapState.links) {
    link.el.setAttribute("x1", link.source.x.toFixed(1)); link.el.setAttribute("y1", link.source.y.toFixed(1));
    link.el.setAttribute("x2", link.target.x.toFixed(1)); link.el.setAttribute("y2", link.target.y.toFixed(1));
  }
  for (const node of mapState.nodes) node.el.setAttribute("transform", `translate(${node.x.toFixed(1)} ${node.y.toFixed(1)})`);
}

function startDrag(event, node) {
  const state = mapState;
  const svg = document.getElementById("intent-map-svg");
  const startX = event.clientX, startY = event.clientY;
  let moved = false;
  const point = e => {
    const box = svg.getBoundingClientRect();
    return [(e.clientX - box.left) / box.width * state.width, (e.clientY - box.top) / box.height * state.height];
  };
  const move = e => {
    if (!moved && Math.hypot(e.clientX - startX, e.clientY - startY) < 4) return;
    moved = true;
    state.dragging = node;
    [node.x, node.y] = point(e);
    if (node.ax !== undefined) { node.ax = node.x; node.ay = node.y; }
    drawMap();
  };
  const up = () => {
    window.removeEventListener("pointermove", move);
    window.removeEventListener("pointerup", up);
    state.dragging = null;
    if (!moved) togglePin(node);
  };
  window.addEventListener("pointermove", move);
  window.addEventListener("pointerup", up);
}

function togglePin(node) {
  mapState.pinned = mapState.pinned === node ? null : node;
  focusNode(mapState.pinned);
}

function focusNode(node) {
  const state = mapState;
  if (!state) return;
  const svg = document.getElementById("intent-map-svg");
  const neighbors = new Set(node ? [node] : []);
  for (const link of state.links) {
    const hit = node && (link.source === node || link.target === node);
    link.el.classList.toggle("active", !!hit);
    if (hit) { neighbors.add(link.source); neighbors.add(link.target); }
  }
  svg.classList.toggle("focused", !!node);
  for (const item of state.nodes) item.el.classList.toggle("active", neighbors.has(item));
  renderMapDetail(node);
}

function highlightOption(optionId) {
  if (!mapState || mapState.pinned) return;
  const node = optionId ? mapState.nodes.find(item => item.kind === "concept" && item.data.option_id === optionId) : null;
  focusNode(node || null);
}

function renderMapDetail(node) {
  const detail = document.getElementById("intent-map-detail");
  const tip = document.getElementById("intent-map-tip");
  detail.replaceChildren();
  if (!node) {
    detail.append(element("p", tr("把鼠标移到节点上查看论文标题或概念；点击节点可固定高亮，再点论文标题即可打开原文，再次点击节点取消。可拖动节点。",
      "Hover a node to see the paper title or concept; click to pin it, then click a paper title to open the paper. Click the node again to release. Nodes can be dragged."), "intent-map-hint"));
    tip.hidden = true;
    return;
  }
  const run = mapState.run;
  const edges = mapState.links.filter(link => link.source === node || link.target === node);
  if (node.kind === "concept") {
    tip.textContent = tr(`${conceptLabel(node.data.label)} · ${node.data.papers} 篇`, `${conceptLabel(node.data.label)} · ${node.data.papers} papers`);
    detail.append(element("p", node.option >= 0 ? tr(`澄清选项 ${node.option + 1}`, `Option ${node.option + 1}`) : roleName(node.data.role), "detail-kicker"));
    detail.append(element("h4", conceptLabel(node.data.label)));
    detail.append(element("p", tr(`被 ${edges.length} 篇候选论文的标题或摘要提及。`, `Mentioned in the title or abstract of ${edges.length} candidates.`), "detail-note"));
    const list = element("ul", undefined, "detail-list");
    edges.slice().sort((a, b) => a.source.data.initial_rank - b.source.data.initial_rank).slice(0, 4).forEach(link => {
      const item = element("li");
      const heading = element("strong", `#${link.source.data.initial_rank} `);
      heading.append(paperTitle(link.source.data, shortTitle(link.source.data.title, 60)));
      item.append(heading);
      item.append(element("blockquote", shortTitle(link.data.quote, 150)));
      list.append(item);
    });
    detail.append(list);
  } else {
    const finalRank = node.final;
    tip.textContent = `#${node.data.initial_rank} ${shortTitle(node.data.title, 60)}`;
    detail.append(element("p", rerankActive(run) && finalRank
      ? tr(`初始第 ${node.data.initial_rank} 位 → 现在第 ${finalRank} 位`, `Initially #${node.data.initial_rank} → now #${finalRank}`)
      : tr(`初始第 ${node.data.initial_rank} 位`, `Initially #${node.data.initial_rank}`), "detail-kicker"));
    const heading = element("h4");
    heading.append(paperTitle(node.data, node.data.title));
    detail.append(heading);
    const chips = element("div", undefined, "detail-chips");
    edges.forEach(link => chips.append(element("span", (lang !== "en" && glossary(link.target.data.label)) || link.target.data.label,
      `concept-chip${link.target.option >= 0 ? ` opt-${link.target.option}` : ""}`)));
    detail.append(chips);
  }
  tip.hidden = false;
}

const roleName = role => lang === "en"
  ? ({method: "method", goal: "goal", task: "task", application: "application", partition: "data partition", direction: "research direction"}[role] || "shared phrase")
  : ({method: "研究方法", goal: "研究目标", task: "任务", application: "应用领域", partition: "数据划分", direction: "研究方向"}[role] || "共享短语");

function renderLegend(run, insight) {
  const legend = document.getElementById("intent-map-legend");
  legend.replaceChildren();
  const options = run.decision?.options || [];
  options.forEach((option, index) => {
    const row = element("span", undefined, `legend-item opt-${index}`);
    row.append(element("span", undefined, "legend-dot"), element("span", optionLabel(option, run)));
    row.addEventListener("mouseenter", () => highlightOption(option.option_id));
    row.addEventListener("mouseleave", () => highlightOption(null));
    legend.append(row);
  });
  if (options.length > 1) {
    const mixed = element("span", undefined, "legend-item mixed");
    mixed.append(element("span", undefined, "legend-dot"), element("span", tr("同时涉及多个方向", "Touches several directions")));
    legend.append(mixed);
  }
  for (const [className, text] of [["legend-concept", tr("其他研究概念", "Other concepts")], ["legend-paper", tr("候选论文（数字为初始名次）", "Candidate papers (number = initial rank)")]]) {
    const row = element("span", undefined, `legend-item ${className}`);
    row.append(element("span", undefined, "legend-dot"), element("span", text));
    legend.append(row);
  }
  legend.append(element("p", tr(`B 算法配置：${insight.profile}`, `Clarifier profile: ${insight.profile}`), "legend-profile"));
}

/* ---- 名次流向：澄清前后前十名的斜率图 ---- */

function renderRankFlow(run) {
  const figure = document.getElementById("rank-flow");
  const svg = document.getElementById("rank-flow-svg");
  svg.replaceChildren();
  if (!rerankActive(run) || !compareMode) { figure.hidden = true; return; }
  const papers = candidateMap(run);
  const top = 10;
  const initial = run.initial_order.slice(0, top), final = run.final_order.slice(0, top);
  const ids = [...new Set([...initial, ...final])];
  const width = 720, rowHeight = 26, height = (top + 1) * rowHeight + 16, left = 60, right = width - 60;
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  const y = rank => 18 + (Math.min(rank, top + 1) - 1) * rowHeight;
  const header = svgNode("g", {}, "flow-head");
  for (const [x, text, anchor] of [[left, tr("澄清前", "Before"), "end"], [right, tr("澄清后", "After"), "start"]]) {
    const label = svgNode("text", {x, y: 10, "text-anchor": anchor});
    label.textContent = text;
    header.append(label);
  }
  for (const [x, anchor] of [[left - 4, "end"], [right + 4, "start"]]) {
    const outside = svgNode("text", {x, y: y(top + 1) + 10, "text-anchor": anchor});
    outside.textContent = tr("十名外", "below 10");
    header.append(outside);
  }
  svg.append(header);
  for (const id of ids) {
    const from = run.initial_order.indexOf(id) + 1, to = run.final_order.indexOf(id) + 1;
    const delta = from - to;
    const tone = delta > 0 ? "up" : delta < 0 ? "down" : "same";
    const group = svgNode("g", {}, `flow-line ${tone}`);
    const y1 = y(from) + 6, y2 = y(to) + 6;
    group.append(svgNode("path", {d: `M${left + 8},${y1} C${width / 2},${y1} ${width / 2},${y2} ${right - 8},${y2}`}));
    group.append(svgNode("circle", {cx: left + 8, cy: y1, r: 4}), svgNode("circle", {cx: right - 8, cy: y2, r: 4}));
    if (from > top) { const t = svgNode("text", {x: left + 16, y: y1 - 3}, "flow-outside"); t.textContent = `#${from}`; group.append(t); }
    if (from <= top) { const t = svgNode("text", {x: left - 4, y: y1 + 4, "text-anchor": "end"}); t.textContent = from; group.append(t); }
    if (to <= top) { const t = svgNode("text", {x: right + 4, y: y2 + 4}); t.textContent = `${to}${delta > 0 ? ` ↑${delta}` : delta < 0 ? ` ↓${-delta}` : ""}`; group.append(t); }
    const title = svgNode("title");
    title.textContent = tr(`${papers.get(id)?.paper.title || id}：第 ${from} 位 → 第 ${to} 位`, `${papers.get(id)?.paper.title || id}: #${from} → #${to}`);
    group.append(title);
    svg.append(group);
  }
  const entered = final.filter(id => !initial.includes(id)).length;
  document.getElementById("rank-flow-note").textContent = tr(
    `左侧为澄清前前十，右侧为澄清后前十；${entered} 篇论文从十名外进入前十。绿色上升，红色下降。`,
    `Left: top 10 before clarifying. Right: top 10 after; ${entered} ${entered === 1 ? "paper" : "papers"} entered the top 10. Green rose, red fell.`);
  figure.hidden = false;
}

/* ---- 交互动作 ---- */

async function search(event) {
  event?.preventDefault();
  if (busy || !config || !byId("search-form").reportValidity()) return;
  const token = ++requestNumber;
  const previous = currentRun?.run_id;
  currentRun = null;
  byId("filter-text").value = "";
  byId("filter-open").disabled = true;
  byId("sidebar-graph-btn").disabled = true;
  document.body.classList.add("has-run");
  clearError();
  show("translation-note", false);
  show("result-source", false);
  byId("options").replaceChildren();
  show("clarification", false);
  show("results", false);
  show("status-bar", false);
  insightToken++;
  mapState = null;
  show("welcome", false);
  show("steps", true);
  setStep(0);
  show("loading", true);
  setBusy(true);
  try {
    const run = await post("/api/search", {text: byId("query").value, method: byId("method").value, previous_run_id: previous || null, source: byId("search-source").value});
    if (token === requestNumber) render(run);
  } catch (error) {
    if (token === requestNumber) {
      show("loading", false);
      show("steps", false);
      byId("paper-list").replaceChildren();
      showError(error.message);
    }
  } finally {
    if (token === requestNumber) setBusy(false);
  }
}

async function choose(runId, action, optionId = null) {
  if (busy || !currentRun || currentRun.run_id !== runId || currentRun.status !== "awaiting_choice") return;
  const token = requestNumber;
  clearError();
  byId("choice-progress").hidden = false;
  setBusy(true);
  try {
    const run = await post("/api/choice", {run_id: runId, action, option_id: optionId});
    if (token === requestNumber) render(run);
  } catch (error) {
    if (token === requestNumber) showError(error.message);
  } finally {
    if (token === requestNumber) { setBusy(false); byId("choice-progress").hidden = true; }
  }
}

function focusQuery() {
  const query = byId("query");
  query.focus();
  query.select();
  query.scrollIntoView({block: "center"});
}

function openGraph() {
  if (!currentRun) return;
  buildGraph(currentRun);
  byId("graph-dialog").showModal();
}

/* ---- 论文来源 ---- */
function sourceName(mode) {
  return (lang === "en"
    ? {local_corpus: "Local library", acemap: "Acemap online", frozen_pool: "Frozen evaluation pool", synthetic: "Synthetic samples"}
    : {local_corpus: "本地论文库", acemap: "Acemap 在线搜索", frozen_pool: "固定评测池", synthetic: "模拟样例"})[mode] || mode;
}
function updateModeBadge(mode) {
  const badge = byId("mode-badge");
  badge.hidden = false;
  badge.textContent = sourceName(mode);
  badge.classList.toggle("real", mode !== "synthetic");
}
function renderSourceSettings() {
  const selected = config.sources.find(source => source.id === byId("search-source").value);
  byId("source-note").textContent = selected.id === "acemap"
    ? tr("在线模式将检索词发送至 Acemap；需要网络连接。", "Online mode sends your query to Acemap and needs internet.")
    : tr("本地模式无需联网检索论文。", "Local mode searches without internet.");
  byId("help-mode").textContent = serverText(selected.label);
  byId("examples").replaceChildren();
  for (const example of selected.examples) {
    const button = element("button", exampleLabel(example), "example-button");
    button.type = "button";
    button.dataset.exampleLabel = example.label;
    button.addEventListener("click", () => { byId("query").value = example.text; search(); });
    byId("examples").append(button);
  }
}
byId("search-source").addEventListener("change", renderSourceSettings);

/* ---- 主题 ---- */
function setTheme(theme) {
  const selected = theme === "light" ? "light" : "dark";
  document.documentElement.dataset.theme = selected;
  const next = selected === "light" ? tr("深色主题", "Dark theme") : tr("浅色主题", "Light theme");
  byId("theme-toggle").textContent = next;
  byId("theme-toggle").setAttribute("aria-label", tr(`切换到${next}`, `Switch to ${next.toLowerCase()}`));
  document.querySelector('meta[name="theme-color"]').content = selected === "light" ? "#f6f7f9" : "#1d1e20";
  try { localStorage.setItem("intentgraph-theme", selected); } catch (_) { /* Storage may be disabled. */ }
}
let savedTheme = "dark";
try { savedTheme = localStorage.getItem("intentgraph-theme") || "dark"; } catch (_) { /* Keep default. */ }
setTheme(savedTheme);
byId("theme-toggle").addEventListener("click", () =>
  setTheme(document.documentElement.dataset.theme === "light" ? "dark" : "light"));

/* ---- 语言切换：替换固定文字后，用同一份运行结果重新渲染，不重新检索 ---- */
function applyConfigLanguage() {
  if (!config) return;
  byId("mode-note").textContent = serverText(config.label);
  for (const option of byId("search-source").options) option.textContent = sourceName(option.value);
  renderSourceSettings();
  if (config.mode === "synthetic") {
    byId("method-note").textContent = tr("模拟模式复用同一个预设问题，仅用于验证界面与重排，不用于比较提问算法。",
      "Synthetic mode reuses one preset question; it checks the interface and re-ranking, not the asking algorithm.");
  }
}
function setLanguage(next) {
  lang = next === "en" ? "en" : "zh";
  try { localStorage.setItem(LANG_KEY, lang); } catch (_) { /* Storage may be disabled. */ }
  const url = new URL(location.href);
  url.searchParams.set("lang", lang);
  history.replaceState(null, "", url);
  applyStaticLanguage();
  setTheme(document.documentElement.dataset.theme);
  setBusy(busy);
  const mapBody = byId("intent-map-body");
  byId("intent-map-toggle").textContent = mapBody.hidden ? tr("展开", "Expand") : tr("收起", "Collapse");
  applyConfigLanguage();
  updateModeBadge(currentRun?.data_mode || config?.mode || "local_corpus");
  if (!byId("error").hidden) showError(byId("error-message").dataset.raw || byId("error-message").textContent);
  if (currentRun) render(currentRun);
}
applyStaticLanguage();
byId("lang-toggle").addEventListener("click", () => setLanguage(lang === "en" ? "zh" : "en"));

/* ---- 事件绑定 ---- */

byId("search-form").addEventListener("submit", search);
byId("overview").addEventListener("click", () => currentRun && choose(currentRun.run_id, "overview"));
byId("retry-query").addEventListener("click", focusQuery);
byId("rail-search").addEventListener("click", focusQuery);
byId("filter-open").addEventListener("click", () => byId("filter-dialog").showModal());
byId("filter-text").addEventListener("input", () => currentRun && refreshFilter(currentRun));
byId("filter-clear").addEventListener("click", () => {
  byId("filter-text").value = "";
  if (currentRun) refreshFilter(currentRun);
  byId("filter-text").focus();
});
byId("view-single").addEventListener("click", () => setView(false));
byId("view-compare").addEventListener("click", () => setView(true));
byId("graph-open").addEventListener("click", openGraph);
byId("intent-map-toggle").addEventListener("click", event => {
  const body = byId("intent-map-body");
  body.hidden = !body.hidden;
  event.currentTarget.textContent = body.hidden ? tr("展开", "Expand") : tr("收起", "Collapse");
  event.currentTarget.setAttribute("aria-expanded", String(!body.hidden));
});
byId("intent-map-relayout").addEventListener("click", () => {
  if (currentRun && currentInsight) renderIntentMap(currentRun, currentInsight);
});
byId("navigation-open").addEventListener("click", () => byId("navigation-dialog").showModal());
byId("sidebar-graph-btn").addEventListener("click", () => {
  byId("navigation-dialog").close();
  openGraph();
});
byId("help-open").addEventListener("click", () => {
  byId("navigation-dialog").close();
  byId("help-dialog").showModal();
});
document.querySelectorAll("dialog .dialog-close").forEach(button =>
  button.addEventListener("click", event => event.target.closest("dialog").close()));
document.querySelectorAll("dialog").forEach(dialog =>
  dialog.addEventListener("click", event => { if (event.target === dialog) dialog.close(); }));
for (const id of ["initial-order", "final-order"]) {
  byId(id).addEventListener("click", () => {
    originalOrder = id === "initial-order";
    markOrder();
    if (currentRun) renderMainList(currentRun);
  });
}
byId("settings-open").addEventListener("click", () => byId("settings-dialog").showModal());
/* 策略选择原配合顶栏 strategy-label 与折叠面板；改版后选择即关闭设置对话框。 */
byId("method").addEventListener("change", event => event.target.closest("dialog")?.close());

/* ---- 初始化：加载配置后启用检索 ---- */

(async () => {
  try {
    const response = await fetch("/api/config");
    if (!response.ok) throw new Error(tr("无法加载本地应用配置。", "Could not load the local app config."));
    config = await response.json();
    updateModeBadge(config.mode);
    for (const source of config.sources) {
      const option = element("option", sourceName(source.id));
      option.value = source.id;
      byId("search-source").append(option);
    }
    show("source-controls", config.sources.length > 1 || config.mode === "acemap");
    applyConfigLanguage();
    setBusy(false);
  } catch (error) {
    showError(`${error.message} ${tr("请确认 Python 服务仍在运行，刷新页面后重试。", "Make sure the Python server is still running, then reload.")}`);
  }
})();

