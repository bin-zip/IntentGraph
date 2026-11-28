import json
import math
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from intentgraph.evaluation import evaluate, ndcg_at_k


def fixture():
    pools = [{"query": {"query_id": "q1", "text": "synthetic"},
              "candidates": [{"paper": {"paper_id": p}} for p in ("a", "b", "c")]}]
    labels = [{"query_id": "q1", "paper_id": p, "grade": g}
              for p, g in zip(("a", "b", "c"), (0, 1, 2))]
    runs = [{"query_id": "q1", "status": "success", "asked": True,
             "final_order": ["c", "b", "a"]}]
    return pools, labels, runs


class MetricTests(unittest.TestCase):
    def test_hand_calculated_ideal_reverse_and_cutoff(self):
        rel = {"a": 2, "b": 1, "c": 0}
        self.assertEqual(ndcg_at_k(["a", "b", "c"], rel), 1.0)
        self.assertAlmostEqual(ndcg_at_k(["c", "b", "a"], rel),
                               (1 / math.log2(3) + 3 / 2) / (3 + 1 / math.log2(3)))
        self.assertEqual(ndcg_at_k(["c", "b", "a"], rel, 1), 0.0)
        self.assertAlmostEqual(ndcg_at_k(["b", "a", "c"], rel, 1), 1 / 3)

    def test_short_empty_zero_and_tied_grades(self):
        self.assertEqual(ndcg_at_k(["a"], {"a": 2}), 1)
        self.assertIsNone(ndcg_at_k([], {}))
        self.assertIsNone(ndcg_at_k(["a"], {"a": 0}))
        self.assertEqual(ndcg_at_k(["b", "a"], {"a": 1, "b": 1}), 1)

    def test_missing_labels_even_outside_top_k(self):
        for rel in ({"a": 2}, {"a": 2, "b": None}):
            with self.assertRaises(ValueError):
                ndcg_at_k(["a", "b"], rel, 1)

    def test_invalid_grades_ids_and_cutoffs(self):
        for grade in (True, False, -1, 3, 1.0, "2"):
            with self.assertRaises(ValueError):
                ndcg_at_k(["a"], {"a": grade})
        for ranking in (["a", "a"], ["foreign"], [""]):
            with self.assertRaises(ValueError):
                ndcg_at_k(ranking, {"a": 2})
        for k in (0, -1, True, 1.5):
            with self.assertRaises(ValueError):
                ndcg_at_k(["a"], {"a": 2}, k)

    def test_paired_improvement_and_regression(self):
        pools, labels, runs = fixture()
        r = evaluate(pools, labels, runs)
        self.assertEqual(r["scored_queries"], 1)
        self.assertEqual(r["mean_final_ndcg"], 1)
        self.assertGreater(r["mean_delta"], 0)
        self.assertEqual(r["regression_rate"], 0)
        self.assertEqual(r["ask_rate"], 1)
        pools[0]["candidates"].reverse()
        runs[0]["final_order"].reverse()
        self.assertEqual(evaluate(pools, labels, runs)["regression_rate"], 1)

    def test_missing_labels_do_not_become_zero(self):
        pools, labels, runs = fixture()
        labels[1]["grade"] = None
        r = evaluate(pools, labels[:2], runs)
        self.assertEqual(r["missing_label_pairs"], 2)
        self.assertEqual(r["rows"][0]["missing_label_ids"], ["b", "c"])
        self.assertIsNone(r["mean_final_ndcg"])
        self.assertEqual(r["coverage"], 0)

    def test_zero_idcg_and_empty_pool_are_excluded(self):
        pools, labels, runs = fixture()
        for label in labels:
            label["grade"] = 0
        r = evaluate(pools, labels, runs)
        self.assertEqual(r["zero_idcg_queries"], 1)
        self.assertIsNone(r["mean_delta"])
        pools[0]["candidates"] = []
        runs[0].update(status="empty", asked=False, final_order=[])
        r = evaluate(pools, [], runs)
        self.assertEqual(r["empty_runs"], 1)
        self.assertEqual(r["zero_idcg_queries"], 1)

    def test_failure_and_missing_run_denominators(self):
        pools, labels, runs = fixture()
        pools.append({"query": {"query_id": "q2"}, "candidates": []})
        runs[0].update(status="error", asked=None)
        r = evaluate(pools, labels, runs)
        self.assertEqual(r["total_queries"], 2)
        self.assertEqual(r["error_runs"], 1)
        self.assertEqual(r["missing_runs"], 1)
        self.assertEqual(r["unknown_ask_queries"], 2)
        self.assertIsNone(r["ask_rate"])
        self.assertIsNone(r["mean_final_ndcg"])

    def test_partial_failure_keeps_paired_mean(self):
        pools, labels, runs = fixture()
        pools.append({"query": {"query_id": "q2"}, "candidates": []})
        r = evaluate(pools, labels, runs)
        self.assertEqual(r["scored_query_ids"], ["q1"])
        self.assertEqual(r["coverage"], 0.5)
        self.assertEqual(r["mean_final_ndcg"], 1)
        self.assertIsNone(r["ask_rate"])

    def test_invalid_candidate_permutations(self):
        for order in (["a", "b"], ["a", "b", "d"], ["a", "a", "c"]):
            pools, labels, runs = fixture()
            runs[0]["final_order"] = order
            with self.assertRaises(ValueError):
                evaluate(pools, labels, runs)

    def test_duplicate_foreign_labels_and_review_conflicts(self):
        pools, labels, runs = fixture()
        for bad in (labels + [labels[0]], labels + [{"query_id": "q9", "paper_id": "a", "grade": 2}]):
            with self.assertRaises(ValueError):
                evaluate(pools, bad, runs)
        labels[0]["cross_grade"] = 2
        with self.assertRaises(ValueError):
            evaluate(pools, labels, runs)
        labels[0]["cross_grade"] = 0
        labels[0]["paper"] = {"paper_id": labels[0].pop("paper_id")}
        self.assertEqual(evaluate(pools, labels, runs)["scored_queries"], 1)

    def test_invalid_run_records(self):
        for change in ({"status": "unknown"}, {"asked": 1}, {"asked": None}, {"status": "empty"}, {"query_id": "other"}):
            pools, labels, runs = fixture()
            runs[0].update(change)
            with self.assertRaises(ValueError):
                evaluate(pools, labels, runs)
        pools, labels, runs = fixture()
        with self.assertRaises(ValueError):
            evaluate(pools, labels, runs * 2)


class CommandTests(unittest.TestCase):
    def test_command_output_and_pool_identity(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pools, labels, runs = fixture()
            raw = (json.dumps(pools[0]) + "\n").encode()
            (root / "pools.jsonl").write_bytes(raw)
            digest = hashlib.sha256(raw).hexdigest()
            (root / "manifest.json").write_text(json.dumps({"status": "complete", "pools_sha256": digest, "query_ids": ["q1"], "stage": "synthetic_test"}))
            (root / "labels.jsonl").write_text("".join(json.dumps(x) + "\n" for x in labels))
            envelope = {"pools_sha256": digest, "method": "synthetic_test", "records": runs}
            (root / "runs.json").write_text(json.dumps(envelope))
            # Patch only the output root so tests leave no real experiment artifacts.
            import importlib.util
            spec = importlib.util.spec_from_file_location("score_fixed_pool", ROOT / "scripts/score_fixed_pool.py")
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            from unittest.mock import patch
            for folder in ("src/intentgraph", "scripts"):
                (root / folder).mkdir(parents=True, exist_ok=True)
            for name in ("src/intentgraph/evaluation.py", "scripts/score_fixed_pool.py"):
                (root / name).write_bytes((ROOT / name).read_bytes())
            argv = ["score", "--pool", str(root), "--labels", str(root / "labels.jsonl"), "--runs", str(root / "runs.json")]
            with patch.object(module, "ROOT", root), patch.object(sys, "argv", argv):
                module.main()
                report = json.loads(next((root / "results/evaluation_scores").glob("*/metrics.json")).read_text())
                self.assertEqual(report["mean_final_ndcg"], 1)
                self.assertEqual(report["pool_stage"], "synthetic_test")
                envelope["pools_sha256"] = "wrong"
                (root / "runs.json").write_text(json.dumps(envelope))
                with self.assertRaises(ValueError):
                    module.main()


if __name__ == "__main__":
    unittest.main()
