"""C 负责：原查询与确认意图的统一重排，待实现。"""

from .contracts import Candidate, Option, Query, RankedPaper


def rerank(
    query: Query, candidates: list[Candidate], option: Option | None
) -> list[RankedPaper]:
    raise NotImplementedError("C：请实现统一重排器，当前没有计算任何真实排序。")
