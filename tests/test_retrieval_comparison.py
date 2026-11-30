import copy
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from compare_retrieval_pools import compare


class ComparisonTests(unittest.TestCase):
    def fixture(self):
        q = {"query_id": "q", "text": "words"}
        old = [{"query": q, "candidates": [{"paper": {"paper_id": "a", "title": "A"}}]}]
        new = [{"query": q, "candidates": [{"paper": {"paper_id": "b", "title": "B"}}]}]
        manifest = {"queries_sha256": "same-query", "corpus_sha256": "same-corpus", "query_ids": ["q"], "limit": 30}
        tasks = [{"query_id": "q", "group_id": "topic", "reference_paper_ids": ["b", "c"]}]
        return old, manifest, new, copy.deepcopy(manifest), tasks, []

    def test_reference_coverage_is_not_relevance_labeling(self):
        data = self.fixture()
        result = compare(*data)
        self.assertEqual((result["old_hit_tasks"], result["new_hit_tasks"]), (0, 1))
        self.assertNotIn("precision", result)
        self.assertNotIn("ndcg", result)
        self.assertNotIn("grade", data[2][0]["candidates"][0])

    def test_comparison_requires_same_query_corpus_and_budget(self):
        for key in ("queries_sha256", "corpus_sha256", "limit", "query_ids"):
            data = self.fixture()
            data[3][key] = "different"
            with self.assertRaises(ValueError):
                compare(*data)
        data = self.fixture()
        data[2][0]["query"] = {"query_id": "q", "text": "changed"}
        with self.assertRaises(ValueError):
            compare(*data)

    def test_missing_task_rejected_and_old_grade_not_inferred_for_new_paper(self):
        data = self.fixture()
        data[4].clear()
        with self.assertRaises(ValueError):
            compare(*data)
        data = self.fixture()
        data[5].append({"query_id": "q", "sample_id": "P", "paper": {"paper_id": "a"}, "grade": 0})
        result = compare(*data)
        sample = result["rows"][0]["previously_labeled_samples"][0]
        self.assertEqual(sample["human_grade"], 0)
        self.assertEqual(sample["old_rank_in_pool"], 1)
        self.assertIsNone(sample["new_rank_in_pool"])
