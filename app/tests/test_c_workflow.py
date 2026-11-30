"""C-only behavior and HTTP integration checks, using explicit synthetic inputs."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, ProxyHandler, build_opener

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]
from intentgraph.reranking import rerank
from app.backends import FixtureBackend, ModuleBackend
from app.server import make_server
from app.workflow import StateError, Workflow

TEST_TEMP = ROOT / "results" / "c_test_tmp"
TEST_TEMP.mkdir(parents=True, exist_ok=True)


class RerankingTests(unittest.TestCase):
    def setUp(self):
        self.fixture = json.loads((ROOT / "examples" / "flow.json").read_text(encoding="utf-8"))
        self.query = self.fixture["query"]
        self.rows = self.fixture["candidates"]
        self.storage, self.latency = self.fixture["decision"]["options"]

    def test_choice_changes_real_computation_without_mutating_inputs(self):
        before = deepcopy(self.fixture)
        storage = rerank(self.query, self.rows, self.storage)
        latency = rerank(self.query, self.rows, self.latency)
        self.assertEqual(storage[0]["paper_id"], "synthetic:p1")
        self.assertEqual(latency[0]["paper_id"], "synthetic:p2")
        self.assertNotEqual(storage, latency)
        self.assertEqual(self.fixture, before)
        self.assertEqual(latency, rerank(self.query, self.rows, self.latency))
        self.assertEqual({r["paper_id"] for r in latency}, {r["paper"]["paper_id"] for r in self.rows})

    def test_original_query_still_contributes_with_the_same_selected_intent(self):
        one = rerank({"query_id": "q", "text": "storage quantization"}, self.rows, self.latency)
        two = rerank({"query_id": "q", "text": "inference latency pruning"}, self.rows, self.latency)
        self.assertNotEqual({r["paper_id"]: r["score"] for r in one}, {r["paper_id"]: r["score"] for r in two})

    def test_none_is_query_only_and_uses_no_manual_default_direction(self):
        result = rerank({"query_id": "q", "text": "inference latency pruning"}, self.rows, None)
        self.assertEqual(result[0]["paper_id"], "synthetic:p2")
        self.assertEqual(rerank(self.query, [], None), [])

    def test_ties_missing_text_and_more_than_ten_candidates_preserve_pool(self):
        rows = [{"paper": {"paper_id": str(i), "title": "", "abstract": "", "source": "test"},
                 "initial_rank": i + 1, "retrieval_score": 10 - i} for i in range(15)]
        result = rerank(self.query, rows, None)
        self.assertEqual([r["paper_id"] for r in result], [str(i) for i in range(15)])
        self.assertTrue(all(r["score"] == 0 for r in result))

    def test_invalid_pool_or_hidden_fields_are_rejected(self):
        for mutation in ("duplicate", "rank", "score", "hidden"):
            rows = deepcopy(self.rows)
            if mutation == "duplicate": rows[1]["paper"]["paper_id"] = rows[0]["paper"]["paper_id"]
            if mutation == "rank": rows[0]["initial_rank"] = 2
            if mutation == "score": rows[0]["retrieval_score"] = float("nan")
            if mutation == "hidden": rows[0]["grade"] = 2
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                rerank(self.query, rows, None)
        with self.assertRaises(ValueError):
            rerank(dict(self.query, full_goal="hidden"), self.rows, None)

    def test_out_of_pool_and_invented_evidence_are_rejected(self):
        for field, value in (("paper_id", "outside"), ("quote", "invented quote"), ("field", "full_text")):
            option = deepcopy(self.latency)
            option["evidence"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                rerank(self.query, self.rows, option)


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=TEST_TEMP)
        self.addCleanup(self.temp.cleanup)
        self.backend = FixtureBackend(ROOT / "examples" / "flow.json")
        self.flow = Workflow(self.backend, self.temp.name, code_version="test-source")
        self.text = self.backend.examples[0]["text"]

    def start(self, method="selective"):
        return self.flow.begin(self.text, method)

    def test_select_saves_complete_replayable_log(self):
        started = self.start()
        result = self.flow.choose(started["run_id"], "select", "latency")
        self.assertEqual(result["status"], "success")
        self.assertNotEqual(result["initial_order"], result["final_order"])
        path = Path(self.temp.name) / (result["run_id"] + ".json")
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), result)
        self.assertTrue(result["synthetic"])
        self.assertEqual(result["code_version"], "test-source")
        result["final_order"].clear()
        self.assertEqual(len(self.flow.get(started["run_id"])["final_order"]), 2)

    def test_skip_overview_and_no_ask_do_not_call_reranker(self):
        def forbidden(*args): raise AssertionError("reranker should not be called")
        self.flow.ranker = forbidden
        for action in ("skip", "overview"):
            started = self.start()
            result = self.flow.choose(started["run_id"], action)
            self.assertEqual(result["status"], "success")
            self.assertEqual(result["initial_order"], result["final_order"])
        for method, text in (("no_ask", self.text), ("selective", self.backend.examples[1]["text"]),
                             ("selective", self.backend.examples[2]["text"])):
            result = self.flow.begin(text, method)
            self.assertEqual(result["status"], "success")
            self.assertIsNone(result["choice"])
            self.assertEqual(result["initial_order"], result["final_order"])

    def test_query_only_baseline_and_all_policies_use_same_ranker(self):
        calls = []
        def spy(query, rows, option):
            calls.append(deepcopy(option))
            return rerank(query, rows, option)
        self.flow.ranker = spy
        result = self.start("no_ask_rerank")
        self.assertEqual(result["status"], "success")
        self.assertEqual(calls, [None])
        results = []
        for method in ("selective", "always_ask", "semantic_only"):
            started = self.start(method)
            results.append(self.flow.choose(started["run_id"], "select", "latency")["ranking"])
        self.assertTrue(all(result == results[0] for result in results))

    def test_unknown_option_does_not_consume_turn_duplicate_click_is_idempotent(self):
        started = self.start()
        with self.assertRaises(ValueError): self.flow.choose(started["run_id"], "select", "wrong")
        self.assertEqual(self.flow.get(started["run_id"])["status"], "awaiting_choice")
        first = self.flow.choose(started["run_id"], "select", "latency")
        self.assertEqual(first, self.flow.choose(started["run_id"], "select", "latency"))
        with self.assertRaises(StateError): self.flow.choose(started["run_id"], "select", "storage")

    def test_new_search_cancels_old_question(self):
        old = self.start()
        new = self.flow.begin(self.backend.examples[1]["text"], previous_run_id=old["run_id"])
        self.assertEqual(self.flow.get(old["run_id"])["status"], "cancelled")
        self.assertIsNone(new["choice"])
        with self.assertRaises(StateError): self.flow.choose(old["run_id"], "select", "latency")

    def test_empty_and_backend_failure_are_distinct(self):
        empty = self.flow.begin(self.backend.examples[3]["text"])
        self.assertEqual(empty["status"], "empty")
        error = self.flow.begin("unsupported synthetic query")
        self.assertEqual(error["status"], "error")
        self.assertIsNotNone(error["error"])
        self.assertEqual(error["final_order"], [])
        self.assertIsNone(error["decision"])

    def test_invalid_b_evidence_is_not_displayed_as_a_valid_question(self):
        def invalid(*args):
            result = deepcopy(self.backend.fixture["decision"])
            result["options"][0]["evidence"][0]["quote"] = "invented"
            return result
        self.backend.decide = invalid
        run = self.start()
        self.assertEqual(run["status"], "error")
        self.assertIsNone(run["decision"])

    def test_bad_reranker_output_is_an_error_and_keeps_original_pool(self):
        self.flow.ranker = lambda *args: [{"paper_id": "outside", "score": 1.0}]
        started = self.start()
        result = self.flow.choose(started["run_id"], "select", "latency")
        self.assertEqual(result["status"], "error")
        self.assertEqual(len(result["initial_order"]), 2)
        self.assertEqual(result["final_order"], [])

    def test_user_wait_is_separate_from_system_time(self):
        now = [0.0]
        retrieve, decide = self.backend.retrieve, self.backend.decide
        def timed_retrieve(q): now[0] += .01; return retrieve(q)
        def timed_decide(*args): now[0] += .02; return decide(*args)
        def timed_rank(*args): now[0] += .03; return rerank(*args)
        self.backend.retrieve, self.backend.decide = timed_retrieve, timed_decide
        self.flow.clock = lambda: now[0]
        self.flow.ranker = timed_rank
        started = self.start()
        now[0] += 10
        result = self.flow.choose(started["run_id"], "select", "latency")
        self.assertAlmostEqual(result["timings_ms"]["user_wait"], 10000)
        self.assertAlmostEqual(result["timings_ms"]["system_total"], 60)

    def test_synthetic_or_unfinished_runs_cannot_be_exported_as_formal_evaluation(self):
        run = self.start("no_ask")
        with self.assertRaises(StateError): self.flow.export_evaluation(run["run_id"])

    def test_frozen_pool_hash_and_a_export_format(self):
        folder = Path(self.temp.name) / "pool"
        folder.mkdir()
        raw = (json.dumps({"query": self.backend.fixture["query"], "candidates": self.backend.fixture["candidates"]}) + "\n").encode()
        digest = sha256(raw).hexdigest()
        (folder / "pools.jsonl").write_bytes(raw)
        (folder / "manifest.json").write_text(json.dumps({"status": "complete", "pools_sha256": digest,
            "query_ids": [self.backend.fixture["query"]["query_id"]]}), encoding="utf-8")
        backend = ModuleBackend(pool=folder)
        flow = Workflow(backend, Path(self.temp.name) / "logs")
        run = flow.begin(self.text, "no_ask")
        output = flow.export_evaluation(run["run_id"])
        self.assertEqual(output["pools_sha256"], digest)
        self.assertEqual(output["records"][0], {"query_id": self.backend.fixture["query"]["query_id"],
            "status": "success", "asked": False, "final_order": run["initial_order"]})
        (folder / "pools.jsonl").write_bytes(raw + b" ")
        with self.assertRaises(ValueError): ModuleBackend(pool=folder)


    def test_two_live_backends_keep_their_own_corpus(self):
        folders = [Path(self.temp.name) / name for name in ("one.jsonl", "two.jsonl")]
        for path, pid in zip(folders, ("one", "two")):
            paper = {"paper_id": pid, "title": "model compression", "abstract": "", "source": "test"}
            path.write_text(json.dumps(paper) + "\n", encoding="utf-8")
        first, second = (ModuleBackend(papers=folder) for folder in folders)
        q = first.query("compression")
        self.assertEqual(first.retrieve(q)[0]["paper"]["paper_id"], "one")
        self.assertEqual(second.retrieve(q)[0]["paper"]["paper_id"], "two")
        run = Workflow(first, Path(self.temp.name) / "live-logs").begin("compression", "no_ask")
        self.assertEqual(run["retrieval_profile"], "bm25-v1")


class HttpTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=TEST_TEMP)
        self.backend = FixtureBackend(ROOT / "examples" / "flow.json")
        self.flow = Workflow(self.backend, self.temp.name)
        self.server = make_server(self.flow, ("127.0.0.1", 0))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)
        self.temp.cleanup()

    def request(self, path, body=None, headers=None):
        request = Request(self.base + path, data=None if body is None else json.dumps(body).encode(),
            headers=headers or ({"Content-Type": "application/json"} if body is not None else {}))
        return build_opener(ProxyHandler({})).open(request, timeout=5)

    def test_browser_api_to_actual_reranking_and_log_download(self):
        with self.request("/") as response:
            self.assertEqual(response.status, 200)
            self.assertIn(b"IntentGraph", response.read())
        with self.request("/api/search", {"text": self.backend.examples[0]["text"]}) as response:
            started = json.load(response)
        with self.request("/api/choice", {"run_id": started["run_id"], "action": "select", "option_id": "latency"}) as response:
            result = json.load(response)
        self.assertEqual(result["final_order"][0], "synthetic:p2")
        with self.request("/api/log/" + result["run_id"]) as response:
            self.assertIn("attachment", response.headers["Content-Disposition"])
            self.assertEqual(json.load(response), result)

    def test_insight_previews_every_option_without_touching_the_run(self):
        with self.request("/api/search", {"text": self.backend.examples[0]["text"]}) as response:
            started = json.load(response)
        with self.request("/api/insight/" + started["run_id"]) as response:
            insight = json.load(response)
        self.assertEqual(set(insight["previews"]), {"storage", "latency"})
        self.assertEqual(insight["previews"]["latency"][0], "synthetic:p2")
        self.assertEqual(insight["previews"]["storage"][0], "synthetic:p1")
        self.assertIn("graph", insight)
        self.assertGreater(insight["threshold"], 0)
        self.assertEqual(self.flow.get(started["run_id"])["status"], "awaiting_choice")
        with self.assertRaises(HTTPError) as error:
            self.request("/api/insight/missing")
        self.assertEqual(error.exception.code, 409)

    def test_stale_requests_hidden_fields_and_cross_origin_are_rejected(self):
        for path, body, headers, status in (
            ("/api/choice", {"run_id": "old", "action": "skip"}, None, 409),
            ("/api/search", {"text": "example", "full_goal": "hidden"}, None, 400),
            ("/api/search", {"text": "example"}, {"Content-Type": "application/json", "Origin": "https://other.example"}, 403),
        ):
            with self.subTest(status=status), self.assertRaises(HTTPError) as raised:
                self.request(path, body, headers)
            self.assertEqual(raised.exception.code, status)


if __name__ == "__main__":
    unittest.main()
