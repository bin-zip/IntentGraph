"""Create a new A3 task version from human review, preserving the old version."""

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from intentgraph.task_prep import apply_task_reviews, load_queries
from download_litsearch_corpus import sha256


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--revisions", type=Path, required=True)
    args = parser.parse_args()
    if not all(name.replace("_", "").isalnum() for name in (args.parent, args.name)):
        parser.error("Version names must contain only letters, digits or underscores")
    old_private = ROOT / "data/evaluation" / args.parent
    old_public = ROOT / "data/queries" / args.parent / "queries.jsonl"
    tasks = [json.loads(line) for line in (old_private / "tasks.jsonl").read_text(encoding="utf-8").splitlines()]
    queries, parent_query_hash = load_queries(old_public)
    reviews = [json.loads(line) for line in args.review.read_text(encoding="utf-8").splitlines()]
    revisions = json.loads(args.revisions.read_text(encoding="utf-8"))
    new_tasks, new_queries = apply_task_reviews(tasks, queries, reviews, revisions)
    private, public = ROOT / "data/evaluation" / args.name, ROOT / "data/queries" / args.name
    if private.exists() or public.exists():
        raise FileExistsError("Version exists; never overwrite a previous task version")
    private.mkdir(parents=True)
    public.mkdir(parents=True)
    for path, rows in ((private / "tasks.jsonl", new_tasks), (public / "queries.jsonl", new_queries)):
        path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")
    (private / "splits.json").write_bytes((old_private / "splits.json").read_bytes())
    audit = json.loads((old_private / "source_audit.json").read_text(encoding="utf-8"))
    audit.update(task_version=args.name, parent_version=args.parent,
                 parent_public_queries_sha256=parent_query_hash,
                 parent_private_tasks_sha256=sha256(old_private / "tasks.jsonl"),
                 human_review_sha256=sha256(args.review), revisions_sha256=sha256(args.revisions),
                 public_queries_sha256=sha256(public / "queries.jsonl"),
                 private_tasks_sha256=sha256(private / "tasks.jsonl"),
                 changed_query_ids=[c["query_id"] for c in revisions],
                 human_review_counts=dict(Counter(t["human_review"]["status"] for t in new_tasks)))
    (private / "source_audit.json").write_text(json.dumps(audit, indent=2) + "\n", encoding="utf-8")
    print(f"Created {args.name}: {audit['human_review_counts']}; changed {audit['changed_query_ids']}")


if __name__ == "__main__":
    main()
