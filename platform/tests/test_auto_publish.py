from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "deploy"))
import auto_publish as deploy


OLD = "1" * 40
NEW = "2" * 40
RUN = {
    "id": 123,
    "head_branch": "main",
    "head_repository": {"full_name": deploy.REPOSITORY},
    "head_sha": NEW,
    "event": "push",
    "status": "completed",
    "conclusion": "success",
}
PULL = {
    "number": 42,
    "base": {"ref": "main", "repo": {"full_name": deploy.REPOSITORY}},
    "merged_at": "2026-12-19T04:00:00Z",
}
ASSETS = {name: b"fixture" for name in deploy.ASSETS}
ASSETS["index.html"] = deploy.MARKER
ASSETS["logo.webp"] = b"RIFF\x04\x00\x00\x00WEBP"
ASSETS["favicon.png"] = b"\x89PNG\r\n\x1a\n"
ASSETS["copia-sintetica.pdf"] = b"%PDF-fixture"
ASSETS["portada-predial.jpg"] = b"\xff\xd8\xff-fixture"
ASSETS["video-proceso.mp4"] = b"\x00\x00\x00\x20ftypisom"


class PublishTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.frontend = Path(directory.name)
        self.current = self.frontend / "current"
        (self.frontend / "releases" / OLD).mkdir(parents=True)
        self.current.symlink_to(f"releases/{OLD}")
        self.runs = [RUN]
        self.pulls = [PULL]
        self.head = NEW
        self.api = self.enterContext(patch.object(deploy, "github", side_effect=self.github))
        self.fetch = self.enterContext(patch.object(deploy, "download", side_effect=self.download))
        self.https = self.enterContext(patch.object(deploy, "verify_https"))

    def github(self, path, *, fresh=False):
        if path.startswith("actions/"):
            return {"workflow_runs": self.runs}
        if path == f"commits/{NEW}/pulls":
            return self.pulls
        if path == "git/ref/heads/main":
            return {"object": {"sha": self.head}}
        raise AssertionError(path)

    def download(self, url):
        self.assertIn(f"/{deploy.REPOSITORY}/{NEW}/platform/public/", url)
        return ASSETS[url.rsplit("/", 1)[-1]]

    def test_success_shows_the_installed_pr_and_skips_repeated_run(self):
        deploy.publish_latest(self.frontend)
        html = (self.current / "index.html").read_text()
        self.assertEqual(self.current.readlink(), Path("releases") / f"{NEW}-ci")
        self.assertIn(f"{deploy.PROJECT}/pull/42", html)
        self.assertIn(f"{deploy.PROJECT}/commit/{NEW}", html)
        self.assertIn("PR #42", html)
        self.assertEqual((self.current / "portada-predial.jpg").read_bytes(), ASSETS["portada-predial.jpg"])
        self.assertEqual((self.current / "logo.webp").read_bytes(), ASSETS["logo.webp"])
        self.assertEqual((self.current / "favicon.png").read_bytes(), ASSETS["favicon.png"])
        self.assertNotIn("Vista local", html)
        deploy.publish_latest(self.frontend)
        self.assertEqual(self.fetch.call_count, len(deploy.ASSETS))
        self.https.assert_called_once()

    def test_direct_commit_has_no_pr_label(self):
        self.pulls = [dict(PULL, merge_commit_sha=OLD)]
        deploy.publish_latest(self.frontend)
        html = (self.current / "index.html").read_text()
        self.assertIn("Sin PR asociado", html)
        self.assertNotIn("/pull/", html)

    def test_ambiguous_prs_use_the_exact_merge_if_available(self):
        self.pulls = [PULL, dict(PULL, number=43)]
        self.assertIsNone(deploy.merged_pr(NEW))
        self.pulls[1]["merge_commit_sha"] = NEW
        self.assertEqual(deploy.merged_pr(NEW), 43)

    def test_only_a_successful_main_push_can_publish(self):
        for changes in ({"status": "queued"}, {"conclusion": "failure"}, {"event": "pull_request"}):
            with self.subTest(changes=changes):
                self.runs = [dict(RUN, **changes), RUN]
                deploy.publish_latest(self.frontend)
                self.assertEqual(self.current.readlink(), Path("releases") / OLD)
        self.fetch.assert_not_called()
        self.https.assert_not_called()

    def test_superseded_run_keeps_the_installed_release(self):
        self.head = "3" * 40
        deploy.publish_latest(self.frontend)
        self.assertEqual(self.current.readlink(), Path("releases") / OLD)
        self.assertFalse((self.frontend / "releases" / f"{NEW}-ci").exists())
        self.https.assert_not_called()

    def test_download_failure_keeps_the_installed_release(self):
        self.fetch.side_effect = OSError("GitHub no responde")
        with self.assertRaises(OSError):
            deploy.publish_latest(self.frontend)
        self.assertEqual(self.current.readlink(), Path("releases") / OLD)
        self.https.assert_not_called()

    def test_invalid_image_cannot_replace_the_current_release(self):
        for asset, error in (("portada-predial.jpg", "JPEG inválida"), ("logo.webp", "WebP inválido"),
                             ("favicon.png", "PNG inválido")):
            with self.subTest(asset=asset), patch.dict(ASSETS, {asset: b"invalid image"}):
                with self.assertRaisesRegex(ValueError, error):
                    deploy.publish_latest(self.frontend)
                self.assertEqual(self.current.readlink(), Path("releases") / OLD)

    def test_https_failure_rolls_back_and_can_retry(self):
        self.https.side_effect = subprocess.CalledProcessError(22, "curl")
        with self.assertRaises(subprocess.CalledProcessError):
            deploy.publish_latest(self.frontend)
        self.assertEqual(self.current.readlink(), Path("releases") / OLD)
        self.https.side_effect = None
        deploy.publish_latest(self.frontend)
        self.assertEqual(self.current.readlink(), Path("releases") / f"{NEW}-ci")
