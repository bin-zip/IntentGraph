"""Explicit setup of two local Argos 1.9 translation packages; never run at search time."""
from pathlib import Path
import hashlib
import json
import shutil
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PACKAGES = {
    "zh_en": "62e7af5a3a48b530e47b7b3e5c78c2de79073ecd815750d2bf3ab35b4a67da2d",
    "en_zh": "433e7c4f034d87fbe2353161e05f18646d7999452f801a4e1f0378522b9850ab",
}


def main():
    raw = ROOT / "data/raw/translation_models"
    target = ROOT / "data/processed/translation_models"
    raw.mkdir(parents=True, exist_ok=True)
    target.mkdir(parents=True, exist_ok=True)
    receipts = {}
    for direction, expected in PACKAGES.items():
        filename = f"translate-{direction}-1_9.argosmodel"
        archive = raw / filename
        url = f"https://data.argosopentech.com/argospm/v1/{filename}"
        if not archive.exists() or hashlib.sha256(archive.read_bytes()).hexdigest() != expected:
            temporary = archive.with_suffix(".part")
            for attempt in range(3):
                offset = temporary.stat().st_size if temporary.exists() else 0
                headers = {"User-Agent": "IntentGraph/1.0"}
                if offset:
                    headers["Range"] = f"bytes={offset}-"
                request = urllib.request.Request(url + f"?download={offset}", headers=headers)
                print(f"Downloading {direction} from byte {offset:,} ...", flush=True)
                with urllib.request.urlopen(request, timeout=60) as response:
                    resume = response.status == 206
                    if resume and not response.headers.get("Content-Range", "").startswith(f"bytes {offset}-"):
                        raise ValueError("Unexpected partial download range")
                    with temporary.open("ab" if resume else "wb") as stream:
                        shutil.copyfileobj(response, stream)
                if hashlib.sha256(temporary.read_bytes()).hexdigest() == expected:
                    break
            else:
                raise ValueError(f"Package checksum mismatch: {direction}; incomplete download retained for retry")
            temporary.replace(archive)
        with zipfile.ZipFile(archive) as package:
            for item in package.infolist():
                resolved = (target / item.filename).resolve()
                if not resolved.is_relative_to(target.resolve()):
                    raise ValueError("Unsafe archive path")
            package.extractall(target)
        receipts[direction] = {"source": url, "sha256": expected, "bytes": archive.stat().st_size}
        print(f"Installed {direction}: {archive.stat().st_size:,} bytes", flush=True)
    (target / "manifest.json").write_text(json.dumps(receipts, indent=2) + "\n", encoding="utf-8")
    print(f"Models ready: {target}")


if __name__ == "__main__":
    main()
