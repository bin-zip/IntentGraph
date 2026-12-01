"""Local short-text translation. Downloads only happen in the explicit setup script."""
from functools import lru_cache
from pathlib import Path
from threading import RLock
import json
import re

ROOT = Path(__file__).resolve().parents[1]
MODEL_DIRECTORY = ROOT / "data/processed/translation_models"
HAN = re.compile(r"[\u3400-\u9fff]")
# Domain terminology supplements the neural model, without replacing general translation.
TERMS_ZH = {
    "pruning": "剪枝", "knowledge distillation": "知识蒸馏", "quantization": "量化",
    "contrastive learning": "对比学习", "reinforcement learning": "强化学习",
    "query expansion": "查询扩展", "query rewriting": "查询改写", "fine-tuning": "微调",
    "fine tuning": "微调", "question answering": "问答", "text summarization": "文本摘要",
    "information extraction": "信息抽取", "code generation": "代码生成",
    "differential privacy": "差分隐私", "secure aggregation": "安全聚合",
    "federated learning": "联邦学习", "dense retrieval": "稠密检索", "sparse retrieval": "稀疏检索",
}
TERMS_ZH.update({
    "knowledge base embeddings": "知识库嵌入", "sentence embeddings": "句向量",
    "bilingual sentence embeddings": "双语句向量", "relation extraction patterns": "关系抽取模式",
    "pair-wise discriminator": "成对判别器", "graph neural networks": "图神经网络",
    "structural constraints": "结构约束", "context specific image representations": "上下文特定的图像表示",
    "causality-pruned semantic dependency forest": "因果剪枝的语义依存森林",
    "tensor decomposition": "张量分解", "sparse optimization": "稀疏优化",
    "low rank approximation": "低秩近似", "weight sharing": "权重共享",
    "robust aggregation": "鲁棒聚合", "graph retrieval": "图检索", "graph rag": "图增强检索生成",
    "iterative retrieval": "迭代检索", "parametric retrieval": "参数化检索",
    "collaborative retrieval": "协作检索", "neurosymbolic retrieval": "神经符号检索",
    "supervised learning": "监督学习", "prompt tuning": "提示调优",
    "in context learning": "上下文学习", "self training": "自训练",
    "vertical federated learning": "纵向联邦学习", "horizontal federated learning": "横向联邦学习",
    "memory footprint": "内存占用", "inference latency": "推理延迟", "energy efficiency": "能效",
    "communication efficiency": "通信效率", "privacy preservation": "隐私保护",
    "privacy protection": "隐私保护", "robustness": "鲁棒性", "fairness": "公平性",
    "factual accuracy": "事实准确性", "hallucination": "幻觉", "interpretability": "可解释性",
    "domain adaptation": "领域适应", "data heterogeneity": "数据异质性", "reasoning": "推理",
    "medical imaging": "医学影像", "healthcare": "医疗健康", "edge devices": "边缘设备",
    "mobile devices": "移动设备", "scientific literature": "学术文献",
    "software engineering": "软件工程", "chemistry": "化学", "finance": "金融",
    "robotics": "机器人学", "natural language processing": "自然语言处理",
    "conversational systems": "对话系统", "engineering design": "工程设计",
})
TERMS_EN = {"语言模型压缩": "language model compression", "大语言模型压缩": "large language model compression",
            "知识蒸馏": "knowledge distillation", "剪枝": "pruning", "句子向量": "sentence embeddings",
            "多跳问答": "multi-hop question answering", "幻觉检测": "hallucination detection"}
# The general Argos model mistranslates many short CS terms (对比学习 -> "comparative learning",
# 表格问答 -> "questions and answers"), so known terms are composed by rule and only the rest
# goes to the neural model.
TERMS_EN.update({zh: en for en, zh in TERMS_ZH.items() if zh not in TERMS_EN and en != "fine-tuning"})
TERMS_EN.update({
    "表格问答": "table question answering", "表格": "table", "问答": "question answering", "问题回答": "question answering",
    "对比学习": "contrastive learning", "强化学习": "reinforcement learning", "深度学习": "deep learning",
    "机器学习": "machine learning", "迁移学习": "transfer learning", "元学习": "meta learning",
    "联邦学习": "federated learning", "持续学习": "continual learning", "主动学习": "active learning",
    "自监督学习": "self-supervised learning", "半监督学习": "semi-supervised learning", "无监督学习": "unsupervised learning",
    "小样本学习": "few-shot learning", "少样本学习": "few-shot learning", "零样本学习": "zero-shot learning",
    "事件抽取": "event extraction", "关系抽取": "relation extraction", "信息抽取": "information extraction",
    "实体识别": "entity recognition", "命名实体识别": "named entity recognition", "实体链接": "entity linking",
    "对话系统": "dialogue systems", "对话生成": "dialogue generation", "任务型对话": "task-oriented dialogue",
    "文本摘要": "text summarization", "自动摘要": "automatic summarization", "摘要生成": "summarization",
    "多文档摘要": "multi-document summarization", "生成式摘要": "abstractive summarization", "抽取式摘要": "extractive summarization",
    "数学推理": "math reasoning", "数值推理": "numerical reasoning", "常识推理": "commonsense reasoning",
    "思维链": "chain of thought", "多跳推理": "multi-hop reasoning", "推理": "reasoning",
    "偏见": "bias", "社会偏见": "social bias", "公平性": "fairness", "去偏": "debiasing",
    "虚假信息检测": "misinformation detection", "虚假信息": "misinformation", "谣言检测": "rumor detection",
    "事实核查": "fact checking", "假新闻检测": "fake news detection", "立场检测": "stance detection",
    "知识图谱补全": "knowledge graph completion", "知识图谱": "knowledge graph", "知识库": "knowledge base",
    "模型压缩": "model compression", "量化": "quantization", "低秩分解": "low-rank decomposition",
    "大型语言模型": "large language models", "大语言模型": "large language models", "语言模型": "language models",
    "预训练语言模型": "pretrained language models", "预训练模型": "pretrained models", "预训练": "pretraining",
    "检索增强生成": "retrieval augmented generation", "检索增强": "retrieval augmentation", "稠密检索": "dense retrieval",
    "信息检索": "information retrieval", "文档检索": "document retrieval", "查询扩展": "query expansion",
    "机器翻译": "machine translation", "神经机器翻译": "neural machine translation", "语音识别": "speech recognition",
    "情感分析": "sentiment analysis", "文本分类": "text classification", "文本生成": "text generation",
    "阅读理解": "reading comprehension", "自然语言推理": "natural language inference", "语义解析": "semantic parsing",
    "代码生成": "code generation", "指令微调": "instruction tuning", "提示学习": "prompt learning", "微调": "fine-tuning",
    "幻觉": "hallucination", "可解释性": "interpretability", "可解释人工智能": "explainable AI",
    "注意力机制": "attention mechanism", "图神经网络": "graph neural networks", "扩散模型": "diffusion models",
    "多模态": "multimodal", "跨语言": "cross-lingual", "低资源": "low-resource", "开放域": "open-domain",
    "句子嵌入": "sentence embeddings", "词向量": "word embeddings", "负样本": "negative samples",
    "生物医学": "biomedical", "医学影像": "medical imaging", "社交媒体": "social media", "推荐系统": "recommender systems",
    "压缩": "compression", "检测": "detection", "生成": "generation", "抽取": "extraction", "补全": "completion",
    "评测": "evaluation", "评估": "evaluation", "加速": "acceleration", "优化": "optimization", "分类": "classification",
    "数据集": "dataset", "基准": "benchmark", "智能体": "agents",
})
_ASCII = r"[A-Za-z0-9][A-Za-z0-9 .+\-]*[A-Za-z0-9+]|[A-Za-z0-9]"
_TOKENS = re.compile("|".join([_ASCII] + [re.escape(term) for term in sorted(TERMS_EN, key=len, reverse=True)]))
_PREFIX = re.compile(r"^(?:请|麻烦)?(?:帮我|帮忙)?(?:我想|我要|需要)?(?:找|查找|寻找|检索|搜索|了解|看看)?"
                     r"(?:一些|一下)?(?:关于|有关)?")
_SUFFIX = re.compile(r"(?:的|相关的?|方面的?|领域的?)?(?:最新)?(?:进展|论文|文献|研究|工作|文章|方法)*(?:有哪些|吗)?[？?。.!！]*$")
_OVERVIEW = re.compile(r"^(.+?)(?:的)?(?:综述|概述|全貌|总览|survey)$")
_P = r"<(\d+)>"
# Rule order matters: purpose/basis clauses bind before "in", "and" and plain juxtaposition.
_RULES = [
    (re.compile(f"(?:用于|面向|针对){_P}的?{_P}"), lambda a, b: f"{b} for {a}"),
    (re.compile(f"基于{_P}的?{_P}"), lambda a, b: f"{b} based on {a}"),
    (re.compile(f"(?:用|使用|利用|通过){_P}(?:来|进行)?{_P}{_P}"), lambda a, v, b: f"{b} {v} with {a}"),
    (re.compile(f"(?:用|使用|利用|通过){_P}(?:来|进行)?{_P}"), lambda a, b: f"{b} with {a}"),
    (re.compile(f"在?{_P}(?:中的?|里的?|上的?){_P}"), lambda a, b: f"{b} in {a}"),
    (re.compile(f"{_P}(?:和|与|及|以及){_P}"), lambda a, b: f"{a} and {b}"),
    (re.compile(f"{_P}或{_P}"), lambda a, b: f"{a} or {b}"),
    (re.compile(f"{_P}的?{_P}"), lambda a, b: f"{a} {b}"),
]


def compose_terms(text):
    """English for a query made only of known terms and simple connectives; None otherwise."""
    core = _SUFFIX.sub("", _PREFIX.sub("", re.sub(r"\s+", " ", text.strip())))
    overview = _OVERVIEW.match(core)
    if overview:
        inner = compose_terms(overview.group(1))
        return f"overview of {inner}" if inner else None
    phrases = []

    def token(match):
        piece = match.group(0)
        phrases.append(TERMS_EN.get(piece, piece.strip()))
        return f"<{len(phrases) - 1}>"

    shape = re.sub(r"\s+", "", _TOKENS.sub(token, core))
    changed = True
    while changed:
        changed = False
        for pattern, render in _RULES:
            match = pattern.search(shape)
            if match:
                phrases.append(render(*(phrases[int(group)] for group in match.groups())))
                shape = shape[:match.start()] + f"<{len(phrases) - 1}>" + shape[match.end():]
                changed = True
                break
    single = re.fullmatch(_P, shape)
    return phrases[int(single.group(1))] if single else None


class TranslationError(ValueError):
    pass


class LocalTranslator:
    version = "argos-1.9-ct2-short-text-v1"

    def __init__(self, directory=MODEL_DIRECTORY):
        self.directory = Path(directory)
        self.models = {}
        self.lock = RLock()

    @property
    def ready(self):
        return all((self.directory / f"translate-{direction}-1_9" / "model/model.bin").is_file()
                   for direction in ("zh_en", "en_zh"))

    @lru_cache(maxsize=512)
    def translate(self, text, direction):
        if direction not in ("zh_en", "en_zh"):
            raise TranslationError("不支持的翻译方向。")
        if not isinstance(text, str) or not text.strip():
            raise TranslationError("请输入需要翻译的文字。")
        text = text.strip()
        if direction == "zh_en":
            if not HAN.search(text):
                return text
            if text in TERMS_EN:
                return TERMS_EN[text]
            composed = compose_terms(text)
            if composed:
                return composed
        elif text.casefold() in TERMS_ZH:
            return TERMS_ZH[text.casefold()]
        with self.lock:
            if direction not in self.models:
                try:
                    import ctranslate2
                    import sentencepiece
                    folder = self.directory / f"translate-{direction}-1_9"
                    metadata = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
                    engine = ctranslate2.Translator(str(folder / "model"), device="cpu", compute_type="int8", intra_threads=2)
                    tokenizer = sentencepiece.SentencePieceProcessor(model_file=str(folder / "sentencepiece.model"))
                    self.models[direction] = (engine, tokenizer, metadata.get("target_prefix", ""))
                except (ImportError, OSError, RuntimeError, ValueError) as error:
                    raise TranslationError("本地翻译模型尚未就绪，请先安装翻译依赖并运行 scripts/prepare_translation.py。") from error
            engine, tokenizer, prefix = self.models[direction]
            pieces = tokenizer.encode(text, out_type=str)
            if len(pieces) > 256:
                raise TranslationError("查询过长，请缩短研究需求后重试（翻译最多支持256个子词）。")
            kwargs = {"target_prefix": [[prefix]]} if prefix else {}
            try:
                result = engine.translate_batch([pieces], beam_size=4, replace_unknowns=True, length_penalty=0.2, max_input_length=0,
                                                max_decoding_length=512, **kwargs)[0].hypotheses[0]
            except RuntimeError as error:
                raise TranslationError("本地翻译失败，请重试或直接使用英文。") from error
            if prefix and result and result[0] == prefix:
                result = result[1:]
            output = tokenizer.decode(result).replace("▁", " ").strip()
            if not output or (direction == "zh_en" and HAN.search(output)):
                raise TranslationError("未能得到完整的英文译文，请调整中文表述或直接使用英文。")
            return output

    def warm_up(self):
        """Load both models ahead of the first query so a live demo does not pause for several seconds."""
        for text, direction in (("卫星轨道", "zh_en"), ("orbit prediction", "en_zh")):
            try:
                self.translate(text, direction)
            except TranslationError:
                return

    def to_english(self, text):
        return self.translate(text, "zh_en")

    def labels(self, decision):
        return {option["option_id"]: self.translate(option["label"], "en_zh")
                for option in decision["options"]}
