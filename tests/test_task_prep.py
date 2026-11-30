import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from intentgraph.task_prep import reference_groups, validate_splits, load_queries, load_frozen_pool
from prepare_a3_tasks import build_tasks, SEEDS
from prepare_a3_review import make_review_rows


def task(qid, group="topic", ref="ref", split="dev"):
    return {"query_id": qid, "group_id": group, "source_group_id": ref, "split": split, "full_goal": "goal"}


class TaskPrepTests(unittest.TestCase):
    def test_reference_links_are_transitive_and_text_duplicates_link(self):
        rows = [{"query": "one", "corpusids": [1]}, {"query": "two", "corpusids": [1, 2]},
                {"query": "three", "corpusids": [2]}, {"query": " ONE  ", "corpusids": [9]},
                {"query": "separate", "corpusids": [7]}]
        groups = reference_groups(rows)
        self.assertEqual(len({groups[i] for i in range(4)}), 1)
        self.assertNotEqual(groups[0], groups[4])

    def test_topic_and_reference_overlap_rejected_across_splits(self):
        for second in (task("b", split="test"), task("b", group="other", split="test"), task("b", ref="other", split="test")):
            with self.assertRaises(ValueError):
                validate_splits([task("a"), second])
        with self.assertRaises(ValueError):
            validate_splits([task("a"), task("a")])
        validate_splits([task("a"), task("b", "other", "other", "test")])

    def test_public_query_schema_rejects_hidden_fields_and_duplicate_ids(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "queries.jsonl"
            q = {"query_id": "a", "text": "words"}
            path.write_text(json.dumps(q) + "\n")
            self.assertEqual(load_queries(path)[0], [q])
            for rows in ([dict(q, full_goal="hidden")], [q, q], []):
                path.write_text("".join(json.dumps(x) + "\n" for x in rows))
                with self.assertRaises(ValueError):
                    load_queries(path)

    def test_draft_tasks_do_not_claim_labels_or_a_test_set(self):
        rows = [{"query": f"Full goal {i}", "corpusids": [i], "query_set": "synthetic", "specificity": 1, "quality": 2} for i in range(20)]
        tasks, queries, _ = build_tasks(rows)
        self.assertEqual(len(tasks), 10)
        self.assertEqual(len({t["group_id"] for t in tasks}), 5)
        self.assertTrue(all(t["split"] == "dev" and t["human_review"]["status"] == "pending" for t in tasks))
        self.assertTrue(all(t["user_type"] is None and t["answer_rule"] is None for t in tasks))
        self.assertTrue(all(set(q) == {"query_id", "text"} for q in queries))
        for i, (row_index, _, _) in enumerate(SEEDS):
            self.assertEqual(tasks[i*2]["full_goal"], tasks[i*2+1]["full_goal"])
            self.assertEqual(queries[i*2]["text"], rows[row_index]["query"])

    def test_frozen_pool_tampering_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            raw = (json.dumps({"query": {"query_id": "a", "text": "x"}, "candidates": []}) + "\n").encode()
            (folder / "pools.jsonl").write_bytes(raw)
            manifest = {"status": "complete", "pools_sha256": hashlib.sha256(raw).hexdigest(), "query_ids": ["a"]}
            (folder / "manifest.json").write_text(json.dumps(manifest))
            self.assertEqual(len(load_frozen_pool(folder)[0]), 1)
            (folder / "pools.jsonl").write_bytes(raw + b"\n")
            with self.assertRaises(ValueError):
                load_frozen_pool(folder)

    def test_review_rows_are_unlabeled_anonymized_and_balanced(self):
        candidates = [{"paper": {"paper_id": str(i), "title": "title", "abstract": "text", "source": "synthetic"}, "initial_rank": i+1, "retrieval_score": 99-i} for i in range(9)]
        pools = [{"query": {"query_id": "a", "text": "x"}, "candidates": candidates}]
        rows, load = make_review_rows([task("a")], pools)
        self.assertEqual(len(rows), 9)
        self.assertEqual(len(set(load.values())), 1)
        self.assertTrue(all(row["grade"] is None and row["cross_grade"] is None for row in rows))
        self.assertTrue(all("initial_rank" not in row and "retrieval_score" not in row and "reference_paper_ids" not in row for row in rows))
        self.assertTrue(all(row["primary_reviewer"] != row["cross_reviewer"] for row in rows))
        with self.assertRaises(ValueError):
            make_review_rows([task("different")], pools)


if __name__ == "__main__":
    unittest.main()
