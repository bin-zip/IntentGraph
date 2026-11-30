"""C: deterministic, candidate-local TF-IDF reranking; no external model or labels."""

from collections import Counter
from math import isfinite, log, sqrt
import re

from .contracts import Candidate, Option, Query, RankedPaper

CONFIG = {
    "version": "c-tfidf-v1", "query_weight": 0.35, "intent_weight": 0.65,
    "title_weight": 2, "tie_break": "initial_rank", "fit_scope": "candidate_pool",
}
STOPWORDS = frozenset("a an and are as at be by for from in is it of on or that the this to with".split())


def _text(value, name, *, nonempty=False):
    if not isinstance(value, str) or (nonempty and not value.strip()):
        raise ValueError(f"{name} must be {'nonempty ' if nonempty else ''}text")


def validate_inputs(query: Query, candidates: list[Candidate]) -> None:
    """Validate the public contract, rejecting accidental hidden fields."""
    if not isinstance(query, dict) or set(query) != {"query_id", "text"}:
        raise ValueError("query requires exactly query_id and text")
    for key, value in query.items():
        _text(value, key, nonempty=True)
    if not isinstance(candidates, list):
        raise ValueError("candidates must be a list")
    seen = set()
    for rank, candidate in enumerate(candidates, 1):
        if not isinstance(candidate, dict) or set(candidate) != {"paper", "initial_rank", "retrieval_score"}:
            raise ValueError("invalid candidate fields")
        paper = candidate["paper"]
        if not isinstance(paper, dict) or set(paper) != {"paper_id", "title", "abstract", "source"}:
            raise ValueError("invalid paper fields")
        for key, value in paper.items():
            _text(value, key, nonempty=(key == "paper_id"))
        if paper["paper_id"] in seen:
            raise ValueError("paper IDs must be unique")
        seen.add(paper["paper_id"])
        score = candidate["retrieval_score"]
        if type(candidate["initial_rank"]) is not int or candidate["initial_rank"] != rank:
            raise ValueError("initial ranks must be consecutive and ordered")
        if type(score) not in (int, float) or not isfinite(score):
            raise ValueError("retrieval scores must be finite numbers")


def validate_option(option: Option, candidates: list[Candidate]) -> None:
    if not isinstance(option, dict) or set(option) != {"option_id", "label", "intent_text", "evidence"}:
        raise ValueError("invalid option fields")
    for key in ("option_id", "label", "intent_text"):
        _text(option[key], key, nonempty=True)
    if not isinstance(option["evidence"], list) or not option["evidence"]:
        raise ValueError("option requires evidence")
    papers = {row["paper"]["paper_id"]: row["paper"] for row in candidates}
    for evidence in option["evidence"]:
        if not isinstance(evidence, dict) or set(evidence) != {"paper_id", "field", "quote"}:
            raise ValueError("invalid evidence fields")
        for key, value in evidence.items():
            _text(value, key, nonempty=True)
        paper = papers.get(evidence["paper_id"])
        field = evidence["field"]
        if paper is None or field not in ("title", "abstract") or evidence["quote"] not in paper[field]:
            raise ValueError("evidence must be a verbatim quote from the current candidate pool")


def _terms(text):
    return [term for term in re.findall(r"[^\W_]+", text.casefold()) if term not in STOPWORDS]


def _unit_vector(counts, idf):
    vector = {term: (1 + log(count)) * idf[term] for term, count in counts.items() if term in idf}
    norm = sqrt(sum(value * value for value in vector.values()))
    return {term: value / norm for term, value in vector.items()} if norm else {}


def rerank(query: Query, candidates: list[Candidate], option: Option | None) -> list[RankedPaper]:
    """Keep every candidate once. None is query-only reranking, NOT the skip branch.

    IDF is fitted only on the same candidate texts for every policy. Both the
    original query (35%) and supplied intent_text (65%) contribute. Evidence is
    checked, never used as an artificial bonus for representative papers.
    """
    validate_inputs(query, candidates)
    if option is not None:
        validate_option(option, candidates)
    if not candidates:
        return []
    documents = []
    for row in candidates:
        paper = row["paper"]
        counts = Counter(_terms(paper["title"]) * CONFIG["title_weight"])
        counts.update(_terms(paper["abstract"]))
        documents.append(counts)
    frequencies = Counter(term for document in documents for term in document)
    idf = {term: 1 + log((len(documents) + 1) / (frequency + 1)) for term, frequency in frequencies.items()}
    original = _unit_vector(Counter(_terms(query["text"])), idf)
    intent = _unit_vector(Counter(_terms(option["intent_text"])), idf) if option else original
    scored = []
    for row, counts in zip(candidates, documents):
        vector = _unit_vector(counts, idf)
        topic_score = sum(weight * vector.get(term, 0.0) for term, weight in original.items())
        intent_score = sum(weight * vector.get(term, 0.0) for term, weight in intent.items())
        score = CONFIG["query_weight"] * topic_score + CONFIG["intent_weight"] * intent_score
        scored.append((score, row["initial_rank"], row["paper"]["paper_id"]))
    return [{"paper_id": pid, "score": score} for score, _, pid in sorted(scored, key=lambda x: (-x[0], x[1]))]
