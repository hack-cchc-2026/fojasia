"""Publish the latest CI-verified static frontend from the public GitHub repo."""

import argparse
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile
import time
from urllib.request import Request, urlopen


REPOSITORY = "hack-cchc-2026/fojasia"
PROJECT = f"https://github.com/{REPOSITORY}"
API = f"https://api.github.com/repos/{REPOSITORY}"
SITE = "fojasia.layontronic.com"
FRONTEND = Path("/var/lib/fojasia/frontend")
LOCK = Path("/run/lock/fojasia-frontend-publish.lock")
ASSETS = (
    "index.html", "app.js", "delivery.js", "styles.css",
    "logo.webp", "favicon.png", "copia-sintetica.pdf", "portada-predial.jpg", "video-proceso.mp4",
)
LIMIT = 2 * 1024 * 1024
MARKER = b"<!-- FOJASIA_RELEASE -->Vista local<!-- /FOJASIA_RELEASE -->"
SHA = re.compile(r"[0-9a-f]{40}")
RELEASE_LINK = re.compile(r"releases/[0-9a-f]{40}(?:-ci|-stack)?")


def download(url, headers=None):
    request = Request(url, headers={"User-Agent": "FojasIA-Frontend", **(headers or {})})
    with urlopen(request, timeout=8) as response:
        return response.read(LIMIT + 1)


def github(path, *, fresh=False):
    if fresh:
        separator = "&" if "?" in path else "?"
        path = f"{path}{separator}_fojasia={time.time_ns()}"
    return json.loads(download(f"{API}/{path}", {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2026-03-10",
    }))


def ready_run(*, fresh=False):
    runs = github("actions/workflows/frontend-ci.yml/runs?branch=main&event=push&per_page=1", fresh=fresh)
    runs = runs["workflow_runs"]
    if not runs:
        return None
    run = runs[0]
    if (
        run["head_branch"] == "main"
        and run["head_repository"]["full_name"] == REPOSITORY
        and run["event"] == "push"
        and run["status"] == "completed"
        and run["conclusion"] == "success"
        and SHA.fullmatch(run["head_sha"])
    ):
        return run
    return None


def merged_pr(revision):
    pulls = github(f"commits/{revision}/pulls")
    merged = [
        pull for pull in pulls
        if pull["base"]["ref"] == "main"
        and pull["base"]["repo"]["full_name"] == REPOSITORY
        and pull["merged_at"]
        and type(pull["number"]) is int and pull["number"] > 0
    ]
    exact = {pull["number"] for pull in merged if pull.get("merge_commit_sha") == revision}
    # The public commit endpoint can omit merge_commit_sha while returning its associated PR.
    matches = exact or {
        pull["number"] for pull in merged if pull.get("merge_commit_sha") is None
    }
    return next(iter(matches)) if len(matches) == 1 else None


def validate_assets(assets):
    for name, content in assets.items():
        if not 0 < len(content) <= LIMIT:
            raise ValueError(f"Tamaño inválido: {name}")
    if assets["index.html"].count(MARKER) != 1:
        raise ValueError("El HTML debe contener un único marcador de versión")
    if not assets["copia-sintetica.pdf"].startswith(b"%PDF-"):
        raise ValueError("PDF sintético inválido")
    logo = assets["logo.webp"]
    if not logo.startswith(b"RIFF") or logo[8:12] != b"WEBP":
        raise ValueError("Logo WebP inválido")
    if not assets["favicon.png"].startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Favicon PNG inválido")
    if not assets["portada-predial.jpg"].startswith(b"\xff\xd8\xff"):
        raise ValueError("Portada predial JPEG inválida")
    if assets["video-proceso.mp4"][4:8] != b"ftyp":
        raise ValueError("Video MP4 inválido")


def check_sources(directory):
    tracked_assets = {path.name for path in directory.iterdir()} - {".gitattributes"}
    if tracked_assets != set(ASSETS):
        raise ValueError("Los archivos de platform/public deben coincidir con las rutas de Caddy")
    if any((directory / name).is_symlink() or not (directory / name).is_file() for name in ASSETS):
        raise ValueError("Los activos deben ser archivos regulares")
    validate_assets({name: (directory / name).read_bytes() for name in ASSETS})


def release_assets(revision, pr):
    base_url = f"https://raw.githubusercontent.com/{REPOSITORY}/{revision}/platform/public"
    assets = {name: download(f"{base_url}/{name}") for name in ASSETS}
    return render_assets(assets, revision, pr)


def render_assets(assets, revision, pr, runtime=None):
    validate_assets(assets)
    source = f'<a href="{PROJECT}/pull/{pr}">PR #{pr}</a>' if pr else "Sin PR asociado"
    commit = f'<a href="{PROJECT}/commit/{revision}"><code>{revision[:8]}</code></a>'
    label = f"Versión publicada · {source} · {commit}"
    if runtime:
        label += f' · API y agente <a href="{PROJECT}/commit/{runtime}"><code>{runtime[:8]}</code></a>'
    assets["index.html"] = assets["index.html"].replace(MARKER, label.encode("utf-8"))
    return assets


def read_current(frontend):
    target = (frontend / "current").readlink()
    if not RELEASE_LINK.fullmatch(str(target)):
        raise ValueError("La publicación anterior no está en releases/")
    if (frontend / target).is_symlink() or not (frontend / target).is_dir():
        raise ValueError("La publicación anterior no es un directorio de release válido")
    return target


def set_current(frontend, target):
    with tempfile.TemporaryDirectory(dir=frontend) as staging:
        link = Path(staging) / "current"
        link.symlink_to(target)
        link.replace(frontend / "current")


def stage_release(release, assets):
    if release.is_symlink():
        raise ValueError("El destino del release es un enlace")
    if release.exists():
        for name, content in assets.items():
            path = release / name
            if path.is_symlink() or not path.is_file() or path.read_bytes() != content:
                raise ValueError(f"El release existente tiene contenido distinto: {name}")
        return
    with tempfile.TemporaryDirectory(dir=release.parent) as staging:
        candidate = Path(staging) / "release"
        candidate.mkdir(mode=0o755)
        for name, content in assets.items():
            (candidate / name).write_bytes(content)
        candidate.rename(release)


def https_get(path):
    return subprocess.run([
        "/usr/bin/curl", "--fail", "--silent", "--show-error", "--max-time", "8",
        "--noproxy", "*", "--resolve", f"{SITE}:443:127.0.0.1", f"https://{SITE}{path}",
    ], capture_output=True, check=True).stdout


def verify_https(assets, runtime=None):
    paths = {"/" if name == "index.html" else f"/{name}": value for name, value in assets.items()}
    paths["/infra-healthz"] = b"FojasIA PRE infrastructure only"

    for path, expected in paths.items():
        if https_get(path) != expected:
            raise ValueError(f"Caddy sirve contenido inesperado en {path}")
    status = json.loads(https_get("/v1/cn-00/status"))
    if status.get("status") != "ok" or (runtime and status.get("revision") != runtime):
        raise ValueError("La API integrada de CN-00 no está lista")


def publish_latest(frontend):
    if frontend.is_symlink() or (frontend / "releases").is_symlink():
        raise ValueError("El directorio del frontend debe ser local")
    previous = read_current(frontend)
    run = ready_run()
    if not run:
        return
    revision = run["head_sha"]
    target = Path("releases") / f"{revision}-ci"
    if target == previous:
        return

    pr = merged_pr(revision)
    assets = release_assets(revision, pr)
    if github("git/ref/heads/main")["object"]["sha"] != revision:
        return
    stage_release(frontend / target, assets)
    set_current(frontend, target)
    try:
        verify_https(assets)
    except BaseException:
        set_current(frontend, previous)
        print(f"Restaurado {previous} tras fallar HTTPS para {revision}", flush=True)
        raise
    print(f"Publicado {revision}, PR={pr}, GitHub Actions={run['id']}, HTTPS=https://{SITE}/")


@contextmanager
def lockfile(path):
    descriptor = os.open(path, os.O_NOFOLLOW | os.O_CREAT | os.O_RDWR, 0o600)
    with os.fdopen(descriptor, "r+") as lock:
        info = os.fstat(lock.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_nlink != 1:
            raise ValueError("El archivo de bloqueo debe ser un archivo local de root")
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            yield False
        else:
            yield True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", type=Path, help="validar el directorio público sin publicar")
    args = parser.parse_args()
    if args.check:
        check_sources(args.check)
        return

    with lockfile(LOCK) as acquired:
        if acquired:
            publish_latest(FRONTEND)


if __name__ == "__main__":
    main()
