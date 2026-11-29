"""Build development candidates from public arXiv metadata; no labels are used."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import sleep
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from intentgraph.concepts import cosine, text_vectors, vector, weighted

TOPICS = {
    "compression": 'ti:"model compression" OR ti:"neural network compression"',
    "federated": 'ti:"federated learning" AND (cat:cs.LG OR cat:cs.CR)',
    "retrieval": 'ti:"retrieval augmented generation" AND (cat:cs.CL OR cat:cs.IR)',
}
QUERIES = {
    "compression": [
        "neural network compression",
        "neural network compression with pruning",
        "neural network compression with quantization",
    ],
    "federated": [
        "federated learning",
        "federated learning with differential privacy",
        "federated learning with robust aggregation",
    ],
    "retrieval": [
        "retrieval augmented generation",
        "retrieval augmented generation for chemistry",
        "graph retrieval augmented generation",
    ],
}
NS = {"a": "http://www.w3.org/2005/Atom"}


def download(topic: str, target: Path) -> None:
    query = urlencode({
        "search_query": TOPICS[topic], "start": 0, "max_results": 40,
        "sortBy": "relevance", "sortOrder": "descending",
    })
    request = Request("https://export.arxiv.org/api/query?" + query,
                      headers={"User-Agent": "IntentGraph research prototype/0.1"})
    with urlopen(request, timeout=30) as response:
        raw = response.read()
    if not ElementTree.fromstring(raw).findall("a:entry", NS):
        raise ValueError(f"No papers returned for {topic}")
    target.write_bytes(raw)


def papers_from_xml(raw: bytes) -> list[dict]:
    papers = {}
    for entry in ElementTree.fromstring(raw).findall("a:entry", NS):
        link = entry.findtext("a:id", namespaces=NS)
        if not link or "arxiv.org/abs/" not in link:
            continue
        paper_id = "arxiv:" + link.rsplit("/", 1)[-1]
        papers[paper_id] = {
            "paper_id": paper_id, "title": entry.findtext("a:title", default="", namespaces=NS),
            "abstract": entry.findtext("a:summary", default="", namespaces=NS),
            "source": link.replace("http:", "https:", 1),
        }
    return list(papers.values())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True, help="Directory of cached arXiv XML")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--limit", type=int, default=30)
    args = parser.parse_args()
    if args.limit <= 0:
        parser.error("--limit must be positive")
    args.snapshot.mkdir(parents=True, exist_ok=True)
    cases = []
    digests = {}
    for topic, texts in QUERIES.items():
        cache = args.snapshot / f"{topic}.xml"
        if not cache.is_file():
            download(topic, cache)
            sleep(3)
        raw = cache.read_bytes()
        digests[topic] = sha256(raw).hexdigest()
        papers = papers_from_xml(raw)
        if not papers:
            raise ValueError(f"Empty corpus for {topic}")
        docs, idf = text_vectors([{"paper": paper} for paper in papers])
        for index, query_text in enumerate(texts, 1):
            query_vector = weighted(vector(query_text), idf)
            similarities = [cosine(query_vector, doc) for doc in docs]
            positions = sorted(range(len(docs)), key=lambda i: (-similarities[i], i))[:args.limit]
            candidates = [
                {"paper": papers[position], "initial_rank": rank,
                 "retrieval_score": similarities[position]}
                for rank, position in enumerate(positions, 1)
            ]
            cases.append({
                "query": {"query_id": f"{topic}-{index}", "text": query_text},
                "candidates": candidates,
            })

    cases.append({
        "query": {"query_id": "compression-thin-pool", "text": QUERIES["compression"][0]},
        "candidates": cases[0]["candidates"][:1],
    })
    artifact = {
        "schema_version": "0.1", "source": "arXiv Atom metadata",
        "dataset_version": "arxiv-development-" + sha256(
            json.dumps(digests, sort_keys=True).encode()
        ).hexdigest()[:12],
        "source_digests": digests,
        "retriever": "weighted TF-IDF cosine over arXiv topic snapshots",
        "cases": cases,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(artifact, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
