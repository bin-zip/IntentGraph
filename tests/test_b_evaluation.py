from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from scripts.b_evaluate import (
    assemble_judgments, proposals, proxy_ndcg, read, review, score, score_case, summarize, write,
)


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.case = {
            "query": {"query_id": "q", "text": "model compression"},
            "candidates": [
                {"paper": {"paper_id": paper_id}, "initial_rank": rank}
                for rank, paper_id in enumerate(("p0", "p1"), 1)
            ],
        }
        self.option = {"option_id": "o", "intent_text": "quantization"}
        self.report = {
            "arms": {"always_ask": {
                "status": "ok", "decision_ms": 1, "decision": {
                    "ask": True, "options": [self.option], "scores": {"ask_score": 0.5},
                },
            }},
        }
        self.judgment = {
            "group_id": "compression", "task_type": "ambiguous", "relevance": {"p0": 0, "p1": 2},
            "choices": {"always_ask": {"action": "skip", "option_id": None}},
        }

    def rerank(self, query, candidates, option):
        order = ["p1", "p0"] if option is self.option else ["p0", "p1"]
        return [{"paper_id": paper_id, "score": -i} for i, paper_id in enumerate(order)]

    def test_skip_preserves_ranking_and_oracle_is_logged_separately(self):
        row = score_case(self.case, self.report, self.judgment, self.rerank, proxy_ndcg)
        methods = row["methods"]
        self.assertEqual(methods["always_ask"]["final_order"], ["p0", "p1"])
        self.assertEqual(methods["always_ask"]["ndcg_at_10"], methods["no_ask"]["ndcg_at_10"])
        self.assertEqual(methods["always_ask"]["oracle_ndcg_at_10"], 1.0)
        self.assertEqual(summarize([row])["always_ask"]["paired_scored"], 1)

    def test_stale_choice_and_missing_labels_are_errors(self):
        self.judgment["choices"]["always_ask"] = {"action": "select", "option_id": "stale"}
        with self.assertRaisesRegex(ValueError, "not a current option"):
            score_case(self.case, self.report, self.judgment, self.rerank, proxy_ndcg)
        del self.judgment["relevance"]["p0"]
        with self.assertRaisesRegex(ValueError, "complete"):
            score_case(self.case, self.report, self.judgment, self.rerank, proxy_ndcg)

    def test_undefined_ndcg_is_counted_without_paired_score(self):
        self.judgment["relevance"]["p1"] = 0
        row = score_case(self.case, self.report, self.judgment, self.rerank, proxy_ndcg)
        result = summarize([row])["always_ask"]
        self.assertEqual(result["ask_count"], 1)
        self.assertEqual(result["paired_scored"], 0)
        self.assertIsNone(result["paired_ndcg_at_10"])


class JointEvaluationTests(unittest.TestCase):
    def test_frozen_pool_grades_and_blind_responses_end_to_end(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            case = {
                "query": {"query_id": "q", "text": "model compression"},
                "candidates": [
                    {
                        "paper": {"paper_id": pid, "title": title, "abstract": "", "source": "test"},
                        "initial_rank": rank, "retrieval_score": 1 / rank,
                    }
                    for rank, (pid, title) in enumerate((
                        ("p0", "Model Compression by Pruning"),
                        ("p1", "Model Compression using Quantization"),
                    ), 1)
                ],
            }
            frozen = root / "pools.jsonl"
            frozen.write_text(json.dumps(case) + "\n", encoding="utf-8")
            pool_hash = sha256(frozen.read_bytes()).hexdigest()
            write(root / "manifest.json", {
                "status": "complete", "query_ids": ["q"], "pools_sha256": pool_hash,
            })
            shared = {"pool": root, "cases": None}
            proposed, reviewed, mapping, labels, judgments, report = [
                root / name for name in ("p.json", "r.json", "m.json", "a.jsonl", "j.json", "s.json")
            ]
            proposals(SimpleNamespace(**shared, output=proposed, embeddings=None, llm=False,
                                      calibration=None, threshold=0))
            review(SimpleNamespace(**shared, proposals=proposed, output=reviewed, method_map=mapping))
            packet = read(reviewed)
            self.assertEqual(len(packet["items"]), 1)
            for item in packet["items"]:
                desired = next(o for o in item["options"] if "quantization" in o["label"].lower())
                item["judgment"]["choice"] = {"action": "select", "option_id": desired["option_id"]}
            write(reviewed, packet)
            label_rows = [
                {"query_id": "q", "paper": {"paper_id": "p0"}, "grade": 0, "cross_grade": 0},
                {"query_id": "q", "paper": {"paper_id": "p1"}, "grade": 2},
            ]
            args = SimpleNamespace(**shared, proposals=proposed, labels=labels, reviewed=reviewed,
                                   method_map=mapping, tasks=None, split="development",
                                   response_source="human", output=judgments)
            labels.write_text(json.dumps(label_rows[0]) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "missing an adjudicated grade"):
                assemble_judgments(args)
            older = {**label_rows[0], "public_query": "older query text"}
            labels.write_text("".join(json.dumps(r) + "\n" for r in (older, label_rows[1])), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "different query text"):
                assemble_judgments(args)
            labels.write_text("".join(json.dumps(r) + "\n" for r in label_rows), encoding="utf-8")
            assemble_judgments(args)
            score(SimpleNamespace(**shared, proposals=proposed, judgments=judgments,
                                  calibration=None, proxy=False, output=report))
            result = read(report)
            self.assertEqual(result["cases_sha256"], pool_hash)
            self.assertEqual(result["response_source"], "human")
            for method in ("selective", "semantic_only"):
                arm = result["summary"][method]
                self.assertEqual((arm["paired_scored"], arm["paired_improved"]), (1, 1))
                self.assertEqual(arm["paired_ndcg_at_10"], 1.0)
            packet["items"][0]["question"] = "Modified after review?"
            write(reviewed, packet)
            with self.assertRaisesRegex(ValueError, "review item"):
                assemble_judgments(args)


if __name__ == "__main__":
    unittest.main()
