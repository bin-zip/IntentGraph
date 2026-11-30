"""C-owned adapters: explicit synthetic fixtures or agreed A/B module calls."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from uuid import uuid4

from intentgraph.reranking import validate_inputs
from app.workflow import direct_decision


class FixtureBackend:
    """Only replay named interface scenarios. Never simulate general retrieval."""
    mode = "synthetic"
    pools_sha256 = None
    retrieval_profile = None
    label = "模拟开发样例 · 论文、问题与初始分数均为人工构造"

    def __init__(self, path):
        raw = Path(path).read_bytes()
        self.fixture = json.loads(raw.decode("utf-8"))
        if self.fixture.get("synthetic") is not True:
            raise ValueError("fixture must be explicitly marked synthetic")
        self.dataset_version = "synthetic-flow-" + sha256(raw).hexdigest()[:12]
        self.examples = [
            {"label": "模糊需求", "text": self.fixture["query"]["text"]},
            {"label": "明确需求", "text": "Model compression for reducing inference latency"},
            {"label": "先看全貌", "text": "Overview of model compression"},
            {"label": "空结果", "text": "No matching papers (synthetic example)"},
        ]

    def query(self, text):
        return {"query_id": "local-" + uuid4().hex, "text": text}

    def retrieve(self, query):
        texts = [example["text"] for example in self.examples]
        if query["text"] not in texts:
            raise ValueError("模拟模式只支持页面上的四个预设示例；自由检索需接入 A/B 模块与真实论文。")
        return [] if query["text"] == texts[3] else deepcopy(self.fixture["candidates"])

    def decide(self, query, candidates, policy):
        if query["text"] != self.examples[0]["text"]:
            return direct_decision("模拟场景：需求已明确或希望先看全貌，保留原始顺序。")
        decision = deepcopy(self.fixture["decision"])
        decision["reason"] = "模拟问题：复用仓库接口样例，不代表 B 算法的运行输出。"
        return decision


class ModuleBackend:
    """Read only public inputs. No evaluation labels or hidden user goals."""
    def __init__(self, *, papers=None, pool=None, limit=30, profile=None):
        from intentgraph.clarification import decide
        self._decide = decide
        self.limit = limit
        self.pools_sha256 = None
        self.retrieval_profile = None
        if pool is not None:
            if profile is not None:
                raise ValueError("固定候选池保留生成时的检索配置。")
            directory = Path(pool)
            manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
            raw = (directory / "pools.jsonl").read_bytes()
            digest = sha256(raw).hexdigest()
            if manifest.get("status") != "complete" or manifest.get("pools_sha256") != digest:
                raise ValueError("固定候选池不完整，或与 manifest 校验值不一致。")
            rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
            if [row["query"]["query_id"] for row in rows] != manifest.get("query_ids"):
                raise ValueError("固定池的查询 ID 与 manifest 不一致。")
            self._pools = {}
            seen_ids = set()
            for row in rows:
                validate_inputs(row["query"], row["candidates"])
                query = row["query"]
                if query["text"] in self._pools or query["query_id"] in seen_ids:
                    raise ValueError("固定池包含重复查询文本或 ID，无法唯一匹配。")
                seen_ids.add(query["query_id"])
                self._pools[query["text"]] = deepcopy(row)
            self.mode = "frozen_pool"
            self.label = "真实固定候选池 · 候选来自缓存，澄清与重排实时计算"
            self.pools_sha256 = digest
            self.retrieval_profile = manifest.get("config", {}).get("version")
            self.dataset_version = "frozen-pool-" + digest
            self.examples = [{"label": row["query"]["query_id"], "text": row["query"]["text"]} for row in rows]
        else:
            from intentgraph import retrieval
            configure = getattr(retrieval, "configure_retrieval", None)
            if configure is None:
                raise ValueError("当前分支仍是 A 的接口占位。请先由小组同步 A/B 实现；本地试用请加 --demo。")
            index = configure(papers, profile=profile or "bm25-v1")
            self._retrieve = index.retrieve
            self.retrieval_profile = index.config["version"]
            self.mode = "local_corpus"
            self.label = f"本地真实论文库 · {self.retrieval_profile}"
            self.dataset_version = "corpus-" + index.corpus_sha256
            self.examples = [
                {"label": "强化学习", "text": "reinforcement learning"},
                {"label": "注意力机制", "text": "transformer attention"},
                {"label": "模型压缩", "text": "Research on model compression"},
            ]

    def query(self, text):
        if self.mode == "frozen_pool":
            if text not in self._pools:
                raise ValueError("固定池模式仅支持该版本中的原始查询，请选择已有任务。")
            return deepcopy(self._pools[text]["query"])
        return {"query_id": "local-" + uuid4().hex, "text": text}

    def retrieve(self, query):
        if self.mode == "frozen_pool":
            return deepcopy(self._pools[query["text"]]["candidates"])
        return self._retrieve(query, self.limit)

    def decide(self, query, candidates, policy):
        return self._decide(query, candidates, policy)
