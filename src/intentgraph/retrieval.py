"""A2：固定论文语料上的 BM25 检索，无网络、模型或评测标签。"""

from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import re

from .contracts import Candidate, Paper, Query

CONFIG = {
    "version": "bm25-v1", "k1": 1.2, "b": 0.75,
    "fields": ["title", "abstract"], "tokenizer": "lowercase ASCII [a-z0-9]+",
    "query_terms": "unique", "stopwords": "none", "stemming": "none",
    "tie_break": "paper_id ascending", "minimum_score": "strictly positive",
}


PROFILES = ("bm25-v1", "bm25-v2")

def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


class BM25Retriever:
    def __init__(self, papers: list[Paper], profile: str = "bm25-v1"):
        if profile not in PROFILES:
            raise ValueError(f"Unknown retrieval profile: {profile}")
        self.config = dict(CONFIG, fields=list(CONFIG["fields"]))
        self._tokens = tokenize
        self._query_tokens = tokenize
        if profile == "bm25-v2":
            from .text_processing import EnglishAnalyzer

            analyzer = EnglishAnalyzer()
            self._tokens = analyzer.tokens
            self._query_tokens = analyzer.query_tokens
            self.config.update(analyzer.metadata, version=profile)
        self.papers = []
        self.lengths = []
        self.postings = defaultdict(list)
        ids = set()
        for paper in papers:
            if set(paper) != set(Paper.__annotations__) or any(
                not isinstance(value, str) for value in paper.values()
            ):
                raise ValueError("Each paper must contain exactly the four string Paper fields")
            if not paper["paper_id"].strip() or paper["paper_id"] in ids:
                raise ValueError("Paper IDs must be nonempty and unique")
            ids.add(paper["paper_id"])
            counts = Counter(self._tokens(paper["title"] + " " + paper["abstract"]))
            index = len(self.papers)
            self.papers.append(dict(paper))
            self.lengths.append(sum(counts.values()))
            for term, frequency in counts.items():
                self.postings[term].append((index, frequency))
        self.average_length = sum(self.lengths) / len(self.papers) if self.papers else 0.0

    def retrieve(self, query: Query, limit: int = 30) -> list[Candidate]:
        if set(query) != set(Query.__annotations__) or any(
            not isinstance(value, str) or not value.strip() for value in query.values()
        ):
            raise ValueError("Query requires nonempty query_id and text strings")
        if type(limit) is not int or limit < 1:
            raise ValueError("limit must be a positive integer")
        scores = defaultdict(float)
        n = len(self.papers)
        k1, b = self.config["k1"], self.config["b"]
        for term in sorted(set(self._query_tokens(query["text"]))):
            posting = self.postings.get(term, [])
            if not posting:
                continue
            idf = math.log1p((n - len(posting) + 0.5) / (len(posting) + 0.5))
            for index, frequency in posting:
                norm = k1 * (1 - b + b * self.lengths[index] / self.average_length)
                scores[index] += idf * frequency * (k1 + 1) / (frequency + norm)
        ordered = sorted(scores, key=lambda i: (-scores[i], self.papers[i]["paper_id"]))[:limit]
        return [
            {"paper": dict(self.papers[i]), "initial_rank": rank, "retrieval_score": scores[i]}
            for rank, i in enumerate(ordered, 1)
        ]


_default_retriever = None


def configure_retrieval(papers_path: str | Path, profile: str = "bm25-v1") -> BM25Retriever:
    """显式读取指定语料并建索引；加载失败时清空默认索引，避免误用旧语料。"""
    global _default_retriever
    _default_retriever = None
    raw = Path(papers_path).read_bytes()
    papers = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
    index = BM25Retriever(papers, profile=profile)
    index.corpus_sha256 = hashlib.sha256(raw).hexdigest()
    _default_retriever = index
    return index


def retrieve(query: Query, limit: int = 30) -> list[Candidate]:
    if _default_retriever is None:
        raise RuntimeError("Call configure_retrieval(papers_path) before retrieve")
    return _default_retriever.retrieve(query, limit)
