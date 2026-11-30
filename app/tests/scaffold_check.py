"""Run the unchanged shared scaffold check on Git-visible project sources.

The shared checker scans ROOT.rglob('*.py'), including ignored virtualenvs.
Copy tracked and non-ignored new files to a temporary source-only tree so
third-party runtimes are not mistaken for submitted project code.
"""

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def main():
    listing = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
                             cwd=ROOT, check=True, capture_output=True).stdout
    names = [name.decode("utf-8") for name in listing.split(b"\0") if name]
    with tempfile.TemporaryDirectory(prefix="intentgraph-c-sources-") as directory:
        snapshot = Path(directory).resolve()
        if not snapshot.is_relative_to(Path(tempfile.gettempdir()).resolve()):
            raise RuntimeError("Temporary source directory is outside the intended temp root")
        copied = 0
        for name in names:
            source = (ROOT / name).resolve()
            if not source.is_relative_to(ROOT.resolve()):
                raise RuntimeError("Source path escapes the repository")
            if not source.is_file():
                continue
            target = snapshot / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            copied += 1
        print(f"Checking {copied} Git-visible source files; shared checker unchanged.", flush=True)
        subprocess.run([sys.executable, str(snapshot / "scripts" / "verify_scaffold.py")],
                       cwd=snapshot, check=True)


if __name__ == "__main__":
    main()
