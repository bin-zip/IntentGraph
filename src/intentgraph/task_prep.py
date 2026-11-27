"""A3 data preparation helpers; no hidden data is read at import time."""

from collections import defaultdict
import hashlib
import json
from pathlib import Path


def reference_groups(rows):
    """Link source queries sharing a reference paper or normalized query text.

    These components do not replace human topic grouping.
    """
    parent = list(range(len(rows)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    owner = {}
    for i, row in enumerate(rows):
        if not isinstance(row["query"], str) or not row["query"].strip():
            raise ValueError("Source query must be nonempty text")
        if not isinstance(row["corpusids"], list) or any(type(p) is not int or p < 0 for p in row["corpusids"]):
            raise ValueError("Invalid source reference IDs")
        keys = [("paper", p) for p in row["corpusids"]]
        keys.append(("query", " ".join(row["query"].casefold().split())))
        for key in keys:
            if key in owner:
                parent[find(i)] = find(owner[key])
            else:
                owner[key] = i
    groups = defaultdict(list)
    for i in range(len(rows)):
        groups[find(i)].append(i)
    return {i: f"source-group-{min(members):04d}" for members in groups.values() for i in members}


def validate_splits(tasks):
    ids, topics, references = set(), {}, {}
    for task in tasks:
        qid = task["query_id"]
        if qid in ids or task["split"] not in ("dev", "test"):
            raise ValueError("Repeated task ID or invalid split")
        ids.add(qid)
        for mapping, key in ((topics, task["group_id"]), (references, task["source_group_id"])):
            previous = mapping.setdefault(key, task["split"])
            if previous != task["split"]:
                raise ValueError("Topic or linked reference group crosses splits")


def load_queries(path):
    raw = Path(path).read_bytes()
    queries = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    seen = set()
    if not queries:
        raise ValueError("No queries supplied")
    for query in queries:
        if set(query) != {"query_id", "text"} or any(
            not isinstance(v, str) or not v.strip() for v in query.values()
        ):
            raise ValueError("Public queries must contain only query_id and text")
        if query["query_id"] in seen:
            raise ValueError("Repeated query ID")
        seen.add(query["query_id"])
    return queries, hashlib.sha256(raw).hexdigest()


def load_frozen_pool(directory):
    directory = Path(directory)
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    raw = (directory / "pools.jsonl").read_bytes()
    if manifest["status"] != "complete" or hashlib.sha256(raw).hexdigest() != manifest["pools_sha256"]:
        raise ValueError("Candidate pool is incomplete or has changed")
    pools = [json.loads(line) for line in raw.decode("utf-8").splitlines()]
    if [p["query"]["query_id"] for p in pools] != manifest["query_ids"]:
        raise ValueError("Pool query list differs from manifest")
    return pools, manifest


def apply_task_reviews(tasks, queries, reviews, revisions):
    """Carry approvals only for unchanged text; revised rejected queries need review."""
    import copy

    tasks, queries = copy.deepcopy(tasks), copy.deepcopy(queries)
    task_map = {t["query_id"]: t for t in tasks}
    query_map = {q["query_id"]: q for q in queries}
    review_map = {v["query_id"]: v for v in reviews}
    change_map = {v["query_id"]: v for v in revisions}
    if (len(task_map) != len(tasks) or len(query_map) != len(queries)
            or len(review_map) != len(reviews) or len(change_map) != len(revisions)
            or set(task_map) != set(query_map) or set(task_map) != set(review_map)
            or not set(change_map).issubset(task_map)):
        raise ValueError("Task, query, review or revision IDs disagree")
    for qid, task in task_map.items():
        query, review = query_map[qid], review_map[qid]
        if (review["full_goal"] != task["full_goal"] or review["variant"] != task["variant"]
                or review["public_query"] != query["text"]):
            raise ValueError("Review belongs to different task text")
        approved = review["approved"]
        if approved is not None and type(approved) is not bool:
            raise ValueError("approved must be true, false or null")
        if approved is not None and (not isinstance(review["reviewer"], str) or not review["reviewer"].strip()):
            raise ValueError("A human decision requires a reviewer")
        task["human_review"] = {
            "status": "pending" if approved is None else "approved" if approved else "rejected",
            "reviewer": review["reviewer"], "notes": review["notes"],
        }
        for key in ("user_type", "expected_action", "answer_rule"):
            task[key] = review[key]
        if qid in change_map:
            change = change_map[qid]
            if approved is not False or task["variant"] != "shortened":
                raise ValueError("This revision workflow only changes rejected short queries")
            if not isinstance(change["text"], str) or not change["text"].strip() or change["text"] == query["text"]:
                raise ValueError("Revision must supply different nonempty query text")
            task["previous_human_review"] = dict(task["human_review"])
            task["query_revision"] = {"previous_text": query["text"], "text": change["text"], "reason": change["reason"]}
            query["text"] = change["text"]
            task["human_review"] = {"status": "pending", "reviewer": None, "notes": ""}
            task["query_author"] = "AI-assisted rewrite following human review"
            for key in ("user_type", "expected_action", "answer_rule"):
                task[key] = None
    validate_splits(tasks)
    return tasks, queries
