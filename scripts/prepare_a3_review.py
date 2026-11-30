"""Prepare private human-review worksheets; never invent relevance grades."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from intentgraph.task_prep import load_frozen_pool, validate_splits


def make_review_rows(tasks, pools):
    validate_splits(tasks)
    task_map = {t["query_id"]: t for t in tasks}
    pool_ids = [p["query"]["query_id"] for p in pools]
    if len(pool_ids) != len(set(pool_ids)) or set(pool_ids) != set(task_map):
        raise ValueError("Tasks and pools must have the same unique IDs")
    rows = []
    for pool in pools:
        q = pool["query"]
        task = task_map[q["query_id"]]
        seen = set()
        for candidate in pool["candidates"]:
            paper = candidate["paper"]
            if paper["paper_id"] in seen:
                raise ValueError("Duplicate paper in candidate pool")
            seen.add(paper["paper_id"])
            rows.append({"query_id": q["query_id"], "public_query": q["text"],
                         "full_goal": task["full_goal"], "paper": paper,
                         "grade": None, "reason": "", "status": "unreviewed",
                         "cross_grade": None, "cross_reason": ""})
    # Balance approximate reading load, not rankings or relevance.
    weight = lambda row: len((row["public_query"] + " " + row["full_goal"] + " " + row["paper"]["title"] + " " + row["paper"]["abstract"]).split())
    stable = lambda row: hashlib.sha256((row["query_id"] + ":" + row["paper"]["paper_id"]).encode()).hexdigest()
    load = {name: 0 for name in "ABC"}
    cross = {"A": "B", "B": "C", "C": "A"}
    for row in sorted(rows, key=lambda row: (-weight(row), stable(row))):
        owner = min(load, key=lambda name: (load[name], name))
        row["primary_reviewer"] = owner
        row["cross_reviewer"] = cross[owner]
        load[owner] += weight(row)
    return sorted(rows, key=stable), load


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tasks", type=Path, required=True)
    parser.add_argument("--pools", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    tasks = [json.loads(line) for line in args.tasks.read_text(encoding="utf-8").splitlines()]
    pools, manifest = load_frozen_pool(args.pools)
    rows, load = make_review_rows(tasks, pools)
    args.output.mkdir(parents=True, exist_ok=False)
    for owner in "ABC":
        path = args.output / f"review_{owner}.jsonl"
        path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows if row["primary_reviewer"] == owner), encoding="utf-8")
    task_reviews = [{"query_id": t["query_id"], "full_goal": t["full_goal"], "variant": t["variant"],
                     "public_query": p["query"]["text"],
                     "approved": {"approved": True, "rejected": False}.get(t["human_review"]["status"]),
                     "user_type": t["user_type"], "expected_action": t["expected_action"], "answer_rule": t["answer_rule"],
                     "reviewer": t["human_review"]["reviewer"], "notes": t["human_review"]["notes"]}
                    for t in tasks for p in pools if t["query_id"] == p["query"]["query_id"]]
    (args.output / "task_review.jsonl").write_text("".join(json.dumps(t, ensure_ascii=False) + "\n" for t in task_reviews), encoding="utf-8")
    report = {"status": "unlabeled_draft", "tasks": len(tasks), "query_paper_pairs": len(rows),
              "estimated_reading_words": load,
              "primary_counts": {owner: sum(row["primary_reviewer"] == owner for row in rows) for owner in "ABC"},
              "pools_sha256": manifest["pools_sha256"],
              "tasks_sha256": hashlib.sha256(args.tasks.read_bytes()).hexdigest(),
              "reference_hits": {t["query_id"]: sorted(set(t["reference_paper_ids"]) & {c["paper"]["paper_id"] for p in pools if p["query"]["query_id"] == t["query_id"] for c in p["candidates"]}) for t in tasks},
              "note": "Reference hits are diagnostic only. No grades, user types or answer rules have been assigned."}
    (args.output / "manifest.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Prepared {len(rows)} unlabeled pairs; primary counts: {report['primary_counts']}")
    print(f"Estimated reading words: {load}; output: {args.output}")


if __name__ == "__main__":
    main()
