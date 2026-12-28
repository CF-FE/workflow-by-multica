import copy
import hashlib
import subprocess
from pathlib import Path
import runpy
import tempfile
import unittest

api = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/project_packages.py"))
digest, access, verify = (api[key] for key in ("tree_digest", "access", "verify_release"))


class Packages(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(["git", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false",
                                        "-c", "user.name=Fixture", "-c", "user.email=fixture@example.com", *args],
                                       cwd=self.root).decode().strip()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.folder = self.root / "skills" / "shared"
        self.folder.mkdir(parents=True)
        files = {"SKILL.md": b"private", "check.py": b"check", "produce.py": b"produce"}
        for key, data in files.items():
            (self.folder / key).write_bytes(data)
        review = {"SKILL.md": b"review", "check.py": b"check"}
        (self.root / "reader.py").write_bytes(b"pass")
        remote = "git@github.com:example/repository.git"
        self.git("init", "-q")
        self.git("remote", "add", "origin", remote)
        self.git("add", ".")
        self.git("commit", "-qm", "sample")
        self.policy = dict(version=api["VERSION"], workspace="one", project="first",
                           repository=remote, revision=self.git("rev-parse", "HEAD"),
                           roles={"author": {"shared": "full"}, "qa": {"shared": "review"}},
                           packages={"shared": dict(tree=digest(files), review=digest(review),
                                                    files=["check.py"])})
        self.claim = dict(copy.deepcopy(self.policy), excerpts={"shared": "review"})

        self.policy["reader"] = dict(path="reader.py", sha256=hashlib.sha256(b"pass").hexdigest())

    def test_wrong_origin_same_tree_different_commit_and_reader(self):
        (self.root / "reader.py").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "reader differs"):
            verify(self.policy, self.claim, self.root)
        (self.root / "reader.py").write_bytes(b"pass")
        self.git("remote", "set-url", "origin", "git@github.com:example/another.git")
        with self.assertRaisesRegex(ValueError, "wrong Git"):
            verify(self.policy, self.claim, self.root)
        self.git("remote", "set-url", "origin", self.policy["repository"])
        self.git("commit", "--allow-empty", "-qm", "same tree")
        with self.assertRaisesRegex(ValueError, "wrong Git"):
            verify(self.policy, self.claim, self.root)

    def test_reject_empty_policy(self):
        for change in (dict(workspace=""), dict(project=""), dict(roles={"qa": {}}),
                       dict(roles={"": {"shared": "full"}}), dict(repository="fake/release"),
                       dict(revision="0"*40)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                verify(dict(self.policy, **change), dict(self.claim, **change), self.root)

    def test_same_name_two_projects(self):
        verify(self.policy, self.claim, self.root)
        other = dict(self.policy, project="second", roles={"author": {"shared": "review"}})
        verify(other, dict(self.claim, project="second", roles=other["roles"]), self.root)
        self.assertEqual(access(self.policy, "one", "first", "author", "shared"), "full")
        self.assertEqual(access(other, "one", "second", "author", "shared"), "review")
        for args in (("one", "second", "author"), ("two", "first", "author"), ("one", "first", "ghost")):
            with self.assertRaises(PermissionError):
                access(self.policy, *args, "shared")

    def test_reject_claimed_role_revision_or_review_tool(self):
        for change in (dict(version="other"), dict(roles={"qa": {"shared": "full"}}),
                       dict(revision="b"*40), dict(excerpts={"shared": "private"}),
                       dict(packages={"../shared": {}})):
            with self.assertRaises(ValueError):
                verify(self.policy, dict(self.claim, **change), self.root)
        self.claim["packages"]["shared"]["files"].append("produce.py")
        with self.assertRaises(ValueError):
            verify(self.policy, self.claim, self.root)

    def test_reject_wrong_files_and_aliases(self):
        target = self.folder / "produce.py"
        target.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "digest"):
            verify(self.policy, self.claim, self.root)
        target.unlink()
        target.symlink_to(self.folder / "check.py")
        with self.assertRaisesRegex(ValueError, "redirected"):
            verify(self.policy, self.claim, self.root)
