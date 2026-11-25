"""A 负责：真实数据检索入口，待实现。"""

from .contracts import Candidate, Query


def retrieve(query: Query, limit: int = 30) -> list[Candidate]:
    raise NotImplementedError("A：请接入固定语料及基础检索，当前无真实检索实现。")
