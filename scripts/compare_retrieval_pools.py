"""Development-only reference coverage diagnostics; never creates relevance labels."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from intentgraph.task_prep import load_frozen_pool


def compare(old, old_manifest, new, new_manifest, tasks, pilot):
    for key in ("queries_sha256", "corpus_sha256", "query_ids", "limit"):
        if old_manifest[key] != new_manifest[key]:
            raise ValueError(f"Incompatible comparison input: {key}")
    if [p["query"] for p in old] != [p["query"] for p in new]:
        raise ValueError("Queries or query order changed")
    task_map = {t["query_id"]: t for t in tasks}
    ids = old_manifest["query_ids"]
    if len(task_map) != len(tasks) or set(task_map) != set(ids):
        raise ValueError("Private tasks do not match the complete query list")
    rows = []
    for before, after in zip(old, new):
        qid = before["query"]["query_id"]
        reference_ids = set(task_map[qid]["reference_paper_ids"])
        old_ids = [c["paper"]["paper_id"] for c in before["candidates"]]
        new_ids = [c["paper"]["paper_id"] for c in after["candidates"]]
        rows.append({
            "query": before["query"], "group_id": task_map[qid]["group_id"],
            "old_reference_hits": sorted(reference_ids.intersection(old_ids)),
            "new_reference_hits": sorted(reference_ids.intersection(new_ids)),
            "old_top_title": before["candidates"][0]["paper"]["title"] if old_ids else None,
            "new_top_title": after["candidates"][0]["paper"]["title"] if new_ids else None,
            "shared_candidates": len(set(old_ids).intersection(new_ids)),
            "previously_labeled_samples": [
                {"sample_id": p["sample_id"], "paper_id": p["paper"]["paper_id"],
                 "human_grade": p["grade"],
                 "old_rank_in_pool": old_ids.index(p["paper"]["paper_id"]) + 1 if p["paper"]["paper_id"] in old_ids else None,
                 "new_rank_in_pool": new_ids.index(p["paper"]["paper_id"]) + 1 if p["paper"]["paper_id"] in new_ids else None}
                for p in pilot if p["query_id"] == qid
            ],
        })
    return {
        "status": "complete", "scope": "development_reference_coverage_only",
        "query_count": len(rows), "topic_groups": len({t["group_id"] for t in tasks}),
        "old_hit_tasks": sum(bool(x["old_reference_hits"]) for x in rows),
        "new_hit_tasks": sum(bool(x["new_reference_hits"]) for x in rows),
        "rows": rows,
        "limitations": ["These ten queries form only five topic groups, all used for development.",
                        "Reference lists are incomplete relevance judgments; unlisted papers are not negatives.",
                        "Old human labels cover ten sampled pairs, not the new pools; no nDCG or precision is computed.",
                        "Preprocessing was designed after viewing these development queries and human feedback.",
                        "No new human or AI relevance labels were assigned."],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--old", type=Path, required=True)
    parser.add_argument("--new", type=Path, required=True)
    parser.add_argument("--tasks", type=Path, required=True)
    parser.add_argument("--pilot", type=Path)
    args = parser.parse_args()
    old, old_manifest = load_frozen_pool(args.old)
    new, new_manifest = load_frozen_pool(args.new)
    tasks = [json.loads(line) for line in args.tasks.read_text(encoding="utf-8").splitlines()]
    pilot = [json.loads(line) for line in args.pilot.read_text(encoding="utf-8").splitlines()] if args.pilot else []
    result = compare(old, old_manifest, new, new_manifest, tasks, pilot)
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    result.update(old_directory=str(args.old), new_directory=str(args.new),
                  old_pools_sha256=old_manifest["pools_sha256"], new_pools_sha256=new_manifest["pools_sha256"],
                  tasks_sha256=sha(args.tasks), pilot_sha256=sha(args.pilot) if args.pilot else None,
                  code_sha256=sha(Path(__file__)))
    output = ROOT / "results/retrieval_comparison" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output.mkdir(parents=True, exist_ok=False)
    (output / "comparison.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Reference-hit tasks @{old_manifest['limit']}: {result['old_hit_tasks']} -> {result['new_hit_tasks']} / {result['query_count']} (development only)")
    for row in result["rows"]:
        print(row["query"]["query_id"], len(row["old_reference_hits"]), "->", len(row["new_reference_hits"]), ":", row["new_top_title"])
    print(f"Output: {output}")


if __name__ == "__main__":
    main()
