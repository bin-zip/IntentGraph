"""b-v2 option-quality rules, the b-v1 reproduction switch and the concept map."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from intentgraph.clarification import Clarifier, analyze, decide
from intentgraph.concepts import extract_concepts, role_cues, role_vocabulary, tokens
from intentgraph.insight import concept_map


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


class ProfileTests(unittest.TestCase):
    def test_truncated_and_generic_cues_are_dropped_only_in_v2(self):
        title = "Robust Speech Recognition using Large Language Models"
        self.assertIn(tokens("large language"), role_cues(title))
        self.assertNotIn(tokens("large language"), role_cues(title, strict=True))
        generic = "Code Generation via Comment Perspective"
        self.assertIn(tokens("comment perspective"), role_cues(generic))
        self.assertNotIn(tokens("comment perspective"), role_cues(generic, strict=True))
        kept = "Relation Extraction via Causality-Pruned Semantic Dependency Forest"
        self.assertIn(tokens("Causality-Pruned Semantic Dependency Forest"), role_cues(kept, strict=True))

    def test_v2_extends_but_never_drops_v1_vocabulary_except_background_fields(self):
        v1, v2 = role_vocabulary("b-v1"), role_vocabulary("b-v2")
        for role, phrases in v1.items():
            missing = set(phrases) - set(v2[role])
            self.assertLessEqual(missing, {"natural language processing"})
        self.assertIn("relation extraction", v2["task"])
        with self.assertRaisesRegex(ValueError, "unknown B profile"):
            role_vocabulary("b-v9")

    def test_single_title_cue_is_not_an_option_in_v2(self):
        rows = candidates(
            ("Sentiment analysis via Prompt Ensembling Heads", "We study sentiment analysis."),
            ("Sentiment analysis via Graph Distillation Paths", "We study sentiment analysis."),
            ("Sentiment analysis for reviews", "We study sentiment analysis."),
        )
        q = query("sentiment analysis")
        v1 = analyze(q, rows, profile="b-v1")
        v2 = analyze(q, rows, profile="b-v2")
        self.assertTrue(v1.options)
        self.assertFalse(v2.options)

    def test_new_vocabulary_finds_task_directions(self):
        rows = candidates(
            ("Relation extraction from documents", "Information extraction of relations."),
            ("Document-level relation extraction", "Information extraction with graphs."),
            ("Event extraction with prompts", "Information extraction of events."),
            ("Zero-resource event extraction", "Information extraction for events."),
        )
        q = query("information extraction")
        self.assertFalse(Clarifier(profile="b-v1").decide(q, rows, "always_ask")["ask"])
        decision = decide(q, rows, "always_ask")
        self.assertTrue(decision["ask"])
        self.assertEqual({o["label"] for o in decision["options"]}, {"Relation extraction", "Event extraction"})

    def test_all_caps_title_labels_are_softened_in_v2(self):
        from intentgraph.clarification import display_case
        self.assertEqual(display_case("IN-CONTEXT LEARNING"), "In-Context Learning")
        self.assertEqual(display_case("LLM AGENTS"), "LLM Agents")
        self.assertEqual(display_case("Fine-tuning"), "Fine-tuning")
        self.assertEqual(display_case("NLP"), "NLP")

    def test_unknown_profile_is_an_error(self):
        with self.assertRaisesRegex(ValueError, "unknown B profile"):
            analyze(query("x"), [], profile="b-v0")


class ConceptMapTests(unittest.TestCase):
    def setUp(self):
        self.rows = candidates(
            ("Structured pruning for model compression", "Pruning removes weights."),
            ("Model compression with quantization", "Quantization lowers precision; knowledge distillation helps."),
            ("Channel pruning for model compression", "Pruning channels with knowledge distillation."),
            ("Quantisation for neural model compression", "Low-bit quantization."),
        )
        self.q = query("model compression")

    def test_options_become_highlighted_nodes_with_verbatim_edges(self):
        decision = decide(self.q, self.rows, "always_ask")
        graph = concept_map(self.q, self.rows, decision)
        highlighted = {node["option_id"] for node in graph["concepts"] if node["option_id"]}
        self.assertEqual(highlighted, {o["option_id"] for o in decision["options"]})
        papers = {row["paper"]["paper_id"]: row["paper"] for row in self.rows}
        ids = {node["concept_id"] for node in graph["concepts"]}
        for edge in graph["edges"]:
            self.assertIn(edge["concept_id"], ids)
            self.assertIn(edge["quote"], papers[edge["paper_id"]][edge["field"]])
        labels = {node["label"].casefold() for node in graph["concepts"]}
        self.assertNotIn("model compression", labels)

    def test_small_or_empty_pools_return_an_empty_map(self):
        self.assertEqual(concept_map(self.q, self.rows[:1]), {"papers": [], "concepts": [], "edges": []})


if __name__ == "__main__":
    unittest.main()
