"""B 负责：局部图、意图发现与提问决策，待实现。"""

from .contracts import Candidate, Decision, Query


def decide(
    query: Query, candidates: list[Candidate], policy: str = "selective"
) -> Decision:
    raise NotImplementedError("B：请实现有文献依据的澄清决策，当前无算法实现。")
