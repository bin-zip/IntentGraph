"""Render a quality–interaction plot from a B scoring artifact."""

import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scores", required=True, type=Path)
    parser.add_argument("--curve", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    import matplotlib.pyplot as plt
    from matplotlib.ticker import PercentFormatter

    report = json.loads(args.scores.read_text(encoding="utf-8"))
    curve = json.loads(args.curve.read_text(encoding="utf-8"))
    names = {
        "no_ask": ("Direct retrieval", "#66728b", (8, 6)),
        "semantic_only": ("Text only", "#bd722b", (8, -16)),
        "selective": ("Graph + threshold", "#166463", (8, 8)),
    }
    counts = report["summary"]["selective"]
    points = sorted({(x["ask_rate"], x["mean_delta"]) for x in curve["curve"]})
    fig, (quality, sweep) = plt.subplots(1, 2, figsize=(10.4, 4.1))
    for axis in (quality, sweep):
        axis.set_axisbelow(True)
        axis.grid(axis="y", color="#e0e5ea", linewidth=0.8)
        axis.spines[["top", "right"]].set_visible(False)
        axis.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
        axis.set_xlabel("Share of queries asked")
    for name, (label, color, offset) in names.items():
        row = report["summary"][name]
        x = row["ask_count"] / row["total"]
        y = row["paired_ndcg_at_10"]
        quality.scatter(x, y, s=56, color=color, zorder=3)
        quality.annotate(label, (x, y), xytext=offset, textcoords="offset points", color=color)
    quality.set_xlim(-0.018, max(x for x, _ in points) + 0.19)
    quality.set_ylim(
        report["summary"]["no_ask"]["paired_ndcg_at_10"] - 0.045,
        max(report["summary"][name]["paired_ndcg_at_10"] for name in names) + 0.055,
    )
    quality.set_ylabel("Paired nDCG@10 in the fixed pool")
    quality.set_title("Method comparison", loc="left", fontweight="bold")
    sweep.plot(*zip(*points), marker="o", linewidth=2, color="#166463")
    sweep.axhline(0, color="#969fab", linewidth=0.9)
    sweep.set_xlim(-0.018, max(x for x, _ in points) + 0.018)
    sweep.set_ylabel("Mean nDCG@10 change vs direct retrieval")
    sweep.set_title("Development threshold sweep", loc="left", fontweight="bold")
    fig.suptitle("IntentGraph clarification on development queries", x=0.08, ha="left",
                 y=0.99, fontsize=14, fontweight="bold")
    fig.text(0.08, 0.025,
             f"arXiv snapshot · {counts['total']} queries · {counts['paired_scored']} scoreable · "
             "lexical reranking proxy and scripted answers", color="#465567", fontsize=9)
    fig.tight_layout(rect=(0, 0.07, 1, 0.90))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.output, dpi=200, bbox_inches="tight", facecolor="white")


if __name__ == "__main__":
    main()
