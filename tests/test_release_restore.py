"""Offline rollback drill for a reviewed single-package --inspect reader.

Supply RESTORE_REPO (local), RESTORE_BINDING, RESTORE_BINDING_SHA256 and
RESTORE_CANDIDATE (full commit with the same approved reader and payload).
The candidate binding exists only in the drill. No signing or live dispatch.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest


host = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/project_packages.py"))


@unittest.skipUnless("RESTORE_BINDING" in os.environ, "requires an independently pinned host binding")
class ReleaseRestore(unittest.TestCase):
    def test_switch_back_and_recover(self):
        repo = Path(os.environ["RESTORE_REPO"]).resolve(strict=True)
        raw = Path(os.environ["RESTORE_BINDING"]).read_bytes()
        self.assertEqual(sha256(raw).hexdigest(), os.environ["RESTORE_BINDING_SHA256"])
        original = json.loads(raw)
        old = original["revision"]
        new = os.environ["RESTORE_CANDIDATE"]
        self.assertRegex(new, r"^[a-f0-9]{40}$")
        self.assertNotEqual(old, new)
        self.assertEqual(host["git"](repo, "remote", "get-url", "origin").decode().strip(),
                         original["repository"])
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            for revision in (old, new):
                release = base / revision
                release.mkdir()
                source = release / "source"
                git = ["git", "-c", "core.hooksPath=/dev/null", "-c", "protocol.allow=never",
                       "-c", "protocol.file.allow=always"]
                subprocess.run([*git, "clone", "-q", "--local", "--no-hardlinks", "--no-checkout",
                                str(repo), str(source)], check=True)
                subprocess.run([*git, "-C", str(source), "checkout", "-q", "--detach", revision],
                               check=True)
                host["git"](source, "remote", "set-url", "origin", original["repository"])
                binding = dict(original, revision=revision)
                (release / "binding.json").write_bytes(raw if revision == old else json.dumps(binding).encode())
                host["preflight"](binding, source)

            with self.assertRaisesRegex(ValueError, "wrong Git"):
                host["preflight"](original, base / new / "source")
            for index, revision in enumerate((old, new, old, new)):
                pending = base / "pending"
                pending.write_text(revision)
                pending.replace(base / "active")
                current = base / (base / "active").read_text()
                binding = json.loads((current / "binding.json").read_bytes())
                self.assertEqual(binding, dict(original, revision=revision))
                self.check_fresh_copies(current / "source", binding, base / f"run-{index}")

    def check_fresh_copies(self, source, binding, run):
        host["preflight"](binding, source)
        reader = source / binding["reader"]["path"]
        command = [sys.executable, "-IBS", str(reader)]
        claim = json.loads(subprocess.check_output(
            [*command, "--release-evidence", "--revision", binding["revision"]], cwd=source))
        host["verify_release"](binding, claim, source)
        name, = binding["packages"]
        scope = binding["workspace"], binding["project"]
        seen = set()
        for index, agent in enumerate(binding["roles"]):
            mode = host["access"](binding, *scope, agent, name)
            with self.assertRaises(PermissionError):
                host["access"](binding, scope[0], scope[1] + "-other", agent, name)
            folder = run / str(index)
            folder.mkdir(parents=True)
            path = folder / "SKILL.md"
            data = ((source / "skills" / name / "SKILL.md").read_bytes() if mode == "full"
                    else claim["excerpts"][name].encode())
            path.write_bytes(data)
            inspect = [*command, "--inspect", str(folder), "--expect"]
            receipt = json.loads(subprocess.check_output([*inspect, mode], cwd=run))
            self.assertEqual(receipt["copy"], mode)
            self.assertEqual(receipt["sha256"], sha256(data).hexdigest())
            opposite = "full" if mode == "review" else "review"
            wrong = subprocess.run([*inspect, opposite], cwd=run, capture_output=True)
            self.assertEqual(wrong.returncode, 2)
            self.assertIn(b"wrong package or access level", wrong.stderr)
            seen.add(mode)
        self.assertEqual(seen, {"full", "review"})
