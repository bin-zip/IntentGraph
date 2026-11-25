"""A 负责：独立评测。按接口文档实现并用可手算样例验证。"""


def ndcg_at_k(
    ranking: list[str], relevance: dict[str, int], k: int = 10
) -> float | None:
    """relevance 覆盖固定池；缺标签报错；IDCG=0 时返回 None。"""
    raise NotImplementedError("A：指标尚未实现，不能将骨架检查当作正式评测。")
