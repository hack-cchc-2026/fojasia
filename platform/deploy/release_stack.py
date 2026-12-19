"""Deploy the latest CI-verified CN-00 frontend and shared API/agent image."""

import argparse
from contextlib import closing
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import tarfile
import tempfile
import time
from urllib.request import urlopen

import auto_publish as frontend


RELEASES = Path("/opt/fojasia/cn00/releases")
WORK = Path("/var/lib/fojasia/cd")
SITE_STATE = Path("/var/lib/fojasia/cn00")
RUNTIME_LOCK = Path("/run/lock/fojasia-cn00-install.lock")
COMPOSE = "platform/runtime/compose.yml"
PROJECT = "fojasia-cn00"
NETWORK = "fojasia-pre-edge_edge"
PROBE = "fojasia-cd-probe"
EDGE = Path("/usr/local/libexec/fojasia-frontend/edge-baseline")
EDGE_FILES = ("platform/deploy/Caddyfile", "platform/deploy/compose.json")
FROZEN = (
    COMPOSE, "platform/runtime/Dockerfile", "platform/runtime/Dockerfile.dockerignore",
    "platform/runtime/bootstrap.py", "platform/runtime/package.sh", "platform/runtime/provision.sh",
    *EDGE_FILES,
    "property_tracking/schema.sql",
)
RUNTIME_DIRS = ("platform/runtime", "blockchain/src", "blockchain/artifacts",
                "blockchain/config", "blockchain/deployments")
RUNTIME_FILES = (
    "agent/expediente_rag.py", "blockchain/package.json", "blockchain/package-lock.json",
    "platform/public/copia-sintetica.pdf",
    "property_tracking/api.py", "property_tracking/source.py", "property_tracking/store.py",
)
ARCHIVE_LIMIT = 16 * 1024 * 1024


def run(*args, env=None, capture=False, timeout=120):
    result = subprocess.run(
        args, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE if capture else None,
        check=True, timeout=timeout, text=True,
    )
    return result.stdout.strip() if capture else None


def command(root, revision, *args, project=PROJECT, state=SITE_STATE, network=NETWORK, timeout=120):
    files = ("-f", str(root / COMPOSE))
    lookup = root / "platform/runtime/compose.lookup.yml"
    if state == SITE_STATE and lookup.is_file() and (WORK / "lookup-enabled").is_file():
        files += ("-f", str(lookup))
    return run(
        "/usr/bin/docker", "compose", "-p", project, *files, *args,
        env=os.environ | {
            "FOJASIA_STATE": str(state), "FOJASIA_REVISION": revision, "FOJASIA_EDGE_NETWORK": network,
        },
        timeout=timeout,
    )


def active_runtime():
    image = run("/usr/bin/docker", "inspect", "-f", "{{.Config.Image}}",
                f"{PROJECT}-api-1", capture=True)
    prefix = f"{PROJECT}:"
    revision = image.removeprefix(prefix)
    if not image.startswith(prefix) or not frontend.SHA.fullmatch(revision):
        raise ValueError("La API existente no usa un release versionado")
    return revision


def unpack_snapshot(payload, revision, directory):
    expected_prefix = f"fojasia-{revision}"
    visited = set()
    total_bytes = 0
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as bundle:
        for member in bundle:
            pieces = PurePosixPath(member.name).parts
            if not pieces or pieces[0] != expected_prefix or ".." in pieces:
                raise ValueError("Ruta inesperada en el snapshot de GitHub")
            path = "/".join(pieces[1:])
            selected = (path in FROZEN or path in RUNTIME_FILES
                        or path.startswith(("platform/public/", *(name + "/" for name in RUNTIME_DIRS))))
            if not selected or member.isdir():
                continue
            total_bytes += member.size
            if not member.isfile() or path in visited or total_bytes > ARCHIVE_LIMIT:
                raise ValueError("Activos del snapshot fuera del contrato de publicación")
            visited.add(path)
            target = directory / path
            target.parent.mkdir(parents=True, exist_ok=True)
            with closing(bundle.extractfile(member)) as entry:
                target.write_bytes(entry.read())


def snapshot(revision, directory):
    url = f"https://codeload.github.com/{frontend.REPOSITORY}/tar.gz/{revision}"
    with urlopen(url, timeout=15) as response:
        payload = response.read(ARCHIVE_LIMIT + 1)
    if len(payload) > ARCHIVE_LIMIT:
        raise ValueError("Snapshot de GitHub demasiado grande")
    unpack_snapshot(payload, revision, directory)
    frontend.check_sources(directory / "platform/public")


def runtime_digest(directory):
    files = [directory / name for name in RUNTIME_FILES]
    for folder in RUNTIME_DIRS:
        files.extend(p for p in (directory / folder).rglob("*") if p.is_file())
    digest = hashlib.sha256()
    for file in sorted(files):
        path = file.relative_to(directory).as_posix()
        if path == "platform/runtime/revision" or "__pycache__" in file.parts:
            continue
        digest.update(path.encode() + b"\0" + hashlib.sha256(file.read_bytes()).digest())
    return digest.digest()


def check_contract(candidate, baseline):
    for path in FROZEN:
        installed = EDGE / Path(path).name if path in EDGE_FILES else baseline / path
        if (candidate / path).read_bytes() != installed.read_bytes():
            raise ValueError(f"El cambio de {path} requiere instalación administrativa")


def stage_runtime(candidate, revision, baseline):
    root = RELEASES / revision
    if root.exists():
        if runtime_digest(root) != runtime_digest(candidate):
            raise ValueError("El release existente contiene otra versión de la API")
        return root
    (candidate / "platform/runtime/revision").write_text(revision + "\n")
    shutil.copytree(baseline / "components", candidate / "components")
    candidate.rename(root)
    return root


def wait_health(expected=None):
    for _ in range(25):
        try:
            status = json.loads(frontend.https_get("/v1/cn-00/status"))
            if status.get("status") == "ok" and (not expected or status.get("revision") == expected):
                return
        except (subprocess.CalledProcessError, ValueError):
            pass
        time.sleep(2)
    raise RuntimeError("La API no respondió con la revisión esperada")


def probe(root, revision, baseline):
    state = WORK / "probe-state"
    network = f"{PROBE}-edge"
    def compose(*args, timeout=120):
        return command(root, revision, *args, project=PROBE, state=state, network=network, timeout=timeout)

    # Fixed, owned project and network let a later invocation clean up an interrupted test.
    if not network_exists(network):
        run("/usr/bin/docker", "network", "create", "--internal", "--label", "fojasia.cd=probe", network,
            capture=True)
    try:
        compose("down", "--volumes", "--remove-orphans")
        run("/bin/bash", str(baseline / "platform/runtime/provision.sh"), str(state))
        compose("up", "-d", "--wait", "db")
        compose("run", "--rm", "-T", "--no-deps", "-v",
                f"{state}/postgres:/run/fojasia-postgres:ro", "api", "python", "-m", "runtime.bootstrap")
        compose("up", "-d", "--no-build", "api")
        compose("exec", "-T", "api", "python", "-m", "runtime.smoke", "--wait")
    finally:
        compose("down", "--volumes", "--remove-orphans")
        run("/usr/bin/docker", "network", "rm", network, capture=True)
        if state.exists():
            shutil.rmtree(state)


def network_exists(network):
    found = run("/usr/bin/docker", "network", "ls", "--filter", f"name={network}", "--format", "{{.Name}}", capture=True)
    if network not in found.splitlines():
        return False
    owner = run("/usr/bin/docker", "network", "inspect", "-f", '{{index .Labels "fojasia.cd"}}',
                network, capture=True)
    if owner != "probe":
        raise ValueError("La red de prueba está ocupada")
    return True


def record(path, value):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as staged:
        json.dump(value, staged)
        staged.flush()
        os.fsync(staged.fileno())
    Path(staged.name).replace(path)


def recover(journal, failed):
    data = json.loads(journal.read_text())
    previous = Path(data["frontend"])
    runtime = data["runtime"]
    if not frontend.SHA.fullmatch(runtime) or not (RELEASES / runtime / COMPOSE).is_file():
        raise ValueError("El registro de recuperación no identifica una API instalada")
    if not frontend.RELEASE_LINK.fullmatch(str(previous)) or not (frontend.FRONTEND / previous).is_dir():
        raise ValueError("El registro de recuperación no identifica un frontend instalado")
    if data["runtime_changed"]:
        command(RELEASES / runtime, runtime, "up", "-d", "--no-deps", "--no-build", "--pull", "never", "api")
    frontend.set_current(frontend.FRONTEND, previous)
    wait_health()
    record(failed, data["run"])
    journal.unlink()
    print(f"Restauradas las revisiones {previous.name} y {runtime}", flush=True)


def deploy_latest(expected_revision=None):
    journal = WORK / "promotion.json"
    failed = WORK / "failed.json"
    if journal.exists():
        recover(journal, failed)
    ci = frontend.ready_run(fresh=True)
    if expected_revision and (not ci or ci["head_sha"] != expected_revision):
        raise ValueError("La revisión solicitada aún no tiene CI aprobado en main")
    if not ci:
        print("main todavía no tiene una ejecución de CI lista para publicar", flush=True)
        return
    revision = ci["head_sha"]
    run_id = [ci["id"], ci["run_attempt"]]
    previous = frontend.read_current(frontend.FRONTEND)
    target = Path("releases") / f"{revision}-stack"
    if previous == target:
        if expected_revision:
            wait_health(active_runtime())
            print(f"Frontend {revision} ya instalado", flush=True)
        return
    if not expected_revision and failed.exists() and json.loads(failed.read_text()) == run_id:
        return

    baseline = (WORK / "baseline").resolve(strict=True)
    if baseline.parent != RELEASES or not frontend.SHA.fullmatch(baseline.name):
        raise ValueError("La base privada no corresponde a un release instalado")
    old_runtime = active_runtime()
    try:
        with tempfile.TemporaryDirectory(dir=RELEASES) as temporary:
            candidate = Path(temporary) / "release"
            candidate.mkdir()
            snapshot(revision, candidate)
            check_contract(candidate, baseline)
            changed = runtime_digest(candidate) != runtime_digest(RELEASES / old_runtime)
            runtime = revision if changed else old_runtime
            assets = frontend.render_assets(
                {name: (candidate / "platform/public" / name).read_bytes() for name in frontend.ASSETS},
                revision, frontend.merged_pr(revision), runtime,
            )
            if changed:
                root = stage_runtime(candidate, revision, baseline)
                command(root, revision, "build", "api", timeout=600)
                probe(root, revision, baseline)
            if frontend.github("git/ref/heads/main", fresh=True)["object"]["sha"] != revision:
                if expected_revision:
                    raise ValueError("main avanzó antes de publicar la revisión solicitada")
                print(f"main avanzó durante la preparación de {revision}; se comprobará en el próximo ciclo", flush=True)
                return
            frontend.stage_release(frontend.FRONTEND / target, assets)
            record(journal, {"frontend": str(previous), "runtime": old_runtime,
                             "runtime_changed": changed, "run": run_id})
            if changed:
                command(root, revision, "up", "-d", "--no-deps", "--no-build", "--pull", "never", "api")
                wait_health(runtime)
            frontend.set_current(frontend.FRONTEND, target)
            frontend.verify_https(assets, runtime)
    except Exception:
        if journal.exists():
            recover(journal, failed)
        else:
            record(failed, run_id)
        raise
    journal.unlink()
    failed.unlink(missing_ok=True)
    print(f"Publicado frontend={revision} api_agente={runtime} GitHub Actions={ci['id']}", flush=True)


def main():
    parser = argparse.ArgumentParser(description="Publicar un commit de main verificado en CI")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--revision")
    mode.add_argument("--from-ci", action="store_true")
    revision = parser.parse_args().revision
    if revision is not None and not frontend.SHA.fullmatch(revision):
        parser.error("--revision debe ser un SHA completo")
    with frontend.lockfile(RUNTIME_LOCK) as runtime_lock, frontend.lockfile(frontend.LOCK) as frontend_lock:
        if not runtime_lock or not frontend_lock:
            raise SystemExit("Hay otra instalación en curso")
        deploy_latest(revision)


if __name__ == "__main__":
    main()
