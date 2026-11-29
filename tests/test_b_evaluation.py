import unittest

from scripts.b_evaluate import proxy_ndcg, score_case, summarize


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


if __name__ == "__main__":
    unittest.main()
