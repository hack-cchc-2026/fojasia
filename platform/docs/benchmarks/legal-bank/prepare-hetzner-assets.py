"""Install the exact public model files in the Hetzner benchmark cache."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit

cache = Path("/var/lib/fojasia/legal-models")
lock = json.load(sys.stdin)
subprocess.run(["sudo", "-n", "install", "-d", "-m", "0755", str(cache)], check=True)


def correct(path, asset):
    if path.is_symlink() or not path.is_file() or path.stat().st_size != asset["bytes"]:
        return False
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest() == asset["sha256"]


for asset in [lock["model"], *lock["embeddings"]]:
    name = asset["filename"]
    url = urlsplit(asset["url"])
    if not re.fullmatch(r"[a-z0-9][a-z0-9_.-]+", name) or (url.scheme, url.netloc) != ("https", "huggingface.co"):
        raise SystemExit("Invalid public asset")
    destination = cache / name
    if destination.exists() and not correct(destination, asset):
        raise SystemExit(f"Existing asset with an unexpected version: {name}")
    if not correct(destination, asset):
        with tempfile.TemporaryDirectory(prefix="fojasia-public-model-") as directory:
            temporary = Path(directory) / name
            subprocess.run([
                "curl", "--fail", "--show-error", "--silent", "--location", "--retry", "2",
                "--proto", "=https", "--proto-redir", "=https", "--max-time", "300",
                "--max-filesize", str(asset["bytes"]), "--output", str(temporary), asset["url"],
            ], check=True)
            if not correct(temporary, asset):
                raise SystemExit(f"Checksum mismatch: {name}")
            subprocess.run(["sudo", "-n", "install", "-m", "0644", str(temporary), str(destination)], check=True)
    if not correct(destination, asset):
        raise SystemExit(f"Installed checksum mismatch: {name}")
    print(f"{name}: SHA-256 verified on Hetzner", flush=True)

subprocess.run(["sudo", "-n", "docker", "pull", lock["image"]], check=True)
