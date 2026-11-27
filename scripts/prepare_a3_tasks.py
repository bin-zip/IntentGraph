"""Create ten explicitly draft development tasks from pinned LitSearch queries."""

import argparse
import json
from pathlib import Path
import sys

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from intentgraph.task_prep import reference_groups, validate_splits
from download_litsearch_corpus import REVISION, sha256

# Chosen from source text before inspecting any candidate scores or reference hits.
SEEDS = [
    (0, "model-compression", "language model compression"),
    (2, "hallucination-detection", "hallucination detection in text generation"),
    (6, "question-answering", "question answering"),
    (9, "sentence-embeddings", "sentence embeddings"),
    (18, "relation-extraction", "relation extraction"),
]


def build_tasks(rows):
    groups = reference_groups(rows)
    tasks, queries = [], []
    for row_index, topic, short_query in SEEDS:
        source = rows[row_index]
        for variant, text in (("original", source["query"]), ("shortened", short_query)):
            qid = f"ig-dev-{len(tasks) + 1:04d}"
            queries.append({"query_id": qid, "text": text})
            tasks.append({
                "query_id": qid, "group_id": topic, "source_group_id": groups[row_index],
                "split": "dev", "source_row_index": row_index, "variant": variant,
                "full_goal": source["query"], "source_query_set": source["query_set"],
                "source_specificity": source["specificity"], "source_quality": source["quality"],
                "reference_paper_ids": [f"litsearch:{p}" for p in source["corpusids"]],
                "query_author": "LitSearch" if variant == "original" else "AI-assisted rewrite",
                "user_type": None, "expected_action": None, "answer_rule": None,
                "human_review": {"status": "pending", "reviewer": None, "notes": ""},
            })
    validate_splits(tasks)
    return tasks, queries, groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", default="a3_dev_v1")
    args = parser.parse_args()
    if not args.name.replace("_", "").isalnum():
        parser.error("name must contain only letters, digits or underscores")
    source = ROOT / "data/evaluation/litsearch_source" / REVISION
    manifest = json.loads((source / "manifest.json").read_text(encoding="utf-8"))
    path = source / "full-00000-of-00001.parquet"
    if (manifest["status"] != "complete" or manifest["revision"] != REVISION
            or manifest["config"] != "query" or len(manifest["files"]) != 1
            or manifest["files"][0]["file"] != path.name
            or sha256(path) != manifest["files"][0]["sha256"]
            or path.stat().st_size != manifest["files"][0]["size"]):
        raise ValueError("Source query file failed verification")
    if sha256(source / "tree.json") != manifest["tree_sha256"]:
        raise ValueError("Query source tree checksum mismatch")
    tree = json.loads((source / "tree.json").read_text(encoding="utf-8"))
    if (len(tree) != 1 or tree[0]["path"] != "query/" + path.name
            or tree[0]["lfs"]["oid"] != manifest["files"][0]["sha256"]):
        raise ValueError("Query manifest disagrees with source tree")
    rows = pq.read_table(path).to_pylist()
    if len(rows) != 597:
        raise ValueError("Unexpected source query count")
    tasks, queries, groups = build_tasks(rows)
    public = ROOT / "data/queries" / args.name
    private = ROOT / "data/evaluation" / args.name
    if public.exists() or private.exists():
        raise FileExistsError("Task version already exists; use a new name instead of overwriting")
    public.mkdir(parents=True)
    private.mkdir(parents=True)
    for path_out, records in ((public / "queries.jsonl", queries), (private / "tasks.jsonl", tasks)):
        path_out.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in records), encoding="utf-8")
    split = {"status": "development_draft", "dev": [t["query_id"] for t in tasks], "test": [],
             "groups": {t["query_id"]: {"group_id": t["group_id"], "source_group_id": t["source_group_id"]} for t in tasks},
             "note": "All ten tasks are development only. No held-out test set has been frozen."}
    (private / "splits.json").write_text(json.dumps(split, indent=2) + "\n")
    selected = {t["source_row_index"] for t in tasks}
    linked = {groups[i] for i in selected}
    audit = {
        "revision": REVISION, "source_sha256": sha256(path), "source_queries": len(rows),
        "source_reference_components": len(set(groups.values())), "selected_source_rows": sorted(selected),
        "source_rows_inspected_during_design": list(range(35)),
        "linked_rows_reserved_for_development": [i for i in range(len(rows)) if groups[i] in linked],
        "public_queries_sha256": sha256(public / "queries.jsonl"),
        "private_tasks_sha256": sha256(private / "tasks.jsonl"),
        "limitations": ["Shared reference IDs and equal queries detect some links, not all semantic topic overlap.",
                        "Other source queries are unassigned, not an unseen or frozen test set.",
                        "Shortened queries and goal interpretation require human review.",
                        "Reference IDs are incomplete relevance judgments, never default-negative labels."],
    }
    (private / "source_audit.json").write_text(json.dumps(audit, indent=2) + "\n")
    print(f"Prepared {len(tasks)} draft dev tasks, {len(SEEDS)} topic groups; no test set.")
    print(f"Public: {public / 'queries.jsonl'}")
    print(f"Private: {private}")


if __name__ == "__main__":
    main()
