"""澄清方法与常见基线在“目标论文模拟”下的对比（不需要人工标签）。

每条宽泛查询取 BM25 前 N 篇候选，依次把每篇候选当作用户要找的论文。
所有提问方法共用同一个模拟用户：选择在目标论文标题或摘要中出现次数最多的
选项标签，一个都不出现就选“先看全貌”（保留初始排序）。所有方法共用 C 的
重排器（意图文本统一为“查询 — focus on 标签, 标签”），因此差别只来自“问什么”。
选项越多，模拟用户越容易找到对应的方向，所以按选项数对齐比较：
b-v3、b-v4（2–3 个选项）对 cluster3 / frequent3，b-v4-wide（2–4 个）对 cluster4 / frequent4。

方法
  no_ask            初始 BM25 排序
  query_rerank      不提问，仅按原查询重排（C 的 option=None）
  rm3               不提问，RM3 式伪相关反馈：用前 5 篇的高权重词扩展查询后重排
  random_facet      随机选两个在候选中出现 ≥2 次的短语（5 个种子取平均）
  frequent          选出现文档数最多的两个短语
  frequent3/4       同上，取三个 / 四个
  cluster/3/4       TF-IDF 球面 k-means（k=2 / 3 / 4），每簇取最具区分度的词作为选项
  info_gain         选使候选池划分熵最大的一对短语（20 questions 式二分）
  b-v1 / b-v2       本项目 B 的选择性提问
  b-v2-always       b-v2 只要有有效选项就提问
  b-v3              期望收益（EVPI）选题：在 b-v2 的方向和复现的多词短语中，
                    挑使目标论文预期倒数名次提升最大的一组选项
  b-v4              同 b-v3，但目标先验取整个候选池，复现短语只需 2 篇相关论文支持
  b-v4-wide         b-v4 最多给 4 个选项（仅用于评测，演示界面约定 2–3 个）
    python scripts/b_baselines.py --papers data/processed/demo_corpus/papers.jsonl
"""

import argparse
from collections import Counter
from itertools import combinations
import json
from math import log
from pathlib import Path
import random
import re
from statistics import mean
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from intentgraph.clarification import Clarifier  # noqa: E402
from intentgraph.concepts import contains, extract_concepts, tokens, vector  # noqa: E402
from intentgraph.reranking import _terms, _unit_vector, rerank  # noqa: E402

sys.path.insert(0, str(ROOT / "scripts"))
from b_profile_eval import DEFAULT_QUERIES, choose  # noqa: E402

EXTRA_QUERIES = (
    "commonsense reasoning", "text generation evaluation", "machine reading comprehension",
    "dialogue state tracking", "neural machine translation", "chain of thought reasoning",
    "table question answering", "story generation", "emotion recognition", "hate speech detection",
    "grammatical error correction", "text to sql", "multilingual pretraining",
    "long document understanding", "code search", "legal NLP", "clinical text mining",
    "misinformation detection", "personalized dialogue", "keyphrase extraction",
    "stance detection", "coreference resolution", "semantic role labeling", "paraphrase generation",
    "image captioning", "visual question answering", "topic modeling", "word embeddings",
    "sentence embeddings", "spoken language understanding",
)


def make_option(number, query, label, evidence):
    return {"option_id": f"o{number}", "label": label,
            # Same intent template as b-v3, so the comparison differs only in what is asked.
            "intent_text": f"{query['text'].strip()} — focus on {label}, {label}", "evidence": [evidence]}


def concept_options(query, concepts, chosen):
    return [make_option(i, query, c.label, next(iter(c.mentions.values())).evidence)
            for i, c in enumerate(chosen)]


def eligible_concepts(query, candidates, concepts):
    terms = tokens(query["text"])
    content = set(vector(query["text"]))
    result = []
    for concept in concepts:
        df = len(concept.mentions)
        if df < 2 or df >= len(candidates):
            continue
        if contains(terms, concept.key) or set(concept.key) <= set(terms) or (content and content <= set(concept.key)):
            continue
        if not any(word.isalpha() and len(word) > 2 for word in concept.key):
            continue
        result.append(concept)
    return result


def non_overlapping(sequence, count):
    chosen = []
    for concept in sequence:
        if any(contains(c.key, concept.key) or contains(concept.key, c.key) for c in chosen):
            continue
        chosen.append(concept)
        if len(chosen) == count:
            break
    return chosen


def pairs_by_partition_entropy(concepts, size):
    """Entropy of the {A only, B only, both, neither} split of the candidate pool."""
    best, best_value = None, -1.0
    pool = sorted(concepts, key=lambda c: -len(c.mentions))[:40]
    for a, b in combinations(pool, 2):
        if contains(a.key, b.key) or contains(b.key, a.key):
            continue
        sa, sb = set(a.mentions), set(b.mentions)
        cells = [len(sa - sb), len(sb - sa), len(sa & sb), size - len(sa | sb)]
        value = -sum(n / size * log(n / size) for n in cells if n)
        if value > best_value:
            best, best_value = [a, b], value
    return best


def cluster_options(query, candidates, seed=0, k=2):
    docs = [Counter(_terms(r["paper"]["title"]) * 2 + _terms(r["paper"]["abstract"])) for r in candidates]
    df = Counter(t for d in docs for t in d)
    idf = {t: 1 + log((len(docs) + 1) / (n + 1)) for t, n in df.items()}
    vectors = [_unit_vector(d, idf) for d in docs]
    rng = random.Random(seed)
    centers = [dict(v) for v in rng.sample(vectors, k)]
    assign = [0] * len(vectors)
    for _ in range(15):
        assign = [max(range(k), key=lambda c: sum(w * centers[c].get(t, 0) for t, w in v.items())) for v in vectors]
        for c in range(k):
            members = [v for v, a in zip(vectors, assign) if a == c] or [rng.choice(vectors)]
            total = Counter()
            for v in members:
                total.update(v)
            centers[c] = {t: w / len(members) for t, w in total.items()}
    query_terms = set(_terms(query["text"]))
    options = []
    for c in range(k):
        rest = [centers[o] for o in range(k) if o != c]
        ranked = sorted(((w - max(o.get(t, 0) for o in rest), t) for t, w in centers[c].items()
                         if t not in query_terms and t.isalpha() and len(t) > 3), reverse=True)
        for _, term in ranked:
            row = next((r for r in candidates if re.search(rf"\b{re.escape(term)}\b", r["paper"]["title"] + " " + r["paper"]["abstract"], re.I)), None)
            if row is None:
                continue
            field = "title" if re.search(rf"\b{re.escape(term)}\b", row["paper"]["title"], re.I) else "abstract"
            quote = re.search(rf"\b{re.escape(term)}\b", row["paper"][field], re.I).group()
            if any(o["label"].casefold() == quote.casefold() for o in options):
                continue
            options.append(make_option(c, query, quote, {"paper_id": row["paper"]["paper_id"], "field": field, "quote": quote}))
            break
    return options if len(options) == k else []


def rm3_order(query, candidates, top=5, terms=10):
    docs = [Counter(_terms(r["paper"]["title"]) * 2 + _terms(r["paper"]["abstract"])) for r in candidates]
    df = Counter(t for d in docs for t in d)
    idf = {t: 1 + log((len(docs) + 1) / (n + 1)) for t, n in df.items()}
    feedback = Counter()
    for d in docs[:top]:
        for t, w in _unit_vector(d, idf).items():
            feedback[t] += w
    expansion = [t for t, _ in feedback.most_common() if t.isalpha() and len(t) > 2][:terms]
    expanded = {"query_id": query["query_id"], "text": query["text"] + " " + " ".join(expansion)}
    return [row["paper_id"] for row in rerank(expanded, candidates, None)]


def paper_vector(paper, idf):
    return _unit_vector(Counter(_terms(paper["title"]) * 2 + _terms(paper["abstract"])), idf)


def make_user(kind, candidates):
    """Simulated users. `lexical` is the main one; the others check robustness.

    lexical  label words counted in the target's title and abstract (Qulac-style)
    title    the same, but the user only remembers the target's title
    noisy    lexical, but a quarter of answers are a random option or the overview
    example  ignores labels: picks the option whose first evidence paper is most
             similar (TF-IDF cosine >= 0.1) to the target, else the overview
    """
    if kind == "lexical":
        return lambda options, paper: choose(options, paper)
    if kind == "title":
        return lambda options, paper: choose(options, {"title": paper["title"], "abstract": ""})
    if kind == "noisy":
        def noisy(options, paper):
            rng = random.Random(paper["paper_id"] + "|" + "|".join(o["label"] for o in options))
            if rng.random() < 0.25:
                return rng.choice(list(options) + [None])
            return choose(options, paper)
        return noisy
    if kind == "example":
        docs = [Counter(_terms(r["paper"]["title"]) * 2 + _terms(r["paper"]["abstract"])) for r in candidates]
        df = Counter(t for d in docs for t in d)
        idf = {t: 1 + log((len(docs) + 1) / (n + 1)) for t, n in df.items()}
        vectors = {r["paper"]["paper_id"]: _unit_vector(d, idf) for r, d in zip(candidates, docs)}

        def example(options, paper):
            target = vectors[paper["paper_id"]]
            best, best_score = None, 0.1
            for option in options:
                shown = vectors[option["evidence"][0]["paper_id"]]
                score = sum(w * shown.get(t, 0) for t, w in target.items())
                if score > best_score:
                    best, best_score = option, score
            return best
        return example
    raise ValueError(kind)


def evaluate(queries, index, limit, methods, user="lexical"):
    results = {m: {"rr": [], "asked": 0, "improved": 0, "worsened": 0, "top10": 0, "answered": 0, "targets": 0,
                   "per_query": []} for m in methods}
    v1, v2 = Clarifier(profile="b-v1"), Clarifier(profile="b-v2")
    v3 = Clarifier(profile="b-v3") if "b-v3" in methods else None
    v4 = Clarifier(profile="b-v4") if "b-v4" in methods else None
    v4w = Clarifier(profile="b-v4-wide") if "b-v4-wide" in methods else None
    for number, text in enumerate(queries):
        query = {"query_id": f"q{number}", "text": text}
        candidates = index.retrieve(query, limit)
        if len(candidates) < 4:
            continue
        initial = {c["paper"]["paper_id"]: c["initial_rank"] for c in candidates}
        concepts, _ = extract_concepts(candidates, "b-v2")
        pool = eligible_concepts(query, candidates, concepts)
        option_sets = {}
        for method in methods:
            if method == "random_facet":
                option_sets[method] = [concept_options(query, concepts, random.Random(s).sample(pool, 2))
                                       if len(pool) >= 2 else [] for s in range(5)]
            elif method == "frequent":
                chosen = non_overlapping(sorted(pool, key=lambda c: (-len(c.mentions), c.key)), 2)
                option_sets[method] = [concept_options(query, concepts, chosen) if len(chosen) == 2 else []]
            elif method == "info_gain":
                chosen = pairs_by_partition_entropy(pool, len(candidates))
                option_sets[method] = [concept_options(query, concepts, chosen) if chosen else []]
            elif method == "cluster":
                option_sets[method] = [cluster_options(query, candidates)]
            elif method == "cluster3":
                option_sets[method] = [cluster_options(query, candidates, k=3)]
            elif method == "cluster4":
                option_sets[method] = [cluster_options(query, candidates, k=4)]
            elif method == "frequent4":
                chosen = non_overlapping(sorted(pool, key=lambda c: (-len(c.mentions), c.key)), 4)
                option_sets[method] = [concept_options(query, concepts, chosen) if len(chosen) == 4 else []]
            elif method == "frequent3":
                chosen = non_overlapping(sorted(pool, key=lambda c: (-len(c.mentions), c.key)), 3)
                option_sets[method] = [concept_options(query, concepts, chosen) if len(chosen) == 3 else []]
            elif method == "b-v1":
                option_sets[method] = [v1.decide(query, candidates)["options"]]
            elif method == "b-v2":
                option_sets[method] = [v2.decide(query, candidates)["options"]]
            elif method == "b-v2-always":
                option_sets[method] = [v2.decide(query, candidates, "always_ask")["options"]]
            elif method == "b-v3":
                option_sets[method] = [v3.decide(query, candidates)["options"]]
            elif method == "b-v4":
                option_sets[method] = [v4.decide(query, candidates)["options"]]
            elif method == "b-v4-wide":
                option_sets[method] = [v4w.decide(query, candidates)["options"]]
        fixed = {"no_ask": [c["paper"]["paper_id"] for c in candidates],
                 "query_rerank": [r["paper_id"] for r in rerank(query, candidates, None)]}
        if "rm3" in methods:
            fixed["rm3"] = rm3_order(query, candidates)
        pick = make_user(user, candidates)
        for method in methods:
            stats = results[method]
            query_rr = []
            if method in fixed:
                position = {pid: rank for rank, pid in enumerate(fixed[method], 1)}
                runs = [(None, position)]
            else:
                runs = []
                for options in option_sets[method]:
                    ranks = {o["option_id"]: {r["paper_id"]: i for i, r in enumerate(rerank(query, candidates, o), 1)}
                             for o in options}
                    runs.append((options, ranks))
            stats["asked"] += mean(bool(options) for options, _ in runs) if method not in fixed else 0
            for candidate in candidates:
                pid = candidate["paper"]["paper_id"]
                for options, ranks in runs:
                    if options is None:
                        rank = ranks[pid]
                        answered = False
                    else:
                        option = pick(options, candidate["paper"]) if options else None
                        rank = ranks[option["option_id"]][pid] if option else initial[pid]
                        answered = option is not None
                    weight = 1 / len(runs)
                    stats["rr"].append((1 / rank, weight))
                    query_rr.append(weight / rank)
                    stats["targets"] += weight
                    stats["improved"] += weight * (rank < initial[pid])
                    stats["worsened"] += weight * (rank > initial[pid])
                    stats["top10"] += weight * (rank <= 10)
                    stats["answered"] += weight * answered
            stats["per_query"].append(sum(query_rr) / len(candidates))
    summary = {}
    for method, stats in results.items():
        total = stats["targets"]
        summary[method] = {
            "mrr": sum(r * w for r, w in stats["rr"]) / total, "top10": stats["top10"] / total,
            "improved": stats["improved"] / total, "worsened": stats["worsened"] / total,
            "answered": stats["answered"] / total, "asked_queries": stats["asked"],
            "per_query_mrr": stats["per_query"],
        }
    return summary


def paired_bootstrap(a, b, rounds=2000, seed=0):
    """Share of bootstrap resamples where method a's mean is not above b's."""
    rng = random.Random(seed)
    n = len(a)
    worse = 0
    for _ in range(rounds):
        idx = [rng.randrange(n) for _ in range(n)]
        if sum(a[i] - b[i] for i in idx) <= 0:
            worse += 1
    return worse / rounds


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--papers", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=30)
    parser.add_argument("--split", choices=("all", "dev", "test"), default="all",
                        help="dev = even-numbered queries, test = odd-numbered queries")
    parser.add_argument("--methods", nargs="+", default=[
        "no_ask", "query_rerank", "rm3", "random_facet", "frequent", "frequent3", "cluster", "cluster3", "cluster4",
        "frequent4", "info_gain", "b-v1", "b-v2", "b-v2-always", "b-v3", "b-v4", "b-v4-wide"])
    parser.add_argument("--user", choices=("lexical", "title", "noisy", "example"), default="lexical")
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    from intentgraph.retrieval import configure_retrieval

    index = configure_retrieval(args.papers)
    queries = list(dict.fromkeys(DEFAULT_QUERIES + EXTRA_QUERIES))
    if args.split != "all":
        queries = queries[0 if args.split == "dev" else 1::2]
    summary = evaluate(queries, index, args.limit, args.methods, args.user)
    print(f"目标论文模拟：{len(queries)} 条查询（{args.split}），每条前 {args.limit} 篇依次作为目标，"
          f"模拟用户 {args.user}\n")
    print("| 方法 | 提问查询 | MRR | 目标在前十 | 上升 | 下降 | 能作答 |")
    print("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for method, item in summary.items():
        print(f"| {method} | {item['asked_queries']:.1f} | {item['mrr']:.4f} | {item['top10']:.1%} | "
              f"{item['improved']:.1%} | {item['worsened']:.1%} | {item['answered']:.1%} |")
    baselines = [m for m in summary if not m.startswith("b-v")]
    # Compare at matched option counts: b-v3 and b-v4 ask with up to 3 options, b-v4-wide with up to 4.
    narrow = {"cluster4", "frequent4"}
    for ours, excluded in (("b-v3", narrow), ("b-v4", narrow), ("b-v4-wide", set())):
        rivals = [m for m in baselines if m not in excluded]
        if ours not in summary or not rivals:
            continue
        best = max(rivals, key=lambda m: summary[m]["mrr"])
        p = paired_bootstrap(summary[ours]["per_query_mrr"], summary[best]["per_query_mrr"])
        wins = sum(a > b for a, b in zip(summary[ours]["per_query_mrr"], summary[best]["per_query_mrr"]))
        print(f"\n{ours} 对选项数不多于它的最强基线 {best}：按查询配对 bootstrap p = {p:.4f}，"
              f"{wins}/{len(summary[best]['per_query_mrr'])} 条查询 MRR 更高")
    if args.json:
        args.json.write_text(json.dumps({"queries": queries, "user": args.user, "summary": summary},
                                        ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
