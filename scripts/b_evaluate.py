"""Produce public clarification proposals, then score them with separate judgments."""

import argparse
from collections import defaultdict
from hashlib import sha256
import json
from math import isfinite, log2, nextafter
import os
from pathlib import Path
from statistics import mean
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from intentgraph import evaluation, reranking
from intentgraph.clarification import DEFAULT, analyze, apply_policy
from intentgraph.concepts import cosine, text_vectors, vector, weighted
from intentgraph.llm_clarification import (
    PROMPT_VERSION, ModelError, OpenAICompatible, direct_decision, formulate,
)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def model_for_environment():
    return OpenAICompatible(
        os.environ["INTENTGRAPH_MODEL_URL"], os.environ["INTENTGRAPH_MODEL"],
        os.environ.get("INTENTGRAPH_MODEL_KEY", ""),
        protocol=os.environ.get("INTENTGRAPH_MODEL_PROTOCOL", "chat"),
    )


def proposals(args):
    source = read(args.cases)
    embeddings = read(args.embeddings) if args.embeddings else None
    complete = model_for_environment() if args.llm else None
    if args.calibration:
        calibration = read(args.calibration)
        if args.threshold is not None:
            raise ValueError("choose --threshold or --calibration")
        threshold = calibration["selected"]["threshold"]
    else:
        threshold = DEFAULT.threshold if args.threshold is None else args.threshold
    cases = []
    for case in source["cases"]:
        query, candidates = case["query"], case["candidates"]
        arms = {}
        for graph, policies in (
            (True, ("always_ask", "selective")),
            (False, ("semantic_always_ask", "semantic_only")),
        ):
            start = perf_counter()
            proposal = analyze(query, candidates, use_graph=graph, embeddings=embeddings)
            for policy in policies:
                arms[policy] = {
                    "status": "ok", "decision": apply_policy(proposal, policy, threshold),
                    "decision_ms": round((perf_counter() - start) * 1000, 2),
                }
        if complete is not None:
            for arm in ("llm_direct", "graph_llm"):
                start = perf_counter()
                model_run = {}

                def record_completion(instruction, payload):
                    receipt = complete(instruction, payload)
                    model_run.update({
                        "model": receipt.model, "prompt_version": PROMPT_VERSION,
                        "request_sha256": receipt.request_sha256, "usage": receipt.usage,
                        "elapsed_ms": receipt.elapsed_ms,
                    })
                    return receipt

                try:
                    if arm == "llm_direct":
                        decision, _ = direct_decision(query, candidates, record_completion)
                    else:
                        decision, _ = formulate(
                            query, candidates, arms["selective"]["decision"], record_completion,
                        )
                    record = {"status": "ok", "decision": decision}
                except ModelError as error:
                    record = {"status": "error", "error": str(error)}
                if model_run:
                    record["model_run"] = model_run
                record["decision_ms"] = round((perf_counter() - start) * 1000, 2)
                arms[arm] = record
        cases.append({"query_id": query["query_id"], "arms": arms})
    write(args.output, {
        "dataset_version": source["dataset_version"], "cases_sha256": digest(args.cases),
        "threshold": threshold,
        "calibration_sha256": digest(args.calibration) if args.calibration else None,
        "embedding_sha256": digest(args.embeddings) if args.embeddings else None,
        "cases": cases,
    })


def proxy_rerank(query, candidates, option):
    """Lexical development proxy. Formal scoring uses C's reranker."""
    docs, idf = text_vectors(candidates)
    topic = weighted(vector(query["text"]), idf)
    intent = weighted(vector(option["intent_text"]), idf) if option else topic
    ranking = []
    for row, doc in zip(candidates, docs):
        score = 0.35 * cosine(topic, doc) + 0.65 * cosine(intent, doc)
        ranking.append({"paper_id": row["paper"]["paper_id"], "score": score})
    return sorted(ranking, key=lambda paper: -paper["score"])


def proxy_ndcg(order, relevance, k=10):
    def dcg(grades):
        return sum((2**grade - 1) / log2(i + 2) for i, grade in enumerate(grades[:k]))
    ideal = dcg(sorted(relevance.values(), reverse=True))
    return dcg([relevance[paper_id] for paper_id in order]) / ideal if ideal else None


def score_case(case, report, judgment, rerank, ndcg):
    query, candidates = case["query"], case["candidates"]
    initial = [row["paper"]["paper_id"] for row in candidates]
    relevance = judgment["relevance"]
    if set(relevance) != set(initial) or any(type(g) is not int or g not in (0, 1, 2) for g in relevance.values()):
        raise ValueError(f"expected complete 0/1/2 relevance judgments for {query['query_id']}")
    cache = {}

    def ranked(option):
        key = json.dumps(option, ensure_ascii=False, sort_keys=True)
        if key not in cache:
            order = [item["paper_id"] for item in rerank(query, candidates, option)]
            if len(order) != len(initial) or set(order) != set(initial):
                raise ValueError("reranking must preserve every candidate exactly once")
            cache[key] = (order, ndcg(order, relevance, 10))
        return cache[key]

    baseline = ndcg(initial, relevance, 10)
    scores = {
        "no_ask": {"status": "ok", "ask": False, "ndcg_at_10": baseline, "final_order": initial, "decision_ms": 0},
        "no_ask_rerank": {"status": "ok", "ask": False, "ndcg_at_10": ranked(None)[1],
                          "final_order": ranked(None)[0], "decision_ms": 0},
    }
    for method, arm in report["arms"].items():
        if arm["status"] != "ok":
            scores[method] = arm
            continue
        decision = arm["decision"]
        choice = judgment["choices"].get(method) if decision["ask"] else None
        option = None
        if decision["ask"]:
            if not choice or choice["action"] not in {"select", "skip", "overview"}:
                raise ValueError(f"{query['query_id']}/{method} requires a recorded choice")
            if choice["action"] == "select":
                option = next((item for item in decision["options"] if item["option_id"] == choice["option_id"]), None)
                if option is None:
                    raise ValueError(f"{query['query_id']}/{method} choice is not a current option")
        order, quality = ranked(option) if option else (initial, baseline)
        possible = {item["option_id"]: ranked(item)[1] for item in decision["options"]}
        scores[method] = {
            "status": "ok", "ask": decision["ask"], "choice": choice, "final_order": order,
            "ndcg_at_10": quality, "option_ndcg_at_10": possible,
            "oracle_ndcg_at_10": max((x for x in possible.values() if x is not None), default=None),
            "decision_ms": arm["decision_ms"],
            "ask_score": decision["scores"].get("ask_score") if decision["options"] else None,
        }
    return {"query_id": query["query_id"], "group_id": judgment["group_id"],
            "task_type": judgment["task_type"], "candidate_ids": initial, "methods": scores}


def summarize(cases):
    by_method = defaultdict(list)
    for case in cases:
        for name, method in case["methods"].items():
            by_method[name].append((case, method))
    paired = {
        case["query_id"] for case in cases
        if set(case["methods"]) == set(by_method)
        and all(row["status"] == "ok" and row["ndcg_at_10"] is not None for row in case["methods"].values())
    }
    summary = {}
    for name, rows in sorted(by_method.items()):
        succeeded = [(c, r) for c, r in rows if r["status"] == "ok"]
        clear = [r for c, r in succeeded if c["task_type"] == "clear"]
        deltas = [
            r["ndcg_at_10"] - c["methods"]["no_ask"]["ndcg_at_10"] for c, r in succeeded
            if c["query_id"] in paired
        ]
        summary[name] = {
            "total": len(cases), "successful": len(succeeded), "paired_scored": len(deltas),
            "failed": len(rows) - len(succeeded), "missing": len(cases) - len(rows),
            "ask_count": sum(r["ask"] for _, r in succeeded),
            "ask_rate_on_successful": mean(r["ask"] for _, r in succeeded) if succeeded else None,
            "clear_successful": len(clear),
            "clear_ask_rate": mean(r["ask"] for r in clear) if clear else None,
            "paired_ndcg_at_10": mean(r["ndcg_at_10"] for c, r in succeeded if c["query_id"] in paired) if deltas else None,
            "paired_mean_delta_vs_no_ask": mean(deltas) if deltas else None,
            "paired_regression_rate": mean(x < -1e-9 for x in deltas) if deltas else None,
            "mean_decision_ms": mean(r["decision_ms"] for _, r in succeeded) if succeeded else None,
        }
    return summary


def score(args):
    source = read(args.cases)
    proposed = read(args.proposals)
    if digest(args.cases) != proposed["cases_sha256"]:
        raise ValueError("proposals were generated with different public candidates")
    judgments = read(args.judgments)
    if judgments["proposals_sha256"] != digest(args.proposals):
        raise ValueError("judgments do not refer to these exact options and decisions")
    split = judgments["split"]
    if split not in {"development", "test"}:
        raise ValueError("judgment split must be development or test")
    if split == "test":
        if not args.calibration or digest(args.calibration) != proposed["calibration_sha256"]:
            raise ValueError("test proposals require the exact frozen development calibration")
        calibration = read(args.calibration)
        groups = {item["group_id"] for item in judgments["cases"].values()}
        if groups.intersection(calibration["group_ids"]):
            raise ValueError("development and test must use disjoint topic groups")
        if args.proxy or calibration["evaluation"] != "shared-reranker-and-metrics":
            raise ValueError("test scoring requires the shared reranker and shared metrics")
    if not args.proxy and judgments.get("evidence_class") != "human":
        raise ValueError("formal scoring requires independent human judgments")
    by_id = {case["query_id"]: case for case in proposed["cases"]}
    by_query = {case["query"]["query_id"]: case for case in source["cases"]}
    if len(by_query) != len(source["cases"]) or len(by_id) != len(proposed["cases"]):
        raise ValueError("query IDs must be unique")
    if set(by_id) != set(by_query) or set(by_query) != set(judgments["cases"]):
        raise ValueError("public cases, proposals and judgments must cover the same query IDs")
    rerank = proxy_rerank if args.proxy else reranking.rerank
    ndcg = proxy_ndcg if args.proxy else evaluation.ndcg_at_k
    rows = [
        score_case(by_query[qid], by_id[qid], item, rerank, ndcg)
        for qid, item in judgments["cases"].items()
    ]
    write(args.output, {
        "dataset_version": source["dataset_version"], "threshold": proposed["threshold"],
        "judgment_class": judgments["evidence_class"], "split": split,
        "evaluation": "lexical-development-proxy" if args.proxy else "shared-reranker-and-metrics",
        "summary": summarize(rows), "cases": rows,
    })


def review(args):
    """Export anonymous decisions and a separate map back to method identities."""
    proposed = read(args.proposals)
    source = read(args.cases)
    if digest(args.cases) != proposed["cases_sha256"]:
        raise ValueError("proposals were generated with different public candidates")
    if args.output.resolve() == args.method_map.resolve():
        raise ValueError("the reviewer file and method map must be different files")
    queries = {case["query"]["query_id"]: case for case in source["cases"]}
    examples, method_map = {}, defaultdict(list)
    for case in proposed["cases"]:
        qid = case["query_id"]
        entry = queries[qid]
        papers = {row["paper"]["paper_id"]: row["paper"] for row in entry["candidates"]}
        for method, arm in case["arms"].items():
            if arm["status"] != "ok" or not arm["decision"]["ask"]:
                continue
            decision = arm["decision"]
            options = [
                {k: option[k] for k in ("option_id", "label", "evidence")}
                for option in decision["options"]
            ]
            blurb = {"query": entry["query"], "question": decision["question"], "options": options}
            review_id = sha256(json.dumps(blurb, sort_keys=True).encode()).hexdigest()[:16]
            method_map[review_id].append({"query_id": qid, "method": method})
            examples[review_id] = {
                "review_id": review_id, **blurb,
                "references": {
                    evidence["paper_id"]: papers[evidence["paper_id"]]
                    for option in options for evidence in option["evidence"]
                },
                "judgment": {"one_dimension": None, "evidence_supports_options": None,
                             "goal_is_represented": None, "choice": None},
            }
    write(args.output, {"items": [examples[key] for key in sorted(examples)]})
    write(args.method_map, {"proposals_sha256": digest(args.proposals), "methods": method_map})


def calibrate(args):
    scored = read(args.scored)
    if scored["split"] != "development":
        raise ValueError("threshold calibration requires development scores")
    if not isfinite(args.question_cost) or args.question_cost < 0:
        raise ValueError("question cost must be finite and non-negative")
    rows = [case["methods"] for case in scored["cases"]]
    scored_count = sum(row["no_ask"]["ndcg_at_10"] is not None for row in rows)
    if not scored_count:
        raise ValueError("no scoreable development tasks")
    candidates = sorted({
        row["always_ask"]["ask_score"] for row in rows
        if row["always_ask"]["ask_score"] is not None
    })
    thresholds = sorted({0.0, 1.0, *candidates, *(nextafter(x, 1.0) for x in candidates)})
    curve = []
    for threshold in thresholds:
        decisions = [
            row["always_ask"]["ask_score"] is not None and row["always_ask"]["ask_score"] >= threshold
            for row in rows
        ]
        deltas = [
            row["always_ask"]["ndcg_at_10"] - row["no_ask"]["ndcg_at_10"] if ask else 0.0
            for row, ask in zip(rows, decisions) if row["no_ask"]["ndcg_at_10"] is not None
        ]
        curve.append({
            "threshold": threshold, "ask_count": sum(decisions),
            "ask_rate": mean(decisions), "mean_delta": mean(deltas),
            "regression_rate": mean(delta < -1e-9 for delta in deltas),
            "utility": mean(deltas) - args.question_cost * mean(decisions),
        })
    best = max(curve, key=lambda item: (item["utility"], -item["ask_count"], -item["threshold"]))
    write(args.output, {
        "evaluation": scored["evaluation"], "development_sha256": digest(args.scored),
        "group_ids": sorted({case["group_id"] for case in scored["cases"]}),
        "scored_tasks": scored_count, "total_tasks": len(rows), "question_cost": args.question_cost,
        "selected": best, "curve": curve,
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    propose = sub.add_parser("propose")
    propose.add_argument("--threshold", type=float)
    propose.add_argument("--calibration", type=Path)
    propose.add_argument("--embeddings", type=Path, help="JSON object from paper ID to embedding")
    propose.add_argument("--llm", action="store_true")
    scoring = sub.add_parser("score")
    scoring.add_argument("--proposals", type=Path, required=True)
    scoring.add_argument("--judgments", type=Path, required=True)
    scoring.add_argument("--proxy", action="store_true")
    scoring.add_argument("--calibration", type=Path)
    sweep = sub.add_parser("calibrate")
    sweep.add_argument("--scored", type=Path, required=True)
    sweep.add_argument("--question-cost", type=float, required=True)
    sweep.add_argument("--output", type=Path, required=True)
    blind = sub.add_parser("review")
    blind.add_argument("--proposals", type=Path, required=True)
    blind.add_argument("--method-map", type=Path, required=True)
    for mode in (propose, scoring, blind):
        mode.add_argument("--cases", type=Path, required=True)
        mode.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    {"propose": proposals, "score": score, "review": review, "calibrate": calibrate}[args.command](args)


if __name__ == "__main__":
    main()
