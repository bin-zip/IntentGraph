"""A2：搜索明确指定的本地论文文件并保存可追溯候选。"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from intentgraph.retrieval import PROFILES, configure_retrieval, retrieve


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", help="English search terms")
    parser.add_argument("--papers", type=Path, required=True, help="Explicit papers.jsonl path")
    parser.add_argument("--query-id", default="manual")
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--profile", choices=PROFILES, default="bm25-v1")
    args = parser.parse_args()
    query = {"query_id": args.query_id, "text": args.query}
    start = time.perf_counter()
    index = configure_retrieval(args.papers, profile=args.profile)
    indexed = time.perf_counter()
    candidates = retrieve(query, args.limit)
    finished = time.perf_counter()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = ROOT / "results" / "baseline_retrieval" / stamp
    output.mkdir(parents=True, exist_ok=False)
    candidate_file = output / "candidates.jsonl"
    with candidate_file.open("w", encoding="utf-8", newline="\n") as stream:
        for candidate in candidates:
            stream.write(json.dumps(candidate, ensure_ascii=False, allow_nan=False) + "\n")
    code_files = ["src/intentgraph/retrieval.py", "src/intentgraph/text_processing.py", "src/intentgraph/contracts.py", "scripts/search_papers.py"]
    record = {
        "schema_version": "0.1", "stage": "retrieval_only", "run_id": stamp,
        "status": "success" if candidates else "empty", "method": "bm25",
        "query": query, "limit": args.limit, "config": index.config,
        "corpus_path": str(args.papers.resolve()), "corpus_size": len(index.papers),
        "corpus_sha256": index.corpus_sha256,
        "code_sha256": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in code_files},
        "candidate_ids": [c["paper"]["paper_id"] for c in candidates],
        "initial_order": [c["paper"]["paper_id"] for c in candidates],
        "candidates_sha256": hashlib.sha256(candidate_file.read_bytes()).hexdigest(),
        "timings_ms": {"index": (indexed - start) * 1000, "retrieve": (finished - indexed) * 1000},
        "note": "Lexical retrieval only; no relevance labels or quality improvement claim.",
    }
    (output / "run.json").write_text(json.dumps(record, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"Corpus: {len(index.papers)} papers; returned: {len(candidates)}; status: {record['status']}")
    for candidate in candidates:
        print(f"{candidate['initial_rank']}. [{candidate['retrieval_score']:.4f}] {candidate['paper']['title']}")
    print(f"Output: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
