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
            with self.subTest(skill=name):
                original = reader.verified(ROOT / reader.source_path(name), name)
                files = reader.review_files(name, original)
                self.assertEqual(set(files) - {"SKILL.md"},
                                 {"scripts/check_srt.py"} if name == "fanren-subtitle" else set())
                for section in reader.SECTIONS[name]:
                    self.assertIn(section, files["SKILL.md"].decode())
                if name == "fanren-visual":
                    review = files["SKILL.md"].decode()
                    self.assertIn("画面品质", review)
                    self.assertIn("公子已明确否定的版本不得采用", review)
                    self.assertNotIn("cover.py render", review)
                if name == "fanren-audio":
                    self.assertIn(b'0.6.1', original["SKILL.md"])
                    self.assertIn(b"station.py verify", files["SKILL.md"])
                    self.assertNotIn(b"station.py produce", files["SKILL.md"])
                if name == "fanren-subtitle":
                    self.assertEqual(files["scripts/check_srt.py"], original["scripts/check_srt.py"])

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

    def test_project_dispatch_uses_workflow_sources(self):
        prompt = (ROOT / "deployment/workspace-prompts/fanren-project.txt").read_text()
        self.assertIn(f"CF-FE/{sync.REPOSITORY}", prompt)
        self.assertIn("projects/fanren-work/", prompt)
        for folder in ("skills", "deployment/workspace-prompts"):
            for path in (ROOT / folder).rglob("*"):
                if path.suffix not in {".md", ".txt", ".json"}:
                    continue
                with self.subTest(source=path.relative_to(ROOT)):
                    self.assertNotRegex(path.read_text(), r"(?i)github[.]com[:/]CF-FE/multica-4-dot(?:[./#?]|$)")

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
