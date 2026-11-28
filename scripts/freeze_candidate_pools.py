"""Freeze candidates from public queries and corpus only; never read evaluation data."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from intentgraph.retrieval import PROFILES, configure_retrieval
from intentgraph.task_prep import load_queries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queries", type=Path, required=True)
    parser.add_argument("--papers", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=30)
    parser.add_argument("--profile", choices=PROFILES, default="bm25-v1")
    args = parser.parse_args()
    if args.limit < 1:
        parser.error("limit must be positive")
    if args.output.exists():
        raise FileExistsError("Pool version exists; write a new version instead")
    queries, query_hash = load_queries(args.queries)
    index = configure_retrieval(args.papers, profile=args.profile)
    pools = [{"query": query, "candidates": index.retrieve(query, args.limit)} for query in queries]
    args.output.mkdir(parents=True, exist_ok=False)
    path = args.output / "pools.jsonl"
    path.write_text("".join(json.dumps(pool, ensure_ascii=False, allow_nan=False) + "\n" for pool in pools), encoding="utf-8")
    code = ["src/intentgraph/retrieval.py", "src/intentgraph/text_processing.py", "src/intentgraph/task_prep.py", "scripts/freeze_candidate_pools.py"]
    manifest = {
        "status": "complete", "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "stage": "development_candidate_pool", "query_ids": [q["query_id"] for q in queries],
        "queries_sha256": query_hash, "corpus_sha256": index.corpus_sha256,
        "corpus_size": len(index.papers), "limit": args.limit, "config": index.config,
        "pools_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "code_sha256": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in code},
        "counts": {p["query"]["query_id"]: len(p["candidates"]) for p in pools},
    }
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Frozen {len(pools)} pools; candidates: {sum(manifest['counts'].values())}")
    print(f"Output: {args.output}")


if __name__ == "__main__":
    main()
