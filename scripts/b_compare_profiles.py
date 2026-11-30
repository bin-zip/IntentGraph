"""并排比较 B 的 b-v1 与 b-v2：同一检索候选上，哪些查询提问、给出什么选项。

只读取公开论文文件，不读评测标签，结果仅供人工检查选项可读性，不是质量评分。

    python scripts/b_compare_profiles.py --papers data/processed/demo_corpus/papers.jsonl
"""

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from intentgraph.clarification import ASK_THRESHOLD, analyze  # noqa: E402
from intentgraph.retrieval import configure_retrieval  # noqa: E402

QUERIES = (
    "model compression", "language model compression", "retrieval augmented generation",
    "hallucination in large language models", "machine translation", "question answering",
    "text summarization", "named entity recognition", "knowledge distillation", "code generation",
    "sentiment analysis", "dialogue systems", "prompt learning", "information extraction",
    "federated learning", "data augmentation", "instruction tuning", "low resource languages",
    "adversarial attacks on NLP models", "privacy in language models", "reinforcement learning",
    "graph neural networks", "speech recognition", "multimodal large language models",
)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--papers", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=30)
    parser.add_argument("--query", action="append", help="repeat to replace the default query list")
    args = parser.parse_args()
    index = configure_retrieval(args.papers)
    asked = {"b-v1": 0, "b-v2": 0}
    queries = args.query or QUERIES
    print("| 查询 | b-v1 选项 | b-v2 选项 |\n| --- | --- | --- |")
    for number, text in enumerate(queries):
        query = {"query_id": f"compare-{number}", "text": text}
        candidates = index.retrieve(query, args.limit)
        cells = []
        for profile in ("b-v1", "b-v2"):
            proposal = analyze(query, candidates, profile=profile)
            ask = bool(proposal.options) and proposal.scores["ask_score"] >= ASK_THRESHOLD
            asked[profile] += ask
            cells.append(" / ".join(option["label"] for option in proposal.options) if ask else "（不提问）")
        print(f"| {text} | {cells[0]} | {cells[1]} |")
    print(f"\n提问次数：b-v1 {asked['b-v1']}/{len(queries)}，b-v2 {asked['b-v2']}/{len(queries)}")


if __name__ == "__main__":
    main()
