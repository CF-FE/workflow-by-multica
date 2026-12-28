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
with patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]):
    import sync_contracts as sync


class Sources(unittest.TestCase):
    def test_dispatch_rules_agree(self):
        for filename in ("docs/v3/project-collaboration-proposal.md",
                         "skills/workspace-coordination/SKILL.md",
                         "skills/multica-backend/SKILL.md"):
            with self.subTest(file=filename):
                rules = (ROOT / filename).read_text()
                self.assertIn("同级不互设前置", rules)
                self.assertIn("父级核收", rules)
                self.assertNotIn("才设硬依赖", rules)

    def test_project_sources_are_external(self):
        self.assertFalse((ROOT / "projects").exists() and any((ROOT / "projects").glob("*/skills/*")))
        self.assertEqual(set(sync.SOURCES), {"docs/v3/contracts/delivery.md"})
        for folder in ("skills", "deployment/workspace-prompts"):
            for path in (ROOT / folder).rglob("*"):
                if path.suffix not in {".md", ".txt", ".json"}:
                    continue
                with self.subTest(source=path.relative_to(ROOT)):
                    self.assertNotRegex(path.read_text(), r"(?i)github[.]com[:/]CF-FE/multica-4-dot(?:[./#?]|$)")

    def test_contract_check_is_local_without_site(self):
        with patch.object(sync, "cli", side_effect=AssertionError), patch.object(sync, "git", side_effect=AssertionError):
            with patch.object(sys, "argv", ["sync_contracts.py", "--check"]):
                self.assertEqual(sync.main(), 0)
            for args in (["--manual"], ["--apply"], ["--project-dir", ".", "--check"]):
                with patch.object(sys, "argv", ["sync_contracts.py", *args]), patch.object(sys, "stderr"), self.assertRaises(SystemExit):
                    sync.main()

    def test_role_sources(self):
        base = ROOT / "roles/herdr-4-codexcloud/docs/worker-library/roles"
        index = json.loads((base / "index.json").read_bytes())
        for entry in [index["common"], *index["roles"]]:
            self.assertTrue((base / entry["resource"]).is_file(), entry["resource"])

    def test_all_contracts_render_from_one_commit(self):
        self.assertFalse((ROOT / "scripts/legacy_contract_pages.json").exists())
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            for folder in ("docs/v3",):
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
