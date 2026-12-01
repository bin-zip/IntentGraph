"""Translation integration tests use stubs, never download or call external services."""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]
from app.backends import FixtureBackend
from app.translation import LocalTranslator, TranslationError
from app.workflow import Workflow


class StubTranslator:
    version = "test-translator"
    ready = True

    def to_english(self, text):
        return "Research on model compression"

    def labels(self, decision):
        return {option["option_id"]: "中文方向" for option in decision["options"]}


class TranslationTests(unittest.TestCase):
    def test_english_and_known_terms_without_models(self):
        with tempfile.TemporaryDirectory() as directory:
            engine = LocalTranslator(directory)
            self.assertFalse(engine.ready)
            self.assertEqual(engine.to_english("a new research question"), "a new research question")
            self.assertEqual(engine.to_english("语言模型压缩"), "language model compression")
            self.assertEqual(engine.translate("Knowledge Distillation", "en_zh"), "知识蒸馏")
            self.assertEqual(engine.models, {})

    def test_known_terms_compose_without_models(self):
        cases = {
            "表格问答": "table question answering",
            "语言模型中的偏见": "bias in language models",
            "模型压缩综述": "overview of model compression",
            "用于医学影像的联邦学习": "federated learning for medical imaging",
            "我想找用知识蒸馏压缩大型语言模型的论文": "large language models compression with knowledge distillation",
            "关于table question answering的论文": "table question answering",
            "查询扩展": "query expansion",
        }
        with tempfile.TemporaryDirectory() as directory:
            engine = LocalTranslator(directory)
            for text, english in cases.items():
                self.assertEqual(engine.to_english(text), english)
            self.assertEqual(engine.models, {})

    def test_missing_model_does_not_fake_a_translation(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(TranslationError):
                LocalTranslator(directory).to_english("请寻找涉及卫星轨道预测的研究")

    def test_translation_metadata_and_original_algorithm_inputs(self):
        with tempfile.TemporaryDirectory() as directory:
            backend = FixtureBackend(ROOT / "examples/flow.json")
            original = deepcopy(backend.fixture)
            flow = Workflow(backend, directory, translator=StubTranslator())
            run = flow.begin("我想研究模型压缩")
            self.assertEqual(run["status"], "awaiting_choice")
            self.assertEqual(run["input_text"], "我想研究模型压缩")
            self.assertEqual(run["query"]["text"], "Research on model compression")
            self.assertEqual(set(run["query"]), {"query_id", "text"})
            self.assertEqual(run["decision"]["options"], original["decision"]["options"])
            self.assertEqual(run["translation"]["labels_zh"]["latency"], "中文方向")
            done = flow.choose(run["run_id"], "select", "latency")
            self.assertEqual(done["status"], "success")
            self.assertEqual(set(done["final_order"]), set(done["initial_order"]))
            self.assertEqual(backend.fixture, original)

    def test_unavailable_query_translation_is_explicit(self):
        with tempfile.TemporaryDirectory() as directory:
            flow = Workflow(FixtureBackend(ROOT / "examples/flow.json"), directory)
            with self.assertRaises(TranslationError):
                flow.begin("模型压缩")
            self.assertEqual(flow.runs, {})

    def test_label_failure_retains_english_options(self):
        class BrokenLabels(StubTranslator):
            def labels(self, decision):
                raise TranslationError("模型不可用")
        with tempfile.TemporaryDirectory() as directory:
            flow = Workflow(FixtureBackend(ROOT / "examples/flow.json"), directory, translator=BrokenLabels())
            run = flow.begin("Research on model compression")
            self.assertEqual(run["status"], "awaiting_choice")
            self.assertEqual(run["translation"]["labels_zh"], {})
            self.assertEqual(run["translation"]["warning"], "模型不可用")
            self.assertTrue(run["decision"]["options"])

    def test_inference_failure_reports_translation_error(self):
        class Tokenizer:
            def encode(self, text, out_type):
                return ["x"]
        class BrokenEngine:
            def translate_batch(self, *args, **kwargs):
                raise RuntimeError("inference failed")
        engine = LocalTranslator()
        engine.models["en_zh"] = (BrokenEngine(), Tokenizer(), "")
        with self.assertRaisesRegex(TranslationError, "翻译失败"):
            engine.translate("an unfamiliar direction", "en_zh")

    def test_long_translation_is_not_silently_truncated(self):
        class Tokenizer:
            def encode(self, text, out_type):
                return ["x"] * 257
        engine = LocalTranslator()
        engine.models["zh_en"] = (None, Tokenizer(), "")
        with self.assertRaisesRegex(TranslationError, "过长"):
            engine.to_english("很长的中文查询")


if __name__ == "__main__":
    unittest.main()
