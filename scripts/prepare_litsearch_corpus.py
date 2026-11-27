"""Normalize verified full-corpus Parquet shards without reading full_paper."""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import sys

import pyarrow
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from intentgraph.data_prep import DATASET, USED_FIELDS, normalize_rows
from download_litsearch_corpus import REVISION, sha256


def corpus_entries(raw_dir, manifest):
    offset = 0
    seen = set()
    for item in manifest["files"]:
        name = item["file"]
        if Path(name).name != name or not name.endswith(".parquet") or name in seen:
            raise ValueError("Invalid or repeated shard filename")
        seen.add(name)
        path = raw_dir / name
        if path.stat().st_size != item["size"] or sha256(path) != item["sha256"]:
            raise ValueError(f"Raw shard verification failed: {name}")
        parquet = pq.ParquetFile(path)
        if not USED_FIELDS.issubset(parquet.schema_arrow.names):
            raise ValueError(f"Missing required columns: {name}")
        for batch in parquet.iter_batches(batch_size=1024, columns=sorted(USED_FIELDS)):
            for row in batch.to_pylist():
                yield {"row_idx": offset, "row": row}
                offset += 1
        print(f"Read {offset:,} rows; finished {name}", flush=True)


def prepare(raw_dir, output):
    manifest_path = raw_dir / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if (manifest["status"] != "complete" or manifest["dataset"] != DATASET
            or manifest["revision"] != REVISION or manifest["config"] != "corpus_clean"):
        raise ValueError("Incomplete or unexpected corpus manifest")
    if sha256(raw_dir / "tree.json") != manifest["tree_sha256"]:
        raise ValueError("Source tree checksum mismatch")
    tree = json.loads((raw_dir / "tree.json").read_text(encoding="utf-8"))
    expected_files = [{"file": Path(item["path"]).name, "size": item["size"], "sha256": item["lfs"]["oid"]}
                      for item in sorted(tree, key=lambda item: item["path"])]
    if manifest["files"] != expected_files:
        raise ValueError("Manifest disagrees with saved source tree")
    papers, citations, quality = normalize_rows(corpus_entries(raw_dir, manifest), REVISION)
    if quality["input_rows"] != manifest["expected_rows"]:
        raise ValueError("Corpus row count differs from expected total")
    for name, values in (("papers.jsonl", papers), ("citations.jsonl", citations)):
        with (output / name).open("w", encoding="utf-8", newline="\n") as stream:
            for value in values:
                stream.write(json.dumps(value, ensure_ascii=False) + "\n")
    code_files = ["src/intentgraph/data_prep.py", "scripts/prepare_litsearch_corpus.py", "scripts/download_litsearch_corpus.py"]
    summary = {
        "status": "complete", "dataset": DATASET, "revision": REVISION,
        "config": "corpus_clean", "split": "full", "selection": "all pinned corpus_clean shards",
        "processed_at_utc": datetime.now(timezone.utc).isoformat(),
        "python_version": platform.python_version(), "pyarrow_version": pyarrow.__version__,
        "download_platform": manifest.get("download_platform"), "processing_platform": platform.system(),
        "raw_directory": str(raw_dir.resolve()), "raw_manifest_sha256": sha256(manifest_path),
        "source_files": manifest["files"], "quality": quality,
        "sha256": {name: sha256(output / name) for name in ("papers.jsonl", "citations.jsonl")},
        "code_sha256": {name: sha256(ROOT / name) for name in code_files},
        "limitations": ["No query gold IDs or relevance labels loaded.",
                        "Full corpus ingestion does not establish retrieval quality.",
                        "full_paper exists in raw files but is not read or indexed."],
    }
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=ROOT / "data/raw/litsearch_corpus" / REVISION)
    args = parser.parse_args()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = ROOT / "data/processed/litsearch_corpus" / stamp
    output.mkdir(parents=True, exist_ok=False)
    print(f"Output: {output}", flush=True)
    try:
        summary = prepare(args.raw_dir, output)
    except Exception as error:
        (output / "failure.json").write_text(json.dumps({"status": "failed", "error_type": type(error).__name__}) + "\n")
        print(f"FAILED: {type(error).__name__}; no complete summary generated.", file=sys.stderr)
        return 1
    print("COMPLETE:", json.dumps(summary["quality"]), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
