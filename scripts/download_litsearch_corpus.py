"""Download pinned LitSearch shards with official LFS SHA256 verification."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
from urllib.request import Request, urlopen

REVISION = "9573fb284a1026c998df47024b888a163f0f0e25"
DATASET = "princeton-nlp/LitSearch"
ROOT = Path(__file__).resolve().parents[1]


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download_shard(record, output):
    name = Path(record["path"]).name
    target = output / name
    expected = record["lfs"]["oid"]
    if target.is_file() and target.stat().st_size == record["size"] and sha256(target) == expected:
        print(f"Verified cached: {name}", flush=True)
    else:
        url = f"https://huggingface.co/datasets/{DATASET}/resolve/{REVISION}/{record['path']}"
        request = Request(url, headers={"User-Agent": "IntentGraph-A2/1.0"})
        part = target.with_suffix(".parquet.part")
        print(f"Downloading: {name} ({record['size']:,} bytes)", flush=True)
        with urlopen(request, timeout=60) as response, part.open("wb") as stream:
            for chunk in iter(lambda: response.read(1024 * 1024), b""):
                stream.write(chunk)
        if part.stat().st_size != record["size"] or sha256(part) != expected:
            raise ValueError(f"Checksum or size mismatch: {name}")
        part.replace(target)
        print(f"Verified download: {name}", flush=True)
    return {"file": name, "size": record["size"], "sha256": expected}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", choices=("corpus_clean", "query"), default="corpus_clean")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.output is None:
        area = "data/evaluation/litsearch_source" if args.config == "query" else "data/raw/litsearch_corpus"
        args.output = ROOT / area / REVISION
    args.output.mkdir(parents=True, exist_ok=True)
    url = f"https://huggingface.co/api/datasets/{DATASET}/tree/{REVISION}/{args.config}"
    request = Request(url, headers={"User-Agent": "IntentGraph-A2/1.0"})
    with urlopen(request, timeout=30) as response:
        raw = response.read()
    records = sorted(json.loads(raw), key=lambda item: item["path"])
    count = 1 if args.config == "query" else 6
    expected = [f"{args.config}/full-{i:05d}-of-{count:05d}.parquet" for i in range(count)]
    if [item["path"] for item in records] != expected:
        raise ValueError("Unexpected pinned corpus shard list")
    (args.output / "tree.json").write_bytes(raw)
    with ThreadPoolExecutor(max_workers=3) as pool:
        files = list(pool.map(lambda record: download_shard(record, args.output), records))
    manifest = {
        "status": "complete", "dataset": DATASET, "revision": REVISION,
        "config": args.config, "expected_rows": 597 if args.config == "query" else 64183,
        "downloaded_at_utc": datetime.now(timezone.utc).isoformat(),
        "download_platform": platform.system(), "metadata_url": url,
        "tree_sha256": sha256(args.output / "tree.json"), "files": files,
    }
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"COMPLETE: {len(files)} verified shards in {args.output}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        # Redirect URLs can contain temporary signed credentials; never print them.
        print(f"FAILED: {type(error).__name__}; incomplete downloads are not a completed corpus.", flush=True)
        raise SystemExit(1)
