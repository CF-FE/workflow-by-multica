"""Exercise the repository as a standalone V3 source, without remote access."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
with patch.object(sys, "path", [str(ROOT / "deployment/dsh-ops"), str(ROOT / "scripts"), *sys.path]):
    import fanren_skill_read as reader
    import sync_contracts as sync


class Sources(unittest.TestCase):
    def test_pinned_packages(self):
        self.assertEqual(reader.REMOTE, f"git@github.com:CF-FE/{sync.REPOSITORY}.git")
        for name in reader.PINS:
            reader.verified(ROOT / reader.source_path(name, "review"), name)
        audio = "fanren-audio"
        writer = ROOT / reader.source_path(audio, "writer")
        reader.verified(writer, audio, {audio: reader.AUDIO_PIN})
        self.assertNotEqual(writer, ROOT / reader.source_path(audio, "review"))

    def test_dispatch_rules_agree(self):
        for filename in ("docs/v3/project-collaboration-proposal.md",
                         "skills/workspace-coordination/SKILL.md",
                         "skills/multica-backend/SKILL.md",
                         "deployment/workspace-prompts/fanren-project.txt"):
            with self.subTest(file=filename):
                rules = (ROOT / filename).read_text()
                self.assertIn("同级不互设前置", rules)
                self.assertIn("父级核收", rules)
                self.assertNotIn("才设硬依赖", rules)

    def test_role_sources(self):
        base = ROOT / "roles/herdr-4-codexcloud/docs/worker-library/roles"
        index = json.loads((base / "index.json").read_bytes())
        for entry in [index["common"], *index["roles"]]:
            self.assertTrue((base / entry["resource"]).is_file(), entry["resource"])

    def test_all_contracts_render_from_one_commit(self):
        self.assertEqual(set(sync.SOURCES), set(sync.IDS))
        self.assertEqual(set(sync.IDS.values()), set(sync.LEGACY))
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            for folder in ("docs/v3", "projects/fanren-work"):
                shutil.copytree(ROOT / folder, repo / folder,
                                ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "views"))

            def git(*args):
                return subprocess.check_output(["git", "-c", "core.hooksPath=/dev/null",
                    "-c", "commit.gpgsign=false", "-c", "user.name=Fixture",
                    "-c", "user.email=test@example.com", *args], cwd=repo).decode().strip()
            git("init", "-q")
            git("add", ".")
            git("commit", "-qm", "isolated contracts")
            head = git("rev-parse", "HEAD")
            for path in sync.SOURCES:
                src = sync.Source(repo, sync.REPOSITORY, path, head)
                page = src.render(src.version())
                self.assertIn(f"/workflow-by-multica/blob/{head}/{path}", page)
                if src.folder == sync.SPECIFIC:
                    self.assertIn(f"/workflow-by-multica/blob/{head}/docs/v3/contracts/delivery.md", page)
