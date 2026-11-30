"""比较 B 的不同配置（b-v1 / b-v2）对排序的实际影响。

两种模式，都只调用公开接口 decide → rerank：

1. 固定池 + 人工标签（pool）：对每条查询，分别用两种配置决定是否提问，
   再把每个选项交给 C 的重排器，用 A4 的固定池 nDCG@10 打分。
   提问时报告三种“用户”：选到最好选项（上界）、随机选一个（期望）、
   选到最差选项（下界）；不提问时三者都等于初始排序。

       python scripts/b_profile_eval.py pool --pool results/candidate_pools/a3_dev_v2 \\
           --labels data/evaluation/a3_dev_v2/single_review/review_single.jsonl

2. 目标论文模拟（simulate）：没有人工标签时使用。对每条宽泛查询的候选池，
   依次把每篇候选当作用户心里要找的那篇论文；模拟用户选择在该论文标题或摘要
   中出现得最多的选项，都不出现就选“先看全貌”。比较目标论文在澄清前后的名次。

       python scripts/b_profile_eval.py simulate --papers data/processed/demo_corpus/papers.jsonl

两种模式都不读取隐藏目标，也不调参；结果写到 stdout（可加 --json 输出文件）。
"""

import argparse
from collections import Counter
import json
from pathlib import Path
from statistics import mean
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from intentgraph.clarification import Clarifier  # noqa: E402
from intentgraph.concepts import PROFILES, tokens  # noqa: E402
from intentgraph.evaluation import index_pool_grades, ndcg_at_k  # noqa: E402
from intentgraph.reranking import rerank  # noqa: E402

DEFAULT_QUERIES = (
    "model compression", "language model compression", "retrieval augmented generation",
    "hallucination in large language models", "machine translation", "question answering",
    "text summarization", "named entity recognition", "knowledge distillation", "code generation",
    "sentiment analysis", "dialogue systems", "prompt learning", "information extraction",
    "federated learning", "data augmentation", "instruction tuning", "low resource languages",
    "adversarial attacks", "privacy", "reinforcement learning", "graph neural networks",
    "speech recognition", "multimodal learning", "text classification", "relation extraction",
    "fact checking", "semantic parsing", "bias in language models", "reading comprehension",
    "cross-lingual transfer", "event extraction", "open domain question answering",
    "large language model alignment", "math reasoning", "document summarization",
    "knowledge graph completion", "entity linking", "continual learning", "vision language models",
    "recommendation", "image classification", "object detection", "anomaly detection",
    "time series forecasting", "neural architecture search", "contrastive learning",
    "diffusion models", "transformer efficiency", "explainable AI",
)


def order(ranking):
    return [row["paper_id"] for row in ranking]


def decisions(query, candidates, profiles):
    return {profile: Clarifier(profile=profile).decide(query, candidates) for profile in profiles}


def pool_mode(args):
    from intentgraph.task_prep import load_frozen_pool

    pools, _ = load_frozen_pool(args.pool)
    labels = [json.loads(line) for path in args.labels
              for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    _, grades = index_pool_grades(pools, labels)
    rows = []
    for pool in pools:
        query, candidates = pool["query"], pool["candidates"]
        relevance = grades[query["query_id"]]
        if not candidates or any(relevance.get(c["paper"]["paper_id"]) is None for c in candidates):
            rows.append({"query_id": query["query_id"], "text": query["text"], "status": "unscored"})
            continue
        score = lambda ids: ndcg_at_k(ids, relevance, args.k)
        initial = [c["paper"]["paper_id"] for c in candidates]
        base = score(initial)
        if base is None:
            rows.append({"query_id": query["query_id"], "text": query["text"], "status": "idcg_zero"})
            continue
        row = {"query_id": query["query_id"], "text": query["text"], "status": "scored",
               "no_ask": base, "no_ask_rerank": score(order(rerank(query, candidates, None)))}
        for profile, decision in decisions(query, candidates, args.profiles).items():
            option_scores = [score(order(rerank(query, candidates, option))) for option in decision["options"]]
            row[profile] = {
                "asked": decision["ask"], "options": [o["label"] for o in decision["options"]],
                "option_ndcg": option_scores,
                "best": max(option_scores, default=base), "expected": mean(option_scores) if option_scores else base,
                "worst": min(option_scores, default=base),
            }
        rows.append(row)
    scored = [row for row in rows if row["status"] == "scored"]
    summary = {"scored_queries": len(scored), "total_queries": len(rows), "k": args.k,
               "no_ask": mean(r["no_ask"] for r in scored) if scored else None,
               "no_ask_rerank": mean(r["no_ask_rerank"] for r in scored) if scored else None}
    for profile in args.profiles:
        summary[profile] = {key: mean(r[profile][key] for r in scored) if scored else None
                            for key in ("best", "expected", "worst")}
        summary[profile]["asked"] = sum(r[profile]["asked"] for r in scored)
    print(f"固定池 nDCG@{args.k}，可评分 {len(scored)}/{len(rows)} 条查询")
    print(f"{'查询':40} {'初始':>6} " + " ".join(f"{p + ' 选项（最好/随机/最差）':>34}" for p in args.profiles))
    for row in scored:
        cells = []
        for profile in args.profiles:
            item = row[profile]
            label = " / ".join(item["options"]) if item["asked"] else "不提问"
            cells.append(f"{item['best']:.3f}/{item['expected']:.3f}/{item['worst']:.3f} {label[:40]}")
        print(f"{row['text'][:40]:40} {row['no_ask']:6.3f} " + " | ".join(cells))
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return {"mode": "pool", "summary": summary, "rows": rows}


def choose(option_list, paper):
    """Simulated user: the option whose label words appear most in the target paper."""
    text = tokens(paper["title"] + " " + paper["abstract"])
    best, best_hits = None, 0
    for option in option_list:
        key = tokens(option["label"])
        hits = sum(text[i:i + len(key)] == key for i in range(len(text) - len(key) + 1))
        if hits > best_hits:
            best, best_hits = option, hits
    return best


def simulate_mode(args):
    from intentgraph.retrieval import configure_retrieval

    index = configure_retrieval(args.papers)
    queries = args.query or DEFAULT_QUERIES
    stats = {profile: Counter() for profile in args.profiles}
    reciprocal = {profile: [] for profile in args.profiles}
    baseline = []
    for number, text in enumerate(queries):
        query = {"query_id": f"sim-{number}", "text": text}
        candidates = index.retrieve(query, args.limit)
        if len(candidates) < 2:
            continue
        initial = {c["paper"]["paper_id"]: c["initial_rank"] for c in candidates}
        made = decisions(query, candidates, args.profiles)
        reranked = {profile: {o["option_id"]: {pid: rank for rank, pid in enumerate(order(rerank(query, candidates, o)), 1)}
                              for o in decision["options"]} for profile, decision in made.items()}
        for candidate in candidates:
            pid = candidate["paper"]["paper_id"]
            baseline.append(1 / initial[pid])
            for profile, decision in made.items():
                counter = stats[profile]
                counter["targets"] += 1
                option = choose(decision["options"], candidate["paper"]) if decision["ask"] else None
                rank = reranked[profile][option["option_id"]][pid] if option else initial[pid]
                reciprocal[profile].append(1 / rank)
                counter["asked"] += decision["ask"]
                counter["answered"] += option is not None
                counter["improved"] += rank < initial[pid]
                counter["worsened"] += rank > initial[pid]
                counter["top10_before"] += initial[pid] <= 10
                counter["top10_after"] += rank <= 10
        for profile, decision in made.items():
            stats[profile]["queries_asked"] += decision["ask"]
    summary = {"queries": len(queries), "candidates_per_query": args.limit, "mrr_no_ask": mean(baseline)}
    print(f"目标论文模拟：{len(queries)} 条查询，每条前 {args.limit} 篇依次作为目标")
    print(f"不提问 MRR {summary['mrr_no_ask']:.4f}")
    for profile in args.profiles:
        counter = stats[profile]
        targets = counter["targets"]
        summary[profile] = {
            "queries_asked": counter["queries_asked"], "mrr": mean(reciprocal[profile]),
            "answer_rate_when_asked": counter["answered"] / counter["asked"] if counter["asked"] else None,
            "improved": counter["improved"] / targets, "worsened": counter["worsened"] / targets,
            "top10_before": counter["top10_before"] / targets, "top10_after": counter["top10_after"] / targets,
        }
        item = summary[profile]
        print(f"{profile}: 提问 {item['queries_asked']}/{len(queries)} 条；MRR {item['mrr']:.4f}；"
              f"目标进入前十 {item['top10_before']:.1%} → {item['top10_after']:.1%}；"
              f"名次上升 {item['improved']:.1%}，下降 {item['worsened']:.1%}；"
              f"提问时用户能选中一个选项 {item['answer_rate_when_asked'] or 0:.1%}")
    return {"mode": "simulate", "summary": summary}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="mode", required=True)
    pool = sub.add_parser("pool")
    pool.add_argument("--pool", type=Path, required=True)
    pool.add_argument("--labels", type=Path, nargs="+", required=True)
    pool.add_argument("--k", type=int, default=10)
    sim = sub.add_parser("simulate")
    sim.add_argument("--papers", type=Path, required=True)
    sim.add_argument("--limit", type=int, default=30)
    sim.add_argument("--query", action="append", help="repeat to replace the default query list")
    for item in (pool, sim):
        item.add_argument("--profiles", nargs="+", choices=PROFILES, default=list(PROFILES))
        item.add_argument("--json", type=Path, help="also write the full result here")
    args = parser.parse_args()
    result = pool_mode(args) if args.mode == "pool" else simulate_mode(args)
    if args.json:
        args.json.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
