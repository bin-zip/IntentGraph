"""A1：规范化 LitSearch 语料切片，保留原文与引用来源，不读取查询标签。"""

DATASET = "princeton-nlp/LitSearch"
USED_FIELDS = {"corpusid", "title", "abstract", "citations"}


def corpus_id(value):
    if type(value) is not int or value < 0:
        raise ValueError("corpusid/citation ID must be a non-negative integer")
    return f"litsearch:{value}"


def normalize_rows(entries, revision):
    """返回 Paper 列表、独立引用记录及样本质量统计。"""
    papers = {}
    citations = {}
    duplicates = 0
    nulls = {"title": 0, "abstract": 0, "citations": 0}
    input_rows = 0
    for input_rows, entry in enumerate(entries, 1):
        if USED_FIELDS.intersection(entry.get("truncated_cells", [])):
            raise ValueError("A required field was truncated by the viewer; stop instead of treating it as complete")
        row = entry["row"]
        missing = USED_FIELDS.difference(row)
        if missing:
            raise ValueError(f"Missing required fields: {sorted(missing)}")
        paper_id = corpus_id(row["corpusid"])
        text = {}
        for field in ("title", "abstract"):
            value = row[field]
            if value is None:
                nulls[field] += 1
                value = ""
            if not isinstance(value, str):
                raise ValueError(f"{paper_id}: {field} must be string or null")
            text[field] = value  # 不 strip、不替换 HTML 实体、不自动修正文案。
        refs = row["citations"]
        if refs is None:
            nulls["citations"] += 1
            refs = []
        if not isinstance(refs, list):
            raise ValueError(f"{paper_id}: citations must be a list or null")
        refs = list(dict.fromkeys(corpus_id(value) for value in refs))
        paper = {
            "paper_id": paper_id,
            **text,
            "source": f"https://huggingface.co/datasets/{DATASET}/tree/{revision}",
        }
        if paper_id in papers:
            if papers[paper_id] != paper or citations[paper_id]["cited_paper_ids"] != refs:
                raise ValueError(f"Conflicting duplicate corpusid: {paper_id}")
            duplicates += 1
            continue
        papers[paper_id] = paper
        citations[paper_id] = {
            "paper_id": paper_id,
            "source_row_index": entry["row_idx"],
            "cited_paper_ids": refs,
        }
    all_ids = set(papers)
    total_refs = sum(len(item["cited_paper_ids"]) for item in citations.values())
    internal_refs = sum(
        ref in all_ids for item in citations.values() for ref in item["cited_paper_ids"]
    )
    quality = {
        "input_rows": input_rows,
        "unique_papers": len(papers),
        "identical_duplicate_rows_removed": duplicates,
        "null_fields_in_input": nulls,
        "blank_titles_in_unique_papers": sum(not p["title"].strip() for p in papers.values()),
        "blank_abstracts_in_unique_papers": sum(not p["abstract"].strip() for p in papers.values()),
        "papers_with_citations": sum(bool(c["cited_paper_ids"]) for c in citations.values()),
        "citation_edges": total_refs,
        "citation_edges_within_sample": internal_refs,
        "citation_edges_outside_sample": total_refs - internal_refs,
    }
    return list(papers.values()), list(citations.values()), quality


def validate_page(page, response_revision, revision, offset, length, total_rows=None):
    """拒绝缓存版本不一致、部分响应以及缺页，避免拼接不同数据版本。"""
    if response_revision != revision:
        raise ValueError("Viewer x-revision differs from Hub revision (or is missing); retry later")
    if page.get("partial") is not False:
        raise ValueError("Viewer response is partial or has no completion flag")
    total = page["num_rows_total"]
    if type(total) is not int or total < 0:
        raise ValueError("Invalid total row count")
    if total_rows is not None and total_rows != total:
        raise ValueError("Total row count changed between pages")
    rows = page["rows"]
    expected = list(range(offset, min(offset + length, total)))
    if [row["row_idx"] for row in rows] != expected:
        raise ValueError("Missing, repeated or unexpected row indices")
    features = {feature["name"] for feature in page["features"]}
    if not USED_FIELDS.issubset(features):
        raise ValueError("Unexpected corpus schema")
    return total
