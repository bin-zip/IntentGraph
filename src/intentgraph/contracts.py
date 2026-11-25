"""共享接口 v0.1；字段语义及约束见 docs/INTERFACES.md。"""

from typing import Literal, TypedDict


class Query(TypedDict):
    query_id: str
    text: str


class Paper(TypedDict):
    paper_id: str
    title: str
    abstract: str
    source: str


class Candidate(TypedDict):
    paper: Paper
    initial_rank: int
    retrieval_score: float


class Evidence(TypedDict):
    paper_id: str
    field: Literal["title", "abstract"]
    quote: str


class Option(TypedDict):
    option_id: str
    label: str
    intent_text: str
    evidence: list[Evidence]


class Decision(TypedDict):
    ask: bool
    question: str
    options: list[Option]
    reason: str
    scores: dict[str, float]


class Choice(TypedDict):
    action: Literal["select", "skip", "overview"]
    option_id: str | None


class RankedPaper(TypedDict):
    paper_id: str
    score: float
