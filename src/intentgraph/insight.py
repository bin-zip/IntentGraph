"""B 的可解释视图：把澄清所用的论文—概念图压缩成可绘制的小图。

只读取当前候选池的标题和摘要，复用 `extract_concepts` 的原文证据；
不改变 `decide` 的结果，也不参与排序。
"""

from math import log

from .concepts import DEFAULT_PROFILE, Concept, contains, extract_concepts, tokens, vector
from .contracts import Candidate, Decision, Query

MAX_CONCEPTS = 16
MAX_PAPERS = 30
MIN_TYPED = 11
# Shared n-grams that connect papers but name no research direction.
FILLER = set("""
experimental result extensive experiment large language pre trained state art
performance approach paper propose task model data method benchmark significantly
outperform existing work recent previous different new extract structured system
not only publicly available both various several novel effective
""".split())


def _option_concepts(concepts: list[Concept], decision: Decision | None) -> dict[tuple[str, ...], str]:
    """Match each option label back to the concept node it was rendered from."""
    found = {}
    by_key = {concept.key: concept for concept in concepts}
    for option in (decision or {}).get("options", []):
        key = tokens(option["label"])
        concept = by_key.get(key) or next(
            (item for item in concepts if key in item.aliases), None)
        if concept is not None:
            found[concept.key] = option["option_id"]
    return found


def concept_map(
    query: Query, candidates: list[Candidate], decision: Decision | None = None, *,
    profile: str = DEFAULT_PROFILE, max_concepts: int = MAX_CONCEPTS,
) -> dict:
    """Return papers, concept nodes and evidence edges for a force layout.

    Concept nodes: the clarification options first, then typed research
    directions and shared multi-word phrases, ranked by document frequency and
    rarity. Phrases inside the query, ubiquitous phrases and sub-phrases of an
    already chosen node are skipped so the picture shows contrasts, not the topic.
    """
    rows = candidates[:MAX_PAPERS]
    if len(rows) < 2:
        return {"papers": [], "concepts": [], "edges": []}
    concepts, _ = extract_concepts(rows, profile)
    options = _option_concepts(concepts, decision)
    query_terms = tokens(query["text"])
    query_content = set(vector(query["text"]))
    size = len(rows)

    def eligible(concept: Concept) -> bool:
        df = len(concept.mentions)
        if concept.key in options:
            return True
        if df < 2 or df > 0.8 * size:
            return False
        if contains(query_terms, concept.key) or set(concept.key) <= set(query_terms):
            return False
        if query_content and query_content <= set(concept.key):
            return False
        if not concept.roles and (len(concept.key) < 2 or df < 3 or set(concept.key) & FILLER):
            return False
        return any(word.isalpha() and len(word) > 2 for word in concept.key)

    def score(concept: Concept) -> float:
        df = len(concept.mentions)
        titles = sum(mention.weight == 1.0 for mention in concept.mentions.values())
        typed = 2.0 if concept.roles else 1.0
        return (10.0 if concept.key in options else 0.0) + typed * (df + titles) * log(1 + size / df)

    chosen: list[Concept] = []
    ranked = sorted(filter(eligible, concepts), key=lambda c: (-score(c), c.key))
    # Typed research directions first; plain shared phrases only fill a sparse map.
    passes = ((lambda c: bool(c.roles) or c.key in options, max_concepts),
              (lambda c: not c.roles, MIN_TYPED))
    for wanted, limit in passes:
        for concept in ranked:
            if not wanted(concept) or concept in chosen:
                continue
            if len(chosen) >= limit and concept.key not in options:
                continue
            if any(contains(item.key, concept.key) or contains(concept.key, item.key) for item in chosen) \
                    and concept.key not in options:
                continue
            chosen.append(concept)

    papers = [{
        "paper_id": row["paper"]["paper_id"], "title": row["paper"]["title"],
        "initial_rank": row["initial_rank"],
    } for row in rows]
    nodes, edges = [], []
    for number, concept in enumerate(chosen):
        concept_id = f"c{number}"
        role = concept.roles.most_common(1)[0][0] if concept.roles else None
        nodes.append({
            "concept_id": concept_id, "label": concept.label, "role": role,
            "papers": len(concept.mentions), "option_id": options.get(concept.key),
        })
        for index, mention in sorted(concept.mentions.items()):
            edges.append({
                "paper_id": rows[index]["paper"]["paper_id"], "concept_id": concept_id,
                "field": mention.evidence["field"], "quote": mention.evidence["quote"],
                "weight": round(mention.weight, 4),
            })
    return {"papers": papers, "concepts": nodes, "edges": edges}
