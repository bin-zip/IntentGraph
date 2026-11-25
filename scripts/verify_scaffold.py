"""标准库骨架检查：只检查语法、文档和模拟接口一致性，不评价算法。"""

import ast
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.dont_write_bytecode = True

from intentgraph.contracts import (  # noqa: E402
    Candidate, Choice, Decision, Evidence, Option, Paper, Query, RankedPaper,
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def keys_match(value, contract):
    require(set(value) == set(contract.__annotations__), f"Fields mismatch: {contract.__name__}")


def main():
    for name in ("README.md", "PLAN.md", "PLAN_A.md", "PLAN_B.md", "PLAN_C.md", "docs/INTERFACES.md"):
        require((ROOT / name).is_file(), f"Missing: {name}")
    for path in ROOT.rglob("*.py"):
        ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    data = json.loads((ROOT / "examples/flow.json").read_text(encoding="utf-8"))
    require(data["synthetic"] is True, "Fixture must be marked synthetic")
    keys_match(data["query"], Query)
    papers = {}
    for rank, candidate in enumerate(data["candidates"], 1):
        keys_match(candidate, Candidate)
        paper = candidate["paper"]
        keys_match(paper, Paper)
        require(paper["paper_id"] not in papers, "Duplicate candidate")
        require(candidate["initial_rank"] == rank, "Initial ranks must be contiguous")
        papers[paper["paper_id"]] = paper
    decision = data["decision"]
    keys_match(decision, Decision)
    require(decision["ask"] and decision["question"], "Expected asking fixture")
    require(2 <= len(decision["options"]) <= 3, "Expected 2-3 options")
    option_ids = set()
    for option in decision["options"]:
        keys_match(option, Option)
        require(option["option_id"] not in option_ids, "Duplicate option")
        option_ids.add(option["option_id"])
        require(bool(option["evidence"]), "Missing option evidence")
        for evidence in option["evidence"]:
            keys_match(evidence, Evidence)
            require(evidence["field"] in ("title", "abstract"), "Unknown evidence field")
            source = papers[evidence["paper_id"]][evidence["field"]]
            require(bool(evidence["quote"]) and evidence["quote"] in source, "Quote not in source")
    keys_match(data["choice"], Choice)
    require(data["choice"]["action"] == "select", "Expected select fixture")
    require(data["choice"]["option_id"] in option_ids, "Unknown selected option")
    for ranked in data["ranking"]:
        keys_match(ranked, RankedPaper)
    final_ids = [item["paper_id"] for item in data["ranking"]]
    require(len(final_ids) == len(papers) and set(final_ids) == set(papers), "Ranking changes candidate pool")
    print("PASS: framework files, Python syntax and synthetic interface fixture")
    print("NOT TESTED: real data, retrieval, clarification, ranking, metrics or UI")


if __name__ == "__main__":
    main()
