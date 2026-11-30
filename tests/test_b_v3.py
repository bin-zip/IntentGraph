"""b-v3/b-v4: expected-gain (EVPI) question selection and its phrase filters."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from intentgraph.clarification import EVPI, Clarifier, decide, default_threshold, is_maximal, plain_direction  # noqa: E402
from intentgraph.concepts import DEFAULT_PROFILE, Concept, Mention, tokens  # noqa: E402
from intentgraph.reranking import rerank  # noqa: E402


def candidates(*rows):
    return [
        {
            "paper": {"paper_id": f"p{i}", "title": title, "abstract": abstract, "source": "test"},
            "initial_rank": i, "retrieval_score": 1 / i,
        }
        for i, (title, abstract) in enumerate(rows, 1)
    ]


def query(text):
    return {"query_id": "q", "text": text}


ROWS = candidates(
    ("Pruning for model compression", "We study structured pruning of channels for model compression."),
    ("Model compression on edge devices", "Quantization reduces memory on edge devices."),
    ("Channel pruning and model compression", "Pruning removes filters before fine tuning."),
    ("Quantization aware model compression", "Low bit quantization for model compression on edge devices."),
    ("Model compression survey of distillation", "Knowledge distillation transfers a teacher into a student."),
    ("Distillation for model compression", "Knowledge distillation with an ensemble teacher."),
    ("Mixed precision quantization", "Quantization of transformers for model compression."),
    ("Model compression for speech", "Pruning speech models for model compression on edge devices."),
)


class ExpectedGainTests(unittest.TestCase):
    def test_default_is_b_v4_with_its_own_threshold(self):
        self.assertEqual(DEFAULT_PROFILE, "b-v4")
        self.assertEqual(Clarifier().threshold, default_threshold("b-v4"))
        self.assertEqual(default_threshold("b-v3"), default_threshold("b-v4"))
        self.assertEqual(Clarifier(profile="b-v2").threshold, 0.13)

    def test_option_counts_follow_the_profile(self):
        for profile, most in (("b-v3", 3), ("b-v4", 3), ("b-v4-wide", 4)):
            decision = Clarifier(profile=profile).decide(query("model compression"), ROWS)
            self.assertTrue(decision["ask"])
            self.assertLessEqual(len(decision["options"]), most)
            self.assertGreaterEqual(len(decision["options"]), 2)

    def test_b_v4_accepts_phrases_from_two_papers_but_never_single_words(self):
        texts = [tokens(row["paper"]["title"] + " . " + row["paper"]["abstract"]) for row in ROWS]
        args = (tokens("model compression"), {"model", "compression"}, set(range(len(ROWS))), len(ROWS), texts)

        def phrase(text, papers):
            return Concept(tokens(text), {i: Mention("x", {}, 1.0) for i in range(papers)})

        self.assertFalse(plain_direction(phrase("knowledge distillation", 2), *args, EVPI["b-v3"]))
        self.assertTrue(plain_direction(phrase("knowledge distillation", 2), *args, EVPI["b-v4"]))
        self.assertFalse(plain_direction(phrase("quantization", 4), *args, EVPI["b-v4"]))

    def test_question_reports_expected_gain_and_keeps_verbatim_evidence(self):
        decision = decide(query("model compression"), ROWS)
        self.assertTrue(decision["ask"])
        scores = decision["scores"]
        for key in ("expected_gain", "expected_answer_rate", "expected_rr_before", "ask_score"):
            self.assertIn(key, scores)
        self.assertGreater(scores["expected_gain"], 0)
        self.assertLessEqual(scores["expected_answer_rate"], 1)
        papers = {row["paper"]["paper_id"]: row["paper"] for row in ROWS}
        for option in decision["options"]:
            for evidence in option["evidence"]:
                self.assertIn(evidence["quote"], papers[evidence["paper_id"]][evidence["field"]])
            rerank(query("model compression"), ROWS, option)  # C accepts every option

    def test_threshold_still_gates_the_question(self):
        decision = Clarifier(threshold=1).decide(query("model compression"), ROWS)
        self.assertFalse(decision["ask"])
        self.assertEqual(decision["options"], [])
        self.assertIn("Expected reciprocal-rank gain", decision["reason"])

    def test_explicit_overview_and_scoped_query_are_respected(self):
        self.assertFalse(decide(query("overview of model compression"), ROWS)["ask"])
        scoped = decide(query("model compression with pruning"), ROWS)
        labels = {tokens(option["label"]) for option in scoped["options"]}
        self.assertNotIn(tokens("pruning"), labels)

    def test_prefix_of_a_longer_term_is_not_a_direction(self):
        texts = [tokens("word error rate drops"), tokens("lower word error rate"), tokens("word error rate on noisy speech")]
        concept = Concept(tokens("word error"), {i: Mention("x", {}, 1.0) for i in range(3)})
        self.assertFalse(is_maximal(concept, texts))
        full = Concept(tokens("word error rate"), {i: Mention("x", {}, 1.0) for i in range(3)})
        self.assertTrue(is_maximal(full, texts))

    def test_chosen_direction_is_weighted_in_c_intent(self):
        decision = decide(query("model compression"), ROWS)
        self.assertTrue(decision["options"])
        for option in decision["options"]:
            self.assertTrue(option["intent_text"].lower().endswith(f", {option['label'].lower()}"))
        v2 = Clarifier(profile="b-v2").decide(query("model compression"), ROWS)
        for option in v2["options"]:
            self.assertFalse(option["intent_text"].lower().endswith(f", {option['label'].lower()}"))

    def test_v2_decisions_are_unchanged_by_the_new_profile(self):
        v2 = Clarifier(profile="b-v2").decide(query("model compression"), ROWS)
        self.assertNotIn("expected_gain", v2["scores"])


if __name__ == "__main__":
    unittest.main()
