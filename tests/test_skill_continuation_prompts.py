import argparse
import runpy
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import UUID


ROOT = Path(__file__).resolve().parents[1]
PROMPTS = runpy.run_path(str(ROOT / "skills/workspace-coordination/scripts/check_continuation.py"))
AGENT = UUID(int=1)


class ContinuationPromptsTest(unittest.TestCase):
    def test_removed_handoff_does_not_read_draft_or_dispatch(self):
        with patch("sys.argv", ["check", "handoff", "--content-file", "draft"]), \
                patch("sys.stderr"), patch("subprocess.check_output") as cli:
            with self.assertRaises(SystemExit) as error:
                PROMPTS["main"]()
            self.assertEqual(error.exception.code, 2)
            cli.assert_not_called()

    def test_recheck_uses_injected_identity_and_is_read_only(self):
        args = ["check", "recheck", "--issue", str(UUID(int=2)), "--parent", str(UUID(int=3)),
                "--owner", str(AGENT), "--at", "2026-12-04T11:30:00+08:00", "--action", "复查"]
        with patch("sys.argv", args), patch.dict("os.environ", MULTICA_CLI_PATH="native-cli"), \
                patch("subprocess.check_output", return_value=b"[]") as cli, patch("builtins.print"):
            PROMPTS["main"]()
            cli.assert_called_once_with(["native-cli", "issue", "wakeup", "list", str(UUID(int=2)),
                                         "--output", "json"], timeout=30)

    def test_only_the_new_action_with_matching_native_schedule_is_confirmed(self):
        args = argparse.Namespace(issue=UUID(int=2), parent=UUID(int=3), owner=AGENT,
                                  at=PROMPTS["instant"]("2026-12-04T11:30:00+08:00"),
                                  action="核观察人资格", old_wakeup=UUID(int=4))
        row = dict(id=str(UUID(int=5)), issue_id=str(args.issue), parent_comment_id=str(args.parent),
                   agent_id=str(AGENT), kind="at", mode="once", enabled=True,
                   next_fire_at="2026-12-04T03:30:00Z", instruction="到点核观察人资格")
        self.assertIn(row["id"], PROMPTS["recheck"]([row], args))
        for change in [dict(enabled=False), dict(id=str(args.old_wakeup)), dict(parent_comment_id=None),
                       dict(issue_id="other"), dict(agent_id="other"), dict(instruction="核负责人收件"),
                       dict(next_fire_at="2026-12-04T03:15:00Z"), dict(next_fire_at=None),
                       dict(kind="event"), dict(mode="recurring")]:
            with self.subTest(change=change):
                self.assertIn("提示", PROMPTS["recheck"]([{**row, **change}], args))
        self.assertIn("提示", PROMPTS["recheck"]([], args))

    def test_requires_timezone(self):
        with self.assertRaises(argparse.ArgumentTypeError):
            PROMPTS["instant"]("2026-12-04T11:30:00")
