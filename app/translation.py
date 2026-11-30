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

    def to_english(self, text):
        return self.translate(text, "zh_en")

    def labels(self, decision):
        return {option["option_id"]: self.translate(option["label"], "en_zh")
                for option in decision["options"]}
