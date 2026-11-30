"""Acemap live search adapter; retain API order and never invent missing abstracts."""
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from uuid import uuid4
import json

from intentgraph.clarification import decide

ENDPOINT = "https://acemap.info/api/v1/work/search"


class AcemapBackend:
    mode = "acemap"
    label = "Acemap 在线搜索 · 需要联网，结果可能随时间变化"
    dataset_version = "acemap-live"
    pools_sha256 = None
    retrieval_profile = "acemap-api-order-v1"
    examples = [
        {"label": "模型压缩", "text": "language model compression"},
        {"label": "检索增强生成", "text": "retrieval augmented generation"},
        {"label": "太阳能", "text": "solar energy"},
    ]

    def __init__(self, limit=30):
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("Acemap candidate limit must be between 1 and 100")
        self.limit = limit
        self.retrieval_metadata = {
            "provider": "Acemap", "endpoint": ENDPOINT, "page": 1, "order": "desc",
            "requested_size": limit, "score_semantics": "API score unavailable; zero is a contract placeholder",
        }

    def query(self, text):
        return {"query_id": "acemap-" + uuid4().hex, "text": text}

    def retrieve(self, query):
        url = ENDPOINT + "?" + urlencode({"keyword": query["text"], "order": "desc", "page": 1, "size": self.limit})
        request = Request(url, headers={"User-Agent": "IntentGraph/1.0", "Accept": "application/json"})
        try:
            with urlopen(request, timeout=15) as response:
                raw = response.read(5 * 1024 * 1024 + 1)
        except HTTPError as error:
            raise ValueError(f"Acemap 在线搜索失败（HTTP {error.code}），请稍后重试或切换本地论文库。") from None
        except (URLError, TimeoutError, OSError):
            raise ValueError("无法连接 Acemap，请检查网络后重试，或切换本地论文库。") from None
        if len(raw) > 5 * 1024 * 1024:
            raise ValueError("Acemap 返回内容过大，请减少候选数量后重试。")
        try:
            data = json.loads(raw)
        except (ValueError, UnicodeDecodeError):
            raise ValueError("Acemap 未返回有效的论文数据，请稍后重试。") from None
        if not isinstance(data, dict) or not isinstance(data.get("results"), list):
            raise ValueError("Acemap 响应格式发生变化，无法读取论文结果。")
        candidates, seen_ids, seen_dois = [], set(), set()
        for row in data["results"][:self.limit]:
            if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not row["id"].strip():
                raise ValueError("Acemap 论文缺少有效标识，无法建立候选池。")
            pid = "acemap:" + row["id"].strip()
            doi = row.get("doi") if isinstance(row.get("doi"), str) else ""
            doi = doi.strip().removeprefix("https://doi.org/").removeprefix("http://doi.org/")
            if pid in seen_ids or (doi and doi.casefold() in seen_dois):
                continue
            seen_ids.add(pid)
            if doi:
                seen_dois.add(doi.casefold())
            title = row.get("title") or row.get("display_name") or ""
            abstract = row.get("abstract") or ""
            if not isinstance(title, str) or not isinstance(abstract, str):
                raise ValueError("Acemap 标题或摘要格式不符合预期。")
            location = row.get("primary_location") or {}
            landing = location.get("landing_page_url") if isinstance(location, dict) else None
            source = "https://doi.org/" + doi if doi.startswith("10.") else landing
            if not isinstance(source, str) or urlsplit(source).scheme not in ("https", "http"):
                source = "Acemap"
            candidates.append({
                "paper": {"paper_id": pid, "title": title, "abstract": abstract, "source": source},
                "initial_rank": len(candidates) + 1, "retrieval_score": 0.0,
            })
        return candidates

    def decide(self, query, candidates, policy):
        return decide(query, candidates, policy)
