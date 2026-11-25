"""下载并审计小规模真实语料切片。标准库，无 GPU、模型或查询标签。"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import re
import sys
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from intentgraph.data_prep import DATASET, normalize_rows, validate_page


def save_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def fetch_json(url, output_path):
    request = Request(url, headers={"User-Agent": "IntentGraph-A1/1.0"})
    with urlopen(request, timeout=45) as response:
        raw = response.read()
        revision = response.headers.get("x-revision")
    output_path.write_bytes(raw)
    return json.loads(raw), revision


def prepare(output, limit):
    raw_dir = output / "raw"
    raw_dir.mkdir()
    metadata_url = f"https://huggingface.co/api/datasets/{DATASET}"
    metadata, _ = fetch_json(metadata_url, raw_dir / "hub_metadata.json")
    revision = metadata["sha"]
    if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Hub metadata has no valid revision SHA")
    print(f"Dataset revision: {revision}", flush=True)
    entries = []
    requests = [{"url": metadata_url, "raw_file": "raw/hub_metadata.json"}]
    total = None
    schema = None
    while len(entries) < limit:
        offset = len(entries)
        length = min(20, limit - offset)
        params = {"dataset": DATASET, "config": "corpus_clean", "split": "full",
                  "offset": offset, "length": length}
        url = "https://datasets-server.huggingface.co/rows?" + urlencode(params)
        relative_path = f"raw/rows_{offset:06d}.json"
        page, page_revision = fetch_json(url, output / relative_path)
        total = validate_page(page, page_revision, revision, offset, length, total)
        if schema is not None and schema != page["features"]:
            raise ValueError("Schema changed between pages")
        schema = page["features"]
        requests.append({"url": url, "raw_file": relative_path, "x_revision": page_revision})
        entries.extend(page["rows"])
        print(f"Received {len(entries)} / {limit} rows (corpus total: {total})", flush=True)
        if len(entries) >= total:
            break
    papers, citations, quality = normalize_rows(entries, revision)
    for name, values in (("papers.jsonl", papers), ("citations.jsonl", citations)):
        with (output / name).open("w", encoding="utf-8", newline="\n") as stream:
            for value in values:
                stream.write(json.dumps(value, ensure_ascii=False) + "\n")
    save_json(output / "schema.json", schema)
    checksums = {
        path.relative_to(output).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(output.rglob("*")) if path.is_file()
    }
    summary = {
        "status": "complete", "dataset": DATASET, "config": "corpus_clean", "split": "full",
        "revision": revision, "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "python_version": platform.python_version(), "corpus_rows_reported": total,
        "requested_rows": limit, "selection": "first N rows in viewer order; development smoke sample only",
        "quality": quality, "requests": requests, "sha256": checksums,
        "limitations": [
            "Not a random or representative sample; not a formal retrieval evaluation corpus.",
            "Viewer follows current data; each response x-revision was checked against the Hub SHA.",
            "Old revisions are reproducible from saved responses, not guaranteed by a later viewer request.",
            "full_paper is ignored; it may remain in raw API responses but is not an algorithm input.",
            "No query gold IDs, user targets or relevance labels were downloaded.",
            "Citation IDs outside this sample are retained, but their target papers are not downloaded.",
        ],
    }
    save_json(output / "summary.json", summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=100, help="First N rows, 1-500 (default: 100)")
    args = parser.parse_args()
    if not 1 <= args.limit <= 500:
        parser.error("--limit must be between 1 and 500; this tool is for initial inspection")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    output = ROOT / "data" / "processed" / "litsearch_sample" / stamp
    output.mkdir(parents=True, exist_ok=False)
    print(f"Output directory: {output}", flush=True)
    try:
        summary = prepare(output, args.limit)
    except Exception as error:
        save_json(output / "failure.json", {"status": "failed", "error_type": type(error).__name__,
                                           "message": str(error)})
        print(f"FAILED: {type(error).__name__}: {error}", file=sys.stderr)
        return 1
    quality = summary["quality"]
    print(f"COMPLETE: {quality['unique_papers']} unique papers")
    print(f"Blank titles: {quality['blank_titles_in_unique_papers']}; blank abstracts: {quality['blank_abstracts_in_unique_papers']}")
    print(f"Citation edges: {quality['citation_edges']}; within sample: {quality['citation_edges_within_sample']}")
    print(f"Summary: {output / 'summary.json'}")
    print("This is a development sample, not an evaluation result.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
