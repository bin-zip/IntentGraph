import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from intentgraph.clarification import Clarifier, decide
from intentgraph.concepts import extract_concepts, tokens
from intentgraph.llm_clarification import Completion, ModelError, direct_decision, formulate


def candidates(*titles):
    return [
        {
            "paper": {"paper_id": f"p{i}", "title": title, "abstract": "", "source": "test"},
            "initial_rank": i, "retrieval_score": 1 / i,
        }
        for i, title in enumerate(titles, 1)
    ]


def query(text):
    return {"query_id": "q", "text": text}


def complete(data):
    return lambda _, __: Completion(json.dumps(data), "test", 0, {}, "test")


class ClarificationTests(unittest.TestCase):
    def setUp(self):
        self.rows = candidates(
            "Structured pruning for model compression",
            "Model compression with quantization",
            "Channel pruning for model compression",
            "Quantisation for neural model compression",
        )

    def test_comparable_policies_keep_real_evidence(self):
        q = query("model compression")
        graph = decide(q, self.rows, "always_ask")
        selective = Clarifier(threshold=0).decide(q, self.rows)
        semantic = decide(q, self.rows, "semantic_always_ask")
        self.assertTrue(graph["ask"])
        self.assertTrue(semantic["ask"])
        self.assertEqual(graph["options"], selective["options"])
        self.assertEqual(graph["scores"], selective["scores"])
        by_id = {row["paper"]["paper_id"]: row["paper"] for row in self.rows}
        reps = set()
        for option in graph["options"]:
            self.assertTrue(option["intent_text"].startswith(q["text"]))
            sources = {ev["paper_id"] for ev in option["evidence"]}
            self.assertEqual(len(sources), 2)
            self.assertEqual(len(sources), len(option["evidence"]))
            for ev in option["evidence"]:
                self.assertIn(ev["quote"], by_id[ev["paper_id"]][ev["field"]])
            rep = option["evidence"][0]
            reps.add(rep["paper_id"])
            self.assertIn(rep["quote"], by_id[rep["paper_id"]][rep["field"]])
        self.assertEqual(len(reps), len(graph["options"]))
        self.assertEqual(graph, decide(q, self.rows, "always_ask"))

    def test_empty_single_scope_overview_and_threshold(self):
        q = query("model compression")
        for decision in (
            decide(q, []), decide(q, self.rows[:1]),
            decide(query("model compression with pruning"), self.rows),
            decide(query("overview of model compression"), self.rows),
            Clarifier(threshold=1).decide(q, self.rows),
        ):
            self.assertFalse(decision["ask"])
            self.assertEqual(decision["options"], [])
            self.assertEqual(decision["question"], "")

    def test_unsupported_single_direction_abstains(self):
        d = decide(query("model compression"), self.rows[::2][:1])
        self.assertFalse(d["ask"])
        d = decide(query("model compression"), candidates(
            "Structured pruning for model compression", "Channel pruning for model compression",
        ), "always_ask")
        self.assertFalse(d["ask"])

    def test_off_topic_papers_cannot_drive_a_clarification(self):
        rows = candidates(
            "Hallucination Detection in Text Generation",
            "Detecting Hallucinations in Language Generation",
            "Pruning for Compact Neural Networks",
            "Quantization for Efficient Neural Networks",
        )
        q = query("Can you point me to literature on hallucination detection in text generation?")
        for policy in ("always_ask", "semantic_always_ask"):
            with self.subTest(policy=policy):
                self.assertFalse(decide(q, rows, policy)["ask"])

    def test_title_method_keeps_the_complete_phrase(self):
        rows = candidates(
            "Supporting Medical Relation Extraction via Causality-Pruned Semantic Dependency Forest",
        )
        concepts, _ = extract_concepts(rows)
        methods = {c.key: c.label for c in concepts if c.roles["method"]}
        phrase = "Causality-Pruned Semantic Dependency Forest"
        self.assertEqual(methods[tokens(phrase)], phrase)
        self.assertNotIn(tokens("Causality-Pruned Semantic"), methods)

    def test_explicit_acronym_and_variant_map_to_same_evidence_edges(self):
        rows = candidates(
            "Differential privacy (DP) in federated learning",
            "A DP mechanism for federated learning",
        )
        graph, _ = extract_concepts(rows)
        concept = next(item for item in graph if item.key == tokens("differential privacy"))
        self.assertEqual(len(concept.mentions), 2)
        self.assertIn("DP", concept.mentions[1].evidence["quote"])
        self.assertEqual(tokens("quantisation"), tokens("quantization"))

    def test_invalid_candidates_and_policy_are_explicit_errors(self):
        self.rows[1]["paper"]["paper_id"] = self.rows[0]["paper"]["paper_id"]
        with self.assertRaisesRegex(ValueError, "unique"):
            decide(query("model compression"), self.rows)
        with self.assertRaisesRegex(ValueError, "unknown"):
            decide(query("model compression"), [], "random")


class ModelTests(unittest.TestCase):
    def setUp(self):
        self.q = query("model compression")
        self.rows = candidates("Pruning for model compression", "Quantization for model compression")
        self.output = {
            "ask": True, "question": "Which method should we focus on?", "reason": "Two methods are supported.",
            "options": [
                {"label": label, "intent_text": label,
                 "evidence": [{"paper_id": pid, "field": "title", "quote": label}]}
                for pid, label in (("p1", "Pruning"), ("p2", "Quantization"))
            ],
        }

    def test_model_option_provenance(self):
        decision, _ = direct_decision(self.q, self.rows, complete(self.output))
        self.assertTrue(decision["ask"])
        for bad in (
            {"paper_id": "out-of-pool", "field": "title", "quote": "Pruning"},
            {"paper_id": "p1", "field": "title", "quote": "Pruning with evidence"},
        ):
            with self.subTest(bad=bad):
                self.output["options"][0]["evidence"] = [bad]
                with self.assertRaisesRegex(ModelError, "verbatim"):
                    direct_decision(self.q, self.rows, complete(self.output))

    def test_formulation_keeps_intents_and_provenance(self):
        initial, _ = direct_decision(self.q, self.rows, complete(self.output))
        updated, _ = formulate(self.q, self.rows, initial, complete({
            "question": "Which compression approach do you want?",
            "labels": {"direction-1": "Weight pruning", "direction-2": "Weight quantization"},
        }))
        for before, after in zip(initial["options"], updated["options"]):
            for field in ("option_id", "intent_text", "evidence"):
                self.assertEqual(before[field], after[field])
        self.assertNotEqual(initial["question"], updated["question"])
        with self.assertRaisesRegex(ModelError, "option IDs"):
            formulate(self.q, self.rows, initial, complete({"question": "Which?", "labels": {}}))


if __name__ == "__main__":
    unittest.main()
