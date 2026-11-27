"""Download and verify the official Amazon ESCI Git LFS objects."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[2]
REPOSITORY = "https://github.com/amazon-science/esci-data"
BRANCH = "main"
DIRECTORY = "shopping_queries_dataset"
FILES = {
    "shopping_queries_dataset_examples.parquet": (51286808, "4a735b693b4a424a6fc67f5be6e4c811495c488bbf66d02a602d308b2744263a"),
    "shopping_queries_dataset_products.parquet": (1108857465, "25124442d064d64b26f74082d6fa09438d679efc0c183cf28d19064a2b65a265"),
}


def verify(path: Path, size: int, sha256: str) -> None:
    if path.stat().st_size != size:
        raise ValueError(f"{path.name} does not match the published size")
    with path.open("rb") as source:
        if source.read(4) != b"PAR1":
            raise ValueError(f"{path.name} is not Parquet")
        source.seek(-4, 2)
        if source.read() != b"PAR1":
            raise ValueError(f"{path.name} is missing its Parquet footer")
        source.seek(0)
        if hashlib.file_digest(source, "sha256").hexdigest() != sha256:
            raise ValueError(f"{path.name} does not match the published SHA-256")


def download(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    curl = shutil.which("curl.exe") or shutil.which("curl")
    if not curl:
        raise RuntimeError("curl is required for streaming and resume support")
    manifest = {"repository": REPOSITORY, "license": "Apache-2.0", "files": {}}
    for name, (size, sha256) in FILES.items():
        path = root / name
        partial = path.with_suffix(".part")
        url = f"https://media.githubusercontent.com/media/amazon-science/esci-data/{BRANCH}/{DIRECTORY}/{name}"
        if not path.exists():
            print(f"Downloading {name} ({size:,} bytes)", flush=True)
            if not partial.exists() or partial.stat().st_size < size:
                subprocess.run([curl, "--proto", "=https", "--proto-redir", "=https", "--location",
                                "--fail", "--silent", "--show-error", "--connect-timeout", "20",
                                "--retry", "4", "--continue-at", "-", "--output", str(partial), url], check=True)
            verify(partial, size, sha256)
            partial.replace(path)
        else:
            verify(path, size, sha256)
        manifest["files"][name] = {"size": size, "sha256": sha256, "url": url}
        print(f"Verified {name}", flush=True)
    extras = {f"{DIRECTORY}/shopping_queries_dataset_sources.csv": "shopping_queries_dataset_sources.csv", "LICENSE": "LICENSE.esci"}
    for source, filename in extras.items():
        path = root / filename
        if not path.exists():
            partial = path.with_suffix(".part")
            subprocess.run([curl, "--proto", "=https", "--proto-redir", "=https", "--location",
                            "--fail", "--silent", "--show-error", "--retry", "3", "--output", str(partial),
                            f"https://raw.githubusercontent.com/amazon-science/esci-data/{BRANCH}/{source}"], check=True)
            partial.replace(path)
    (root / "provenance.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=ROOT / "data" / "raw")
    download(parser.parse_args().output)
