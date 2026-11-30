"""Acemap normalization, explicit failures, and source isolation without network access."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit
import json
import sys
import threading
import unittest
from urllib.request import Request, build_opener, ProxyHandler

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]
from app.acemap import AcemapBackend
from app.backends import FixtureBackend
from app.server import make_server
from app.workflow import Workflow, StateError


ROWS = [
    {"id": "one", "title": "Model compression with pruning", "abstract": None, "doi": "10.1234/pruning"},
    {"id": "two", "title": "Model compression with distillation", "abstract": "We study knowledge distillation.",
     "primary_location": {"landing_page_url": "https://example.org/paper"}},
]


def response(rows):
    return BytesIO(json.dumps({"results": rows}).encode())


class AcemapTests(unittest.TestCase):
    def test_api_order_missing_abstract_links_and_duplicate_ids_dois(self):
        backend = AcemapBackend()
        rows = ROWS + [ROWS[0], dict(ROWS[0], id="same-doi")]
        with patch("app.acemap.urlopen", return_value=response(rows)) as opened:
            candidates = backend.retrieve(backend.query("model compression & pruning"))
        self.assertEqual([c["paper"]["paper_id"] for c in candidates], ["acemap:one", "acemap:two"])
        self.assertEqual([c["initial_rank"] for c in candidates], [1, 2])
        self.assertEqual(candidates[0]["paper"]["abstract"], "")
        self.assertEqual(candidates[0]["paper"]["source"], "https://doi.org/10.1234/pruning")
        self.assertEqual(candidates[1]["paper"]["source"], "https://example.org/paper")
        self.assertTrue(all(c["retrieval_score"] == 0 for c in candidates))
        request = opened.call_args.args[0]
        self.assertEqual(parse_qs(urlsplit(request.full_url).query)["keyword"], ["model compression & pruning"])
        self.assertEqual(opened.call_args.kwargs["timeout"], 15)

    def test_empty_results_are_valid_but_malformed_responses_are_not(self):
        backend = AcemapBackend()
        query = backend.query("example")
        with patch("app.acemap.urlopen", return_value=response([])):
            self.assertEqual(backend.retrieve(query), [])
        for payload in [b"not json", b'{}', b'{"results":{}}', b'{"results":[{"title":"no id"}]}']:
            with self.subTest(payload=payload), patch("app.acemap.urlopen", return_value=BytesIO(payload)):
                with self.assertRaises(ValueError): backend.retrieve(query)

    def test_http_timeout_and_connection_errors_are_explicit(self):
        backend = AcemapBackend()
        for error in [TimeoutError(), URLError("offline"), HTTPError("https://example.org", 429, "limited", {}, None)]:
            with self.subTest(error=type(error)), patch("app.acemap.urlopen", side_effect=error):
                with self.assertRaisesRegex(ValueError, "Acemap"):
                    backend.retrieve(backend.query("example"))

    def test_unsafe_link_is_not_exposed(self):
        with patch("app.acemap.urlopen", return_value=response([dict(ROWS[1], primary_location={"landing_page_url": "javascript:alert(1)"})])):
            paper = AcemapBackend().retrieve({"query_id": "q", "text": "example"})[0]["paper"]
        self.assertEqual(paper["source"], "Acemap")

    def test_source_switch_cancels_old_choice_preserves_snapshot_and_cannot_export(self):
        with TemporaryDirectory() as directory:
            local = FixtureBackend(ROOT / "examples/flow.json")
            flow = Workflow(local, directory, online_backend=AcemapBackend())
            previous = flow.begin(local.examples[0]["text"])
            with patch("app.acemap.urlopen", return_value=response(ROWS)):
                online = flow.begin("model compression", "no_ask_rerank", previous["run_id"], source="acemap")
            self.assertEqual(online["status"], "success")
            self.assertEqual(flow.get(previous["run_id"])["status"], "cancelled")
            self.assertEqual(online["data_mode"], "acemap")
            self.assertFalse(online["synthetic"])
            self.assertEqual(online["retrieval_profile"], "acemap-api-order-v1")
            self.assertEqual(online["retrieval_metadata"]["missing_abstracts"], 1)
            self.assertTrue(online["dataset_version"].startswith("acemap-snapshot-"))
            self.assertEqual(set(online["final_order"]), set(online["initial_order"]))
            self.assertNotEqual(online["config_version"], previous["config_version"])
            with self.assertRaises(StateError): flow.export_evaluation(online["run_id"])
            with self.assertRaises(StateError): flow.choose(previous["run_id"], "select", "latency")
            local_again = flow.begin(local.examples[0]["text"], "no_ask", source="synthetic")
            self.assertTrue(local_again["synthetic"])
            self.assertTrue(all(pid.startswith("synthetic:") for pid in local_again["initial_order"]))

    def test_network_failure_never_falls_back_silently(self):
        with TemporaryDirectory() as directory:
            flow = Workflow(FixtureBackend(ROOT / "examples/flow.json"), directory, online_backend=AcemapBackend())
            with patch("app.acemap.urlopen", side_effect=TimeoutError()):
                run = flow.begin("model compression", source="acemap")
            self.assertEqual(run["status"], "error")
            self.assertEqual(run["candidates"], [])
            self.assertEqual(run["data_mode"], "acemap")
            self.assertIn("Acemap", run["error"]["message"])
            with self.assertRaises(ValueError): flow.begin("test", source="unknown")

    def test_http_source_selection_and_configuration(self):
        with TemporaryDirectory() as directory:
            flow = Workflow(FixtureBackend(ROOT / "examples/flow.json"), directory, online_backend=AcemapBackend())
            server = make_server(flow, ("127.0.0.1", 0))
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            base = f"http://127.0.0.1:{server.server_address[1]}"
            opener = build_opener(ProxyHandler({}))
            try:
                with opener.open(base + "/api/config") as reply:
                    self.assertEqual([s["id"] for s in json.load(reply)["sources"]], ["synthetic", "acemap"])
                request = Request(base + "/api/search", data=json.dumps({"text": "pruning", "method": "no_ask", "source": "acemap"}).encode(), headers={"Content-Type": "application/json"})
                with patch("app.acemap.urlopen", return_value=response(ROWS)), opener.open(request) as reply:
                    run = json.load(reply)
                self.assertEqual(run["data_mode"], "acemap")
                self.assertEqual(run["initial_order"], ["acemap:one", "acemap:two"])
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=3)


if __name__ == "__main__":
    unittest.main()
