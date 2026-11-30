"""A1 数据完整性测试，只用虚构数据，不调用网络。"""

from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from intentgraph.data_prep import normalize_rows, validate_page

SPEC = importlib.util.spec_from_file_location("prepare_litsearch", ROOT / "scripts/prepare_litsearch.py")
SCRIPT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SCRIPT)
REVISION = "a" * 40


def entry(index=0, paper_id=1):
    return {"row_idx": index, "truncated_cells": [], "row": {
        "corpusid": paper_id, "title": "  Synthetic title  ",
        "abstract": "Synthetic text &gt; value.\n", "citations": [2, 9, 2],
        "full_paper": "Unused synthetic full text",
    }}


def page():
    return {"partial": False, "num_rows_total": 2, "rows": [entry(0, 1), entry(1, 2)],
            "features": [{"name": key} for key in entry()["row"]]}


class DataPrepTests(unittest.TestCase):
    def test_preserves_text_and_keeps_only_paper_contract(self):
        papers, refs, quality = normalize_rows(page()["rows"], REVISION)
        self.assertEqual(set(papers[0]), {"paper_id", "title", "abstract", "source"})
        self.assertEqual(papers[0]["title"], "  Synthetic title  ")
        self.assertEqual(papers[0]["abstract"], "Synthetic text &gt; value.\n")
        self.assertEqual(refs[0]["cited_paper_ids"], ["litsearch:2", "litsearch:9"])
        self.assertEqual(quality["citation_edges_within_sample"], 2)
        self.assertEqual(quality["citation_edges_outside_sample"], 2)

    def test_null_text_is_missing_not_generated(self):
        item = entry()
        item["row"].update(title=None, abstract=None, citations=None)
        papers, refs, quality = normalize_rows([item], REVISION)
        self.assertEqual(papers[0]["abstract"], "")
        self.assertEqual(quality["blank_titles_in_unique_papers"], 1)
        self.assertEqual(refs[0]["cited_paper_ids"], [])

    def test_duplicate_is_audited_but_conflict_rejected(self):
        first, second = entry(), entry(1)
        papers, _, quality = normalize_rows([first, second], REVISION)
        self.assertEqual(len(papers), 1)
        self.assertEqual(quality["identical_duplicate_rows_removed"], 1)
        second["row"]["abstract"] = "Different content"
        with self.assertRaises(ValueError):
            normalize_rows([first, second], REVISION)

    def test_invalid_id_missing_field_and_truncation_rejected(self):
        cases = []
        invalid = entry(); invalid["row"]["corpusid"] = True; cases.append(invalid)
        missing = entry(); del missing["row"]["abstract"]; cases.append(missing)
        truncated = entry(); truncated["truncated_cells"] = ["abstract"]; cases.append(truncated)
        for item in cases:
            with self.subTest(item=item), self.assertRaises(ValueError):
                normalize_rows([item], REVISION)
        unused = entry(); unused["truncated_cells"] = ["full_paper"]
        self.assertEqual(len(normalize_rows([unused], REVISION)[0]), 1)

    def test_page_version_completeness_and_indices(self):
        self.assertEqual(validate_page(page(), REVISION, REVISION, 0, 20), 2)
        for response_revision in (None, "b" * 40):
            with self.assertRaises(ValueError):
                validate_page(page(), response_revision, REVISION, 0, 20)
        bad_pages = []
        partial = page(); partial["partial"] = True; bad_pages.append(partial)
        gap = page(); gap["rows"].pop(); bad_pages.append(gap)
        for value in bad_pages:
            with self.assertRaises(ValueError):
                validate_page(value, REVISION, REVISION, 0, 20)
        with self.assertRaises(ValueError):
            validate_page(page(), REVISION, REVISION, 0, 20, total_rows=3)

    def test_prepare_manifest_and_no_query_download(self):
        def fake_fetch(url, path):
            if "/api/datasets/" in url:
                value, revision = {"sha": REVISION}, None
            else:
                self.assertIn("config=corpus_clean", url)
                value, revision = deepcopy(page()), REVISION
            path.write_text(json.dumps(value), encoding="utf-8")
            return value, revision

        with tempfile.TemporaryDirectory() as directory, patch.object(SCRIPT, "fetch_json", side_effect=fake_fetch):
            output = Path(directory)
            summary = SCRIPT.prepare(output, 2)
            self.assertEqual(summary["status"], "complete")
            self.assertEqual(summary["quality"]["unique_papers"], 2)
            self.assertIn("papers.jsonl", summary["sha256"])
            self.assertIn("raw/rows_000000.json", summary["sha256"])
            self.assertEqual(len(summary["requests"]), 2)

    def test_download_only_then_offline_replay_and_tamper_detection(self):
        def fake_fetch(url, path):
            value, revision = ({"sha": REVISION}, None) if "/api/datasets/" in url else (page(), REVISION)
            path.write_text(json.dumps(value), encoding="utf-8")
            return value, revision

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            snapshot = root / "snapshot"
            snapshot.mkdir()
            with patch.object(SCRIPT, "fetch_json", side_effect=fake_fetch), patch.object(
                SCRIPT, "normalize_rows", side_effect=AssertionError("Download must not normalize")
            ):
                SCRIPT.download_snapshot(snapshot, 2)
            self.assertFalse((snapshot / "papers.jsonl").exists())
            output = root / "processed"
            output.mkdir()
            with patch.object(SCRIPT, "fetch_json", side_effect=AssertionError("Offline mode must not access network")):
                summary = SCRIPT.prepare(output, 100, snapshot)
            self.assertEqual(summary["requested_rows"], 2)
            self.assertEqual(summary["acquisition_mode"], "offline_snapshot")
            self.assertEqual(summary["quality"]["unique_papers"], 2)
            self.assertIn("snapshot_manifest_sha256", summary)
            (snapshot / "raw/rows_000000.json").write_text("{}", encoding="utf-8")
            bad = root / "bad"
            bad.mkdir()
            with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                SCRIPT.prepare(bad, 2, snapshot)
            self.assertFalse((bad / "summary.json").exists())

    def test_snapshot_path_cannot_escape_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = {"status": "download_complete", "dataset": SCRIPT.DATASET, "requested_rows": 1,
                        "requests": [{"url": "test", "raw_file": "../outside.json"}], "sha256": {}}
            (root / "snapshot.json").write_text(json.dumps(manifest), encoding="utf-8")
            read, _, _ = SCRIPT.snapshot_reader(root)
            with self.assertRaisesRegex(ValueError, "escapes"):
                read("test", root / "copy.json")


if __name__ == "__main__":
    unittest.main()
