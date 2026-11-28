"""Score fixed-pool runs; incomplete judgments remain explicitly unscored."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from intentgraph.evaluation import evaluate
from intentgraph.task_prep import load_frozen_pool


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pool", type=Path, required=True)
    parser.add_argument("--labels", type=Path, nargs="+", required=True)
    parser.add_argument("--runs", type=Path, help="JSON envelope; omit to evaluate initial-order no_ask")
    parser.add_argument("--k", type=int, default=10)
    args = parser.parse_args()
    pools, manifest = load_frozen_pool(args.pool)
    labels = [json.loads(line) for path in args.labels
              for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if args.runs:
        envelope = json.loads(args.runs.read_text(encoding="utf-8"))
        if envelope["pools_sha256"] != manifest["pools_sha256"]:
            raise ValueError("Run file belongs to a different fixed pool")
        method, runs = envelope["method"], envelope["records"]
        if not isinstance(method, str) or not method.strip():
            raise ValueError("Run method must be nonempty")
    else:
        method = "no_ask"
        runs = [{"query_id": p["query"]["query_id"],
                 "status": "success" if p["candidates"] else "empty", "asked": False,
                 "final_order": [c["paper"]["paper_id"] for c in p["candidates"]]} for p in pools]
    report = evaluate(pools, labels, runs, args.k)
    sha = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    report.update(method=method, pool_stage=manifest.get("stage"),
                  pools_sha256=manifest["pools_sha256"],
                  labels_sha256={str(p): sha(p) for p in args.labels},
                  runs_sha256=sha(args.runs) if args.runs else None,
                  code_sha256={name: sha(ROOT / name) for name in
                               ("src/intentgraph/evaluation.py", "scripts/score_fixed_pool.py")},
                  notice="Input human grades are not automatically adjudicated. Missing labels are never zero. Compare methods only on identical scored_query_ids.")
    output = ROOT / "results/evaluation_scores" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output.mkdir(parents=True, exist_ok=False)
    (output / "metrics.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"Method: {method}; scored: {report['scored_queries']}/{report['total_queries']}")
    print(f"Missing label pairs: {report['missing_label_pairs']}; errors: {report['error_runs']}; missing runs: {report['missing_runs']}")
    print(f"Mean {report['metric']}: {report['mean_final_ndcg']}")
    print(f"Output: {output}")


if __name__ == "__main__":
    main()
