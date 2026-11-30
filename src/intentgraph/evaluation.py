"""A4: fixed-pool evaluation, separate from retrieval and ranking."""

import math


def _ids(values):
    if not isinstance(values, list) or any(not isinstance(v, str) or not v.strip() for v in values):
        raise ValueError("IDs must be a list of nonempty strings")
    if len(set(values)) != len(values):
        raise ValueError("Duplicate IDs")


def ndcg_at_k(ranking: list[str], relevance: dict[str, int], k: int = 10) -> float | None:
    """Require a complete permutation of the labeled pool; zero IDCG returns None."""
    if type(k) is not int or k < 1:
        raise ValueError("k must be a positive integer")
    _ids(ranking)
    if set(ranking) != set(relevance):
        raise ValueError("Ranking and complete labeled pool must have identical IDs")
    if any(type(grade) is not int or grade not in (0, 1, 2) for grade in relevance.values()):
        raise ValueError("Every paper requires an integer grade 0, 1 or 2; missing labels are not zero")

    def dcg(grades):
        return sum((2 ** grade - 1) / math.log2(rank + 1)
                   for rank, grade in enumerate(grades[:k], 1))

    ideal = dcg(sorted(relevance.values(), reverse=True))
    return dcg([relevance[pid] for pid in ranking]) / ideal if ideal else None


def index_pool_grades(pools, labels):
    """Validate pool identity and index grades without assigning missing values."""
    _ids([p["query"]["query_id"] for p in pools])
    initial = {pool["query"]["query_id"]: [c["paper"]["paper_id"] for c in pool["candidates"]]
               for pool in pools}
    for ids in initial.values():
        _ids(ids)
    grades = {qid: {} for qid in initial}
    for label in labels:
        qid = label["query_id"]
        pid = label.get("paper_id", label.get("paper", {}).get("paper_id"))
        if "paper_id" in label and "paper" in label and pid != label["paper"]["paper_id"]:
            raise ValueError("Conflicting label paper IDs")
        grade = label["grade"]
        if qid not in initial or pid not in initial[qid]:
            raise ValueError("Label belongs to a different query or candidate pool")
        if pid in grades[qid]:
            raise ValueError("Duplicate labels require explicit adjudication before scoring")
        if grade is not None and (type(grade) is not int or grade not in (0, 1, 2)):
            raise ValueError("Invalid grade")
        cross = label.get("cross_grade")
        if cross is not None and (type(cross) is not int or cross not in (0, 1, 2) or cross != grade):
            raise ValueError("Unresolved cross-review disagreement")
        grades[qid][pid] = grade
    return initial, grades


def evaluate(pools, labels, runs, k=10):
    """Compare one method to initial order, on exactly the same scorable queries.

    labels: query_id, paper_id (or existing review paper object), grade.
    runs: query_id, status (success/error/empty), asked (bool or None), final_order.
    A missing run is counted, not silently dropped. Malformed input raises.
    """
    if type(k) is not int or k < 1:
        raise ValueError("k must be a positive integer")
    initial, grades = index_pool_grades(pools, labels)
    run_map = {}
    for run in runs:
        qid = run["query_id"]
        if qid not in initial or qid in run_map:
            raise ValueError("Unknown or duplicate run query")
        if run["status"] not in ("success", "error", "empty"):
            raise ValueError("Unknown run status")
        if run["asked"] is not None and type(run["asked"]) is not bool:
            raise ValueError("asked must be true, false or null")
        if run["status"] != "error":
            _ids(run["final_order"])
            if set(run["final_order"]) != set(initial[qid]):
                raise ValueError("Final order must be a complete permutation of the fixed pool")
            if (run["status"] == "empty") != (not initial[qid]):
                raise ValueError("Empty status must match an empty pool")
            if run["asked"] is None:
                raise ValueError("Successful run must record whether a question was asked")
        run_map[qid] = run
    rows = []
    for qid, ids in initial.items():
        run = run_map.get(qid)
        missing = [pid for pid in ids if grades[qid].get(pid) is None]
        row = {"query_id": qid, "run_status": run["status"] if run else "missing",
               "asked": run["asked"] if run else None, "missing_label_ids": missing,
               "initial_ndcg": None, "final_ndcg": None, "delta": None}
        if run is None or run["status"] == "error":
            row["score_status"] = "run_unavailable"
        elif missing:
            row["score_status"] = "missing_labels"
        else:
            before = ndcg_at_k(ids, grades[qid], k)
            after = ndcg_at_k(run["final_order"], grades[qid], k)
            row.update(initial_ndcg=before, final_ndcg=after,
                       delta=after - before if before is not None else None,
                       score_status="scored" if before is not None else "zero_idcg")
        rows.append(row)
    valid = [r for r in rows if r["score_status"] == "scored"]
    total = len(rows)
    mean = lambda key: sum(r[key] for r in valid) / len(valid) if valid else None
    asked = sum(r["asked"] is True for r in rows)
    unknown = sum(r["asked"] is None for r in rows)
    return {
        "metric": f"fixed_pool_ndcg@{k}", "baseline": "initial_order",
        "total_queries": total, "scored_queries": len(valid),
        "scored_query_ids": [r["query_id"] for r in valid],
        "coverage": len(valid) / total if total else None,
        "error_runs": sum(r["run_status"] == "error" for r in rows),
        "missing_runs": sum(r["run_status"] == "missing" for r in rows),
        "empty_runs": sum(r["run_status"] == "empty" for r in rows),
        "queries_with_missing_labels": sum(bool(r["missing_label_ids"]) for r in rows),
        "missing_label_pairs": sum(len(r["missing_label_ids"]) for r in rows),
        "zero_idcg_queries": sum(r["score_status"] == "zero_idcg" for r in rows),
        "mean_initial_ndcg": mean("initial_ndcg"), "mean_final_ndcg": mean("final_ndcg"),
        "mean_delta": mean("delta"),
        "regression_rate": sum(r["delta"] < -1e-12 for r in valid) / len(valid) if valid else None,
        "regression_tolerance": 1e-12,
        "asked_queries": asked, "unknown_ask_queries": unknown, "ask_denominator": total,
        "ask_rate": asked / total if total and not unknown else None,
        "rows": rows,
    }
