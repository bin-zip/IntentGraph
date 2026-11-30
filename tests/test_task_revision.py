import copy
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from intentgraph.task_prep import apply_task_reviews


def fixture():
    tasks, queries, reviews = [], [], []
    for i, approved in enumerate((True, False)):
        qid = str(i)
        tasks.append({"query_id": qid, "full_goal": "full goal", "variant": "shortened", "group_id": "topic", "source_group_id": "source", "split": "dev", "human_review": {"status": "pending"}})
        queries.append({"query_id": qid, "text": f"query {i}"})
        reviews.append({"query_id": qid, "full_goal": "full goal", "variant": "shortened", "public_query": f"query {i}", "approved": approved, "reviewer": "Human", "notes": "review", "user_type": None, "expected_action": None, "answer_rule": None})
    changes = [{"query_id": "1", "text": "more specific query", "reason": "human requested clarification"}]
    return tasks, queries, reviews, changes


class TaskRevisionTests(unittest.TestCase):
    def test_approvals_only_carry_to_unchanged_text(self):
        inputs = fixture()
        original = copy.deepcopy(inputs)
        tasks, queries = apply_task_reviews(*inputs)
        self.assertEqual(tasks[0]["human_review"]["status"], "approved")
        self.assertEqual(tasks[1]["human_review"]["status"], "pending")
        self.assertIsNone(tasks[1]["human_review"]["reviewer"])
        self.assertEqual(tasks[1]["previous_human_review"]["status"], "rejected")
        self.assertEqual(queries[1]["text"], "more specific query")
        self.assertEqual(inputs, original)

    def test_review_for_different_text_rejected(self):
        inputs = fixture()
        inputs[2][1]["public_query"] = "stale text"
        with self.assertRaises(ValueError):
            apply_task_reviews(*inputs)

    def test_missing_duplicate_or_unknown_ids_rejected(self):
        for variant in ("missing", "duplicate", "unknown"):
            inputs = fixture()
            if variant == "missing": inputs[2].pop()
            elif variant == "duplicate": inputs[2].append(copy.deepcopy(inputs[2][0]))
            else: inputs[3][0]["query_id"] = "unknown"
            with self.assertRaises(ValueError):
                apply_task_reviews(*inputs)

    def test_approved_query_cannot_be_silently_rewritten(self):
        inputs = fixture()
        inputs[3][0]["query_id"] = "0"
        with self.assertRaises(ValueError):
            apply_task_reviews(*inputs)
        inputs = fixture()
        inputs[2][0]["approved"] = "true"
        with self.assertRaises(ValueError):
            apply_task_reviews(*inputs)


if __name__ == "__main__":
    unittest.main()
