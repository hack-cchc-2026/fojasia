import io
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "deploy"))
import release_stack as cd


OLD = "1" * 40
NEW = "2" * 40
RUN = {"head_sha": NEW, "id": 123, "run_attempt": 1}


class DeliveryTest(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.releases = root / "releases"
        self.releases.mkdir()
        (self.releases / OLD / "platform/runtime").mkdir(parents=True)
        (self.releases / OLD / cd.COMPOSE).touch()
        self.work = root / "work"
        self.work.mkdir()
        (self.work / "baseline").symlink_to(self.releases / OLD)
        self.site = root / "site"
        (self.site / "releases" / f"{OLD}-ci").mkdir(parents=True)
        self.link = self.site / "current"
        self.link.symlink_to(f"releases/{OLD}-ci")
        self.enterContext(patch.object(cd, "RELEASES", self.releases))
        self.enterContext(patch.object(cd, "WORK", self.work))
        self.enterContext(patch.object(cd.frontend, "FRONTEND", self.site))
        self.ci = self.enterContext(patch.object(cd.frontend, "ready_run", return_value=RUN))
        self.head = self.enterContext(patch.object(cd.frontend, "github", return_value={"object": {"sha": NEW}}))
        self.enterContext(patch.object(cd.frontend, "merged_pr", return_value=42))
        self.enterContext(patch.object(cd, "active_runtime", return_value=OLD))
        self.enterContext(patch.object(cd, "snapshot", side_effect=self.snapshot))
        self.enterContext(patch.object(cd, "check_contract"))
        self.digests = self.enterContext(patch.object(cd, "runtime_digest", side_effect=[b"next", b"old"]))
        self.enterContext(patch.object(cd, "stage_runtime", return_value=self.releases / NEW))
        self.compose = self.enterContext(patch.object(cd, "command"))
        self.probe = self.enterContext(patch.object(cd, "probe"))
        self.enterContext(patch.object(cd, "wait_health"))
        self.https = self.enterContext(patch.object(cd.frontend, "verify_https"))

    @staticmethod
    def snapshot(revision, target):
        assets = target / "platform/public"
        assets.mkdir(parents=True)
        for name in cd.frontend.ASSETS:
            (assets / name).write_bytes(b"%PDF-fixture")
        (assets / "index.html").write_bytes(cd.frontend.MARKER)
        (assets / "logo.webp").write_bytes(b"RIFF\x04\x00\x00\x00WEBP")
        (assets / "favicon.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        (assets / "portada-predial.jpg").write_bytes(b"\xff\xd8\xff-fixture")
        (assets / "video-proceso.mp4").write_bytes(b"\x00\x00\x00\x20ftypisom")

    def test_backend_agent_and_frontend_promote_together(self):
        cd.deploy_latest()
        self.probe.assert_called_once()
        self.assertEqual(self.compose.call_args_list[0].args[2:4], ("build", "api"))
        self.assertEqual(self.compose.call_args_list[1].args[2], "up")
        self.https.assert_called_once()
        self.assertEqual(self.https.call_args.args[1], NEW)
        html = (self.link / "index.html").read_text()
        self.assertIn("PR #42", html)
        self.assertIn(f"API y agente <a href=\"{cd.frontend.PROJECT}/commit/{NEW}", html)
        self.assertFalse((self.work / "promotion.json").exists())

    def test_frontend_only_keeps_the_previous_runtime(self):
        self.digests.side_effect = [b"same", b"same"]
        cd.deploy_latest()
        self.probe.assert_not_called()
        self.compose.assert_not_called()
        self.assertEqual(self.https.call_args.args[1], OLD)
        self.assertEqual(self.link.readlink(), Path("releases") / f"{NEW}-stack")

    def test_smoke_failure_never_promotes_or_changes_the_frontend(self):
        self.probe.side_effect = subprocess.CalledProcessError(1, "smoke")
        with self.assertRaises(subprocess.CalledProcessError):
            cd.deploy_latest()
        self.compose.assert_called_once()
        self.https.assert_not_called()
        self.assertEqual(self.link.readlink(), Path("releases") / f"{OLD}-ci")

    def test_failed_https_restores_both_releases_and_blocks_the_attempt(self):
        self.https.side_effect = ValueError("unexpected assets")
        with self.assertRaises(ValueError):
            cd.deploy_latest()
        self.assertEqual(self.link.readlink(), Path("releases") / f"{OLD}-ci")
        self.assertEqual(self.compose.call_args.args[:3], (self.releases / OLD, OLD, "up"))
        cd.deploy_latest()
        self.probe.assert_called_once()

    def test_superseded_main_never_promotes(self):
        self.head.return_value = {"object": {"sha": "3" * 40}}
        cd.deploy_latest()
        self.compose.assert_called_once()
        self.https.assert_not_called()
        self.assertEqual(self.link.readlink(), Path("releases") / f"{OLD}-ci")

    def test_direct_install_requires_ci_for_the_explicit_commit(self):
        with self.assertRaisesRegex(ValueError, "CI aprobado"):
            cd.deploy_latest(OLD)
        self.compose.assert_not_called()
        self.assertEqual(self.link.readlink(), Path("releases") / f"{OLD}-ci")


class ArchiveTest(unittest.TestCase):
    def test_production_command_preserves_the_private_lookup_network(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "platform/runtime"
            source.mkdir(parents=True)
            override = source / "compose.lookup.yml"
            override.touch()
            (root / "lookup-enabled").touch()
            with patch.object(cd, "WORK", root), patch.object(cd, "run") as command:
                cd.command(root, NEW, "config")
                self.assertIn(str(override), command.call_args.args)
                cd.command(root, NEW, "config", state=root / "probe")
                self.assertNotIn(str(override), command.call_args.args)

    def test_institutional_catalog_is_extracted_and_changes_the_runtime_digest(self):
        descriptor = "blockchain/deployments/fuji-c-chain/fojasia-institutional/deployment.json"
        payload = io.BytesIO()
        with tarfile.open(fileobj=payload, mode="w:gz") as archive:
            for path in (*cd.RUNTIME_FILES, descriptor):
                data = path.encode()
                member = tarfile.TarInfo(f"fojasia-{NEW}/{path}")
                member.size = len(data)
                archive.addfile(member, io.BytesIO(data))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cd.unpack_snapshot(payload.getvalue(), NEW, root)
            self.assertEqual((root / descriptor).read_text(), descriptor)
            before = cd.runtime_digest(root)
            (root / descriptor).write_text("updated descriptor")
            self.assertNotEqual(cd.runtime_digest(root), before)

    def test_runtime_revision_changes_for_agent_code_and_not_for_browser_code(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for path in cd.RUNTIME_FILES:
                file = root / path
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text("initial")
            original = cd.runtime_digest(root)
            (root / "platform/public/app.js").write_text("new interface")
            self.assertEqual(cd.runtime_digest(root), original)
            (root / "agent/expediente_rag.py").write_text("new agent")
            self.assertNotEqual(cd.runtime_digest(root), original)

    def test_public_snapshot_excludes_an_unexpected_link(self):
        payload = io.BytesIO()
        with tarfile.open(fileobj=payload, mode="w:gz") as archive:
            member = tarfile.TarInfo(f"fojasia-{NEW}/platform/runtime/escape")
            member.type = tarfile.SYMTYPE
            member.linkname = "/etc/shadow"
            archive.addfile(member)
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                cd.unpack_snapshot(payload.getvalue(), NEW, Path(directory))

    def test_migration_and_container_changes_require_manual_installation(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            baseline, candidate = Path(a), Path(b)
            for path in cd.FROZEN:
                for root in (baseline, candidate):
                    file = root / path
                    file.parent.mkdir(parents=True, exist_ok=True)
                    file.write_text("baseline")
            (candidate / "platform/runtime/bootstrap.py").write_text("changed")
            with self.assertRaisesRegex(ValueError, "bootstrap.py"):
                cd.check_contract(candidate, baseline)

    def test_frontend_contract_uses_the_read_only_baseline_of_the_installed_edge(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            baseline, candidate, edge = (root / name for name in ("baseline", "candidate", "edge"))
            edge.mkdir()
            for path in cd.FROZEN:
                for checkout in (baseline, candidate):
                    file = checkout / path
                    file.parent.mkdir(parents=True, exist_ok=True)
                    file.write_text("previous")
            for path in cd.EDGE_FILES:
                (edge / Path(path).name).write_text("previous")
            caddyfile = cd.EDGE_FILES[0]
            (candidate / caddyfile).write_text("new frontend route")
            with patch.object(cd, "EDGE", edge):
                with self.assertRaisesRegex(ValueError, "Caddyfile"):
                    cd.check_contract(candidate, baseline)
                (edge / "Caddyfile").write_text("new frontend route")
                cd.check_contract(candidate, baseline)
