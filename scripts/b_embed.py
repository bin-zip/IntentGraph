"""Encode candidate abstracts once with a pinned MiniLM ONNX model on CPU."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from urllib.request import urlopen

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
FILES = {"tokenizer.json": "tokenizer.json", "minilm.onnx": "onnx/model_quint8_avx2.onnx"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--model-cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer

    args.model_cache.mkdir(parents=True, exist_ok=True)
    for local, remote in FILES.items():
        path = args.model_cache / local
        if not path.is_file():
            url = f"https://huggingface.co/{MODEL}/resolve/{REVISION}/{remote}"
            with urlopen(url, timeout=60) as response:
                data = response.read()
            path.write_bytes(data)

    tokenizer = Tokenizer.from_file(str(args.model_cache / "tokenizer.json"))
    tokenizer.enable_truncation(256)
    tokenizer.enable_padding()
    config = ort.SessionOptions()
    config.intra_op_num_threads = 4
    session = ort.InferenceSession(str(args.model_cache / "minilm.onnx"), config,
                                   providers=["CPUExecutionProvider"])
    papers = {
        row["paper"]["paper_id"]: row["paper"]
        for case in json.loads(args.cases.read_text(encoding="utf-8"))["cases"]
        for row in case["candidates"]
    }
    ids = sorted(papers)
    embeddings = {}
    required = {part.name for part in session.get_inputs()}
    for start in range(0, len(ids), 16):
        batch = ids[start:start+16]
        encoded = tokenizer.encode_batch([
            papers[pid]["title"] + "\n" + papers[pid]["abstract"] for pid in batch
        ])
        mask = np.asarray([item.attention_mask for item in encoded], dtype=np.int64)
        inputs = {
            "input_ids": np.asarray([item.ids for item in encoded], dtype=np.int64),
            "attention_mask": mask,
            "token_type_ids": np.asarray([item.type_ids for item in encoded], dtype=np.int64),
        }
        hidden = session.run(None, {name: inputs[name] for name in required})[0]
        vectors = (hidden * mask[..., None]).sum(axis=1) / mask.sum(axis=1, keepdims=True)
        vectors = vectors / np.linalg.norm(vectors, axis=1, keepdims=True)
        embeddings.update(zip(batch, vectors.tolist()))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(embeddings, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    args.output.write_bytes(raw)
    print(f"{MODEL}@{REVISION}: {len(embeddings)} paper vectors, SHA-256 {sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()
