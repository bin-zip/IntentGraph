import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

import pyarrow as pa
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from prepare_litsearch_corpus import prepare, corpus_entries, REVISION, DATASET
from intentgraph.data_prep import normalize_rows


class FullCorpusTests(unittest.TestCase):
    def fixture(self, root):
        raw = root / "raw"
        raw.mkdir()
        files, tree = [], []
        for number, rows in enumerate([
            [{"corpusid": 1, "title": "  Graph", "abstract": "", "citations": [2], "full_paper": "unused"}],
            [{"corpusid": 2, "title": "Learning", "abstract": "text", "citations": [3], "full_paper": "unused"}],
        ]):
            name = f"full-{number:05d}-of-00002.parquet"
            path = raw / name
            pq.write_table(pa.Table.from_pylist(rows), path)
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            files.append({"file": name, "size": path.stat().st_size, "sha256": digest})
            tree.append({"path": "corpus_clean/" + name, "size": path.stat().st_size, "lfs": {"oid": digest}})
        tree_raw = json.dumps(tree).encode()
        (raw / "tree.json").write_bytes(tree_raw)
        manifest = {"status": "complete", "dataset": DATASET, "revision": REVISION, "config": "corpus_clean",
                    "expected_rows": 2, "files": files, "tree_sha256": hashlib.sha256(tree_raw).hexdigest()}
        (raw / "manifest.json").write_text(json.dumps(manifest))
        return raw, manifest

    def test_multiple_shards_projection_and_quality(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            raw, manifest = self.fixture(root)
            entries = list(corpus_entries(raw, manifest))
            self.assertEqual([e["row_idx"] for e in entries], [0, 1])
            self.assertNotIn("full_paper", entries[0]["row"])
            out = root / "out"
            out.mkdir()
            summary = prepare(raw, out)
            self.assertEqual(summary["quality"]["input_rows"], 2)
            self.assertEqual(summary["quality"]["citation_edges_within_sample"], 1)
            papers = [json.loads(line) for line in (out / "papers.jsonl").read_text().splitlines()]
            self.assertEqual(papers[0]["title"], "  Graph")
            self.assertEqual(papers[0]["abstract"], "")

    def test_tampered_shard_never_completes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            raw, manifest = self.fixture(root)
            with (raw / manifest["files"][0]["file"]).open("ab") as stream:
                stream.write(b"tampered")
            out = root / "out"
            out.mkdir()
            with self.assertRaises(ValueError):
                prepare(raw, out)
            self.assertFalse((out / "summary.json").exists())

    def test_row_count_mismatch_and_manifest_disagreement(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            raw, manifest = self.fixture(root)
            out = root / "out"
            out.mkdir()
            manifest["expected_rows"] = 3
            (raw / "manifest.json").write_text(json.dumps(manifest))
            with self.assertRaises(ValueError):
                prepare(raw, out)
            manifest["expected_rows"] = 2
            manifest["files"].pop()
            (raw / "manifest.json").write_text(json.dumps(manifest))
            with self.assertRaises(ValueError):
                prepare(raw, out)
            self.assertFalse((out / "summary.json").exists())

    def test_generator_duplicate_detection_and_empty_input(self):
        row = {"row_idx": 0, "row": {"corpusid": 1, "title": "a", "abstract": "", "citations": []}}
        papers, _, quality = normalize_rows(iter([row, row]), REVISION)
        self.assertEqual(len(papers), 1)
        self.assertEqual(quality["input_rows"], 2)
        self.assertEqual(quality["identical_duplicate_rows_removed"], 1)
        self.assertEqual(normalize_rows(iter([]), REVISION)[2]["input_rows"], 0)


if __name__ == "__main__":
    unittest.main()
