import json
from pathlib import Path
import runpy
import unittest
import tempfile


PROMPTS = Path(__file__).resolve().parents[1] / "deployment/workspace-prompts"
SOURCE = runpy.run_path(str(PROMPTS / "review-prompt-source.py"))


class ReviewRoutingTest(unittest.TestCase):
    def setUp(self):
        self.step = {
            "status_key": "in_review",
            "instructions": "通过后进入 {{status:done}}",
            "handler": {"type": "squad", "id": SOURCE["QUALITY_TEAM"]},
            "route_by_instructions": True,
        }
        self.workflow = {"id": "review", "steps": [self.step, {"status_key": "done"}]}

    def test_team_requires_leader_and_member_delivery(self):
        check = SOURCE["check_team"]
        config = {"id": "mac", "role": "review"}
        team = dict(id=SOURCE["QUALITY_TEAM"], workspace_id=SOURCE["WORKSPACE"],
                    leader_id="win", handoff_mode="leader", instructions="dispatch")
        members = [dict(member_type="agent", member_id="win", role="leader"),
                   dict(member_type="agent", member_id="mac", role="review")]
        rows = [dict(member_id=m["member_id"], is_leader=m["role"] == "leader",
                     brief="dispatch") for m in members]
        briefs = dict(handoff_mode="leader", briefs=rows)
        check(team, members, briefs, config, "dispatch")
        for changed in (rows[:1], [rows[0], dict(rows[1], brief="stale")],
                        [rows[0], dict(rows[1], is_leader=True)]):
            with self.assertRaises(SystemExit):
                check(team, members, dict(briefs, briefs=changed), config, "dispatch")
        for change in (dict(handoff_mode="direct"), dict(instructions="dispatch dispatch")):
            with self.assertRaises(SystemExit):
                check(dict(team, **change), members, briefs, config, "dispatch")

    def test_mac_rejects_wrong_runtime_permissions_or_missing_skill(self):
        config = json.loads((PROMPTS / "mac-reviewer.json").read_text())
        check = SOURCE["check_mac"]
        ws = SOURCE["WORKSPACE"]
        agent = dict(config["agent"], workspace_id=ws, id=config["id"], instructions="expected",
                     invocation_targets=[dict(target_type="workspace", target_id=ws)])
        skills = [dict(name=name, enabled=True) for name in config["skills"]]
        check(config, agent, skills, "expected")
        check(config, dict(agent, model="gpt-6.1-terra", thinking_level=""), skills, "expected")
        check(config, dict(agent, model="other", thinking_level="medium"), skills, "expected")
        for change in (dict(runtime_id="other"), dict(custom_args=[]), dict(invocation_targets=[]),
                       dict(permission_mode="private"), dict(instructions="old")):
            with self.assertRaises(SystemExit):
                check(config, dict(agent, **change), skills, "expected")
        with self.assertRaises(SystemExit):
            check(config, agent, skills[:-1], "expected")

    def test_fixed_or_missing_routing_rejected_even_when_instructions_match(self):
        check = SOURCE["check_review"]
        check(self.workflow, "review", self.step["instructions"])
        for change in ({"route_by_instructions": False}, {"next_status_key": "done"},
                       {"back_status_key": "in_progress"}, {"handler": {"type": "none"}}):
            with self.subTest(change=change), self.assertRaises(SystemExit):
                changed = dict(self.workflow, steps=[dict(self.step, **change), self.workflow["steps"][1]])
                check(changed, "review", self.step["instructions"])

    def test_missing_reference_rejected(self):
        self.workflow["steps"].pop()
        with self.assertRaisesRegex(SystemExit, "unavailable.*done"):
            SOURCE["check_review"](self.workflow, "review", self.step["instructions"])

    def test_every_review_includes_one_common_route_with_all_outcomes(self):
        data = json.loads((PROMPTS / "review-workflows.json").read_text())
        for workflow, keys in data["workflows"].items():
            with self.subTest(workflow=workflow):
                self.assertEqual(keys.count("review_routes"), 1)
                for status in ("done", "in_progress", "in_review", "blocked"):
                    self.assertIn("{{status:" + status + "}}", data["paragraphs"]["review_routes"])

    def project(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        folder = Path(temp.name) / "deployment/workspace-prompts"
        folder.mkdir(parents=True)
        reviewer = next(iter(SOURCE["project_sources"]()[1]))
        project = {
            "workflows": {"test": ["example", "review_routes"]},
            "paragraphs": {"example": "project-only"},
            "dsh": {reviewer: ["workspace-prompts/extra.txt"]},
        }
        for name in ("mac-reviewer.txt", "quality-routing.txt", "extra.txt"):
            (folder / name).write_text("project-only")
        (folder / "delivery-handoff.json").write_text('{"extra": "project-only"}')
        return folder, project, reviewer

    def test_project_extension_is_explicit_and_shared_workflows_are_unchanged(self):
        folder, project, reviewer = self.project()
        (folder / "review-workflows.json").write_text(json.dumps(project))
        base, reviewers, _, common = SOURCE["project_sources"]()
        _, _, _, merged = SOURCE["project_sources"](folder.parents[1])
        self.assertNotIn("test", common)
        self.assertNotIn("project-only", "".join(common.values()))
        for key in base["workflows"]:
            self.assertEqual(merged[key], common[key])
        self.assertTrue(merged["test"].startswith("project-only\n"))
        self.assertIn("{{status:done}}", merged["test"])
        self.assertIn("extra", json.loads(merged["delivery-handoff"]))
        for name in ("mac-reviewer", "quality-routing", reviewer):
            self.assertTrue(merged[name].endswith("\n\nproject-only"))
        for name in reviewers.keys() - {reviewer}:
            self.assertEqual(merged[name], common[name])

    def test_reject_overrides_unknown_routes_and_escaping_paths(self):
        folder, project, reviewer = self.project()
        (folder.parents[1] / "private.txt").write_text("private")
        for change in (dict(paragraphs={"review_routes": "replacement"}),
                       dict(workflows={"test": ["example"]}),
                       dict(workflows={"mac-reviewer": ["review_routes"]}),
                       dict(dsh={reviewer: ["../private.txt"]}),
                       dict(dsh={"unknown": ["workspace-prompts/extra.txt"]})):
            with self.subTest(change=change), self.assertRaises(ValueError):
                (folder / "review-workflows.json").write_text(json.dumps(dict(project, **change)))
                SOURCE["project_sources"](folder.parents[1])
