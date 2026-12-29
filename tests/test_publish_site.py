import io
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from scripts import publish_site as site


FILES = {
    ".nojekyll",
    "robots.txt",
    "sitemap.xml",
    "cover-en.png",
    "cover-zh.png",
    "index.html",
    "zh/index.html",
    "demo/index.html",
    "zh/demo/index.html",
    "schedule.en.html",
    "schedule.zh-CN.html",
    "favicon.svg",
}


def build(folder):
    assert not list(folder.iterdir())
    for name in FILES:
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(name.encode() + b"\r\n\x00\xff")


class PreviewTests(unittest.TestCase):
    def test_default_is_offline_and_cleans_up(self):
        with (
            patch.object(site.build_site, "build", side_effect=build) as builder,
            patch.object(site, "git", side_effect=AssertionError("Git called")),
            patch("sys.stdout", new_callable=io.StringIO) as output,
        ):
            self.assertEqual(site.main(["--remote", "unused"]), 0)
            self.assertEqual(output.getvalue().splitlines()[1:], sorted(FILES))
            self.assertIn("Dry run", output.getvalue())
            self.assertFalse(builder.call_args.args[0].exists())

    def test_no_abbreviated_push(self):
        with patch("sys.stderr", io.StringIO()), self.assertRaises(SystemExit):
            site.main(["--pu"])

    def test_build_error_does_not_disclose_paths_or_call_git(self):
        with (
            patch.object(site.build_site, "build", side_effect=KeyError("private")),
            patch.object(site, "git", side_effect=AssertionError("Git called")),
            patch("sys.stderr", new_callable=io.StringIO) as errors,
        ):
            self.assertEqual(site.main(["--push"]), 1)
            self.assertIn("build failed", errors.getvalue())
            self.assertNotIn("private", errors.getvalue())

    def test_unexpected_or_incomplete_output_stops_before_git(self):
        def invalid(folder):
            build(folder)
            change(folder)

        for change in (
            lambda path: (path / "zh/index.html").unlink(),
            lambda path: (path / "demo/private.txt").touch(),
            lambda path: (path / "other").mkdir(),
        ):
            with (
                self.subTest(change=change),
                patch.object(site.build_site, "build", side_effect=invalid),
                patch.object(site, "git", side_effect=AssertionError("Git called")),
                patch("sys.stderr", io.StringIO()),
            ):
                self.assertEqual(site.main(["--push"]), 1)

    def test_reject_file_and_directory_links_before_traversal(self):
        for name in ("index.html", "zh"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temp:
                folder = Path(temp) / "site"
                folder.mkdir()
                build(folder)
                path = folder / name
                target = path.rename(Path(temp) / "outside")
                try:
                    path.symlink_to(target, target_is_directory=target.is_dir())
                except OSError:
                    self.skipTest("Symlink creation unavailable")
                with self.assertRaisesRegex(ValueError, "Links"):
                    site.validate(folder)


@unittest.skipUnless(shutil.which("git"), "Git required")
class PublishTests(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(temp) / "source"
        self.root.mkdir()
        self.remote = Path(temp) / "pages repo.git"
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env.update(
            GIT_CONFIG_GLOBAL=os.devnull,
            GIT_CONFIG_NOSYSTEM="1",
            GIT_ALLOW_PROTOCOL="file",
            GIT_AUTHOR_NAME="Example Author",
            GIT_AUTHOR_EMAIL="author@example.test",
            GIT_COMMITTER_NAME="Example Committer",
            GIT_COMMITTER_EMAIL="committer@example.test",
        )
        self.enterContext(patch.dict(os.environ, env, clear=True))
        self.enterContext(patch.object(site, "ROOT", self.root))
        self.enterContext(patch.object(site.build_site, "build", side_effect=build))
        self.enterContext(patch("sys.stdout", io.StringIO()))
        self.errors = self.enterContext(patch("sys.stderr", io.StringIO()))
        self.git("init", "--template=", "-b", "gh-pages")
        self.git("init", "--template=", "--bare", str(self.remote))
        self.git("remote", "add", "origin", str(self.root / "unused.git"))
        self.git("remote", "set-url", "--push", "origin", str(self.remote))
        self.args = ["--push", "--remote", str(self.remote)]

    def git(self, *args, remote=False):
        return subprocess.run(
            ["git", *args],
            cwd=self.remote if remote else self.root,
            capture_output=True,
            check=True,
        ).stdout

    def seed(self, name="index.html", content="old"):
        (self.root / name).write_text(content, encoding="utf-8")
        self.git("add", "--", name)
        self.git("commit", "-m", "Seed Pages")
        self.git("push", "origin", "gh-pages")
        return self.tip()

    def tip(self):
        return self.git("rev-parse", site.BRANCH, remote=True).strip()

    def test_publish_exact_bytes_preserves_parent_and_local_index(self):
        parent = self.seed()
        (self.root / "private").write_text("local", encoding="utf-8")
        self.git("add", "private")
        index = self.root / ".git/index"
        before = index.read_bytes()
        with patch.dict(os.environ, GIT_INDEX_FILE=str(index), GIT_DIR=str(index.parent)):
            self.assertEqual(site.main(self.args), 0, self.errors.getvalue())
        self.assertEqual(index.read_bytes(), before)
        self.assertEqual(self.git("rev-parse", "HEAD").strip(), parent)
        self.assertEqual((self.root / "index.html").read_text(encoding="utf-8"), "old")
        tip = self.tip()
        self.assertNotEqual(tip, parent)
        info = self.git("log", "-1", "--format=%P %an %ce", "gh-pages", remote=True)
        self.assertEqual(info.strip(), parent + b" Example Author committer@example.test")
        names = self.git("ls-tree", "-r", "--name-only", "gh-pages", remote=True)
        self.assertEqual(set(names.decode().splitlines()), FILES)
        for name in FILES:
            blob = self.git("show", "gh-pages:" + name, remote=True)
            self.assertEqual(blob, name.encode() + b"\r\n\x00\xff")
        self.assertEqual(site.main(self.args), 0)
        self.assertEqual(self.tip(), tip)

    def test_origin_push_url_and_source_local_identity(self):
        self.seed()
        for role in ("AUTHOR", "COMMITTER"):
            for field in ("NAME", "EMAIL"):
                del os.environ[f"GIT_{role}_{field}"]
        self.git("config", "--local", "user.name", "Local Author")
        self.git("config", "--local", "user.email", "local@example.test")
        config = self.root / ".git/config"
        before = config.read_bytes()
        self.assertEqual(site.main(["--push"]), 0, self.errors.getvalue())
        self.assertEqual(config.read_bytes(), before)
        info = self.git("log", "-1", "--format=%an %ce", "gh-pages", remote=True)
        self.assertEqual(info.strip(), b"Local Author local@example.test")

    def test_missing_branch_is_not_created(self):
        self.assertEqual(site.main(self.args), 1)
        self.assertIn("fetch", self.errors.getvalue())
        self.assertFalse(self.git("for-each-ref", remote=True))

    def test_missing_identity_does_not_publish(self):
        parent = self.seed()
        del os.environ["GIT_AUTHOR_EMAIL"]
        os.environ.pop("EMAIL", None)
        self.assertEqual(site.main(self.args), 1)
        self.assertIn("identity", self.errors.getvalue())
        self.assertEqual(self.tip(), parent)

    def test_unknown_file_is_not_deleted(self):
        parent = self.seed("CNAME")
        self.assertEqual(site.main(self.args), 1)
        self.assertIn("Unknown", self.errors.getvalue())
        self.assertEqual(self.tip(), parent)

    def test_remote_link_in_allowed_location_is_rejected(self):
        self.seed()
        blob = self.git("rev-parse", "HEAD:index.html").decode().strip()
        self.git("update-index", "--cacheinfo", f"120000,{blob},index.html")
        self.git("commit", "-m", "Link")
        self.git("push", "origin", "gh-pages")
        parent = self.tip()
        self.assertEqual(site.main(self.args), 1)
        self.assertIn("Unknown", self.errors.getvalue())
        self.assertEqual(self.tip(), parent)

    def test_concurrent_update_wins(self):
        self.seed()
        run = site.git

        def advance(repo, command, *args, **kwargs):
            if command == "push":
                self.new_tip = self.seed(content="newer")
            return run(repo, command, *args, **kwargs)

        with patch.object(site, "git", side_effect=advance):
            self.assertEqual(site.main(self.args), 1)
        self.assertIn("push", self.errors.getvalue())
        self.assertEqual(self.tip(), self.new_tip)
