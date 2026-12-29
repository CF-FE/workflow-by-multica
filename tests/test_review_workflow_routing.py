import hashlib
import subprocess
import sys
import json
from pathlib import Path
import runpy
import unittest
import tempfile


PROMPTS = Path(__file__).resolve().parents[1] / "deployment/workspace-prompts"
SOURCE = runpy.run_path(str(PROMPTS / "review-prompt-source.py"))


class ReviewRoutingTest(unittest.TestCase):
    def setUp(self):
        self.site = {"workspace": "demo", "quality_team": "team", "project_ids": {"review": ["x", "y"]}}
        self.step = {
            "status_key": "in_review",
            "instructions": "通过后进入 {{status:done}}",
            "handler": {"type": "squad", "id": self.site["quality_team"]},
            "route_by_instructions": True,
        }
        self.workflow = {"workspace_id": "demo", "id": "review", "project_ids": ["y", "x"], "steps": [self.step, {"status_key": "done"}]}

    def test_wrong_project_binding_is_rejected(self):
        for actual in (None, ["x"], ["x", "z"], ["x", "y", "y"]):
            with self.subTest(actual=actual), self.assertRaisesRegex(SystemExit, "unexpected project"):
                SOURCE["check_review"](self.site, dict(self.workflow, project_ids=actual),
                                       "review", self.step["instructions"])

    def test_team_requires_leader_and_member_delivery(self):
        check = SOURCE["check_team"]
        config = {"id": "mac", "role": "review"}
        team = dict(id=self.site["quality_team"], workspace_id=self.site["workspace"],
                    leader_id="win", handoff_mode="leader", instructions="dispatch")
        members = [dict(member_type="agent", member_id="win", role="leader"),
                   dict(member_type="agent", member_id="mac", role="review")]
        rows = [dict(member_id=m["member_id"], is_leader=m["role"] == "leader",
                     brief="dispatch") for m in members]
        briefs = dict(handoff_mode="leader", briefs=rows)
        check(self.site, team, members, briefs, config, "dispatch")
        for changed in (rows[:1], [rows[0], dict(rows[1], brief="stale")],
                        [rows[0], dict(rows[1], is_leader=True)]):
            with self.assertRaises(SystemExit):
                check(self.site, team, members, dict(briefs, briefs=changed), config, "dispatch")
        for change in (dict(handoff_mode="direct"), dict(instructions="dispatch dispatch")):
            with self.assertRaises(SystemExit):
                check(self.site, dict(team, **change), members, briefs, config, "dispatch")

    def test_mac_rejects_wrong_runtime_permissions_or_missing_skill(self):
        config = dict(id="mac", skills=["review"], agent=dict(runtime_id="host", custom_args=["check"], permission_mode="public_to"))
        check = SOURCE["check_mac"]
        ws = self.site["workspace"]
        agent = dict(config["agent"], workspace_id=ws, id=config["id"], instructions="expected",
                     invocation_targets=[dict(target_type="workspace", target_id=ws)])
        skills = [dict(name=name, enabled=True) for name in config["skills"]]
        check(self.site, config, agent, skills, "expected")
        check(self.site, config, dict(agent, model="gpt-6.1-terra", thinking_level=""), skills, "expected")
        check(self.site, config, dict(agent, model="other", thinking_level="medium"), skills, "expected")
        for change in (dict(runtime_id="other"), dict(custom_args=[]), dict(invocation_targets=[]),
                       dict(permission_mode="private"), dict(instructions="old")):
            with self.assertRaises(SystemExit):
                check(self.site, config, dict(agent, **change), skills, "expected")
        with self.assertRaises(SystemExit):
            check(self.site, config, agent, skills[:-1], "expected")

    def test_fixed_or_missing_routing_rejected_even_when_instructions_match(self):
        check = SOURCE["check_review"]
        check(self.site, self.workflow, "review", self.step["instructions"])
        for change in ({"route_by_instructions": False}, {"next_status_key": "done"},
                       {"back_status_key": "in_progress"}, {"handler": {"type": "none"}}):
            with self.subTest(change=change), self.assertRaises(SystemExit):
                changed = dict(self.workflow, steps=[dict(self.step, **change), self.workflow["steps"][1]])
                check(self.site, changed, "review", self.step["instructions"])

    def test_missing_reference_rejected(self):
        self.workflow["steps"].pop()
        with self.assertRaisesRegex(SystemExit, "unavailable.*done"):
            SOURCE["check_review"](self.site, self.workflow, "review", self.step["instructions"])

    def test_idle_review_pages_before_expanding_uncertain_or_due_cards(self):
        prompt = (PROMPTS / "idle-review.txt").read_text()
        for rule in ("issue list --output json --fields", "status_category", "has_more=false",
                     "每页实收数", "列表不含正文", "首次、变更、到期、有疑点或未结缺口",
                     "无项目、主责未确认或失权", "空派不推定有人保管",
                     "仅旧件或明确指定时核清单", "缺表不催", "ready 为空仍核独立回件"):
            self.assertIn(rule, prompt)
        self.assertNotIn("多步骤可选用", prompt)

    def test_every_review_includes_one_common_route_with_all_outcomes(self):
        data = json.loads((PROMPTS / "review-workflows.json").read_text())
        for workflow, keys in data["workflows"].items():
            with self.subTest(workflow=workflow):
                self.assertEqual(keys.count("review_routes"), 1)
                for status in ("done", "in_progress", "in_review", "blocked"):
                    self.assertIn("{{status:" + status + "}}", data["paragraphs"]["review_routes"])


class BindingTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.binding = self.root / "workspace.json"
        self.site = dict(workspace="demo", quality_team="team", projects={}, project_ids={"first":["p1"], "second":["p2"]},
                         attachment=dict(agent="auditor", runtime="isolated"),
                         workflows={"standard": "first", "decision": "second"})
        (self.root / "mac-reviewer.json").write_text('{"id":"mac"}')
        (self.root / "dsh-reviewers.json").write_text('{"auditor": {}, "another": {}}')
        for name in ("mac-reviewer", "quality-routing", "dsh-reviewer", "dsh-review-attachments"):
            (self.root / (name + ".txt")).write_text("common\n\n" + name)
        self.load = SOURCE["project_sources"]

    def register(self, name, reviewer):
        target = self.root / name / "deployment/workspace-prompts"
        target.mkdir(parents=True)
        project = dict(workflows={name: [name, "review_routes"]}, paragraphs={name: name},
                       dsh={reviewer: ["workspace-prompts/extra.txt"]})
        for file in ("mac-reviewer.txt", "quality-routing.txt", "extra.txt"):
            (target / file).write_text(name)
        (target / "review-workflows.json").write_text(json.dumps(project))
        (target / "delivery-handoff.json").write_text(json.dumps({name: name}))
        self.site["project_ids"][name] = [name]
        self.site["projects"][name] = dict(
            workflows=[name], dsh=project["dsh"],
            sha256={"workspace-prompts/" + f.name: hashlib.sha256(f.read_bytes()).hexdigest()
                    for f in target.iterdir()})
        self.binding.write_text(json.dumps(self.site))
        return self.root / name

    def test_explicit_binding_required(self):
        workflows, roles, site, text = self.load()
        self.assertEqual((roles, site), ({}, {}))
        self.assertEqual(set(workflows["workflows"]), {"standard", "decision"})
        self.assertNotIn("mac-reviewer", text)
        self.binding.write_text("{}")
        with self.assertRaises(ValueError):
            self.load(binding=self.binding)
        for args in (["check"], ["render", "standard"], ["lint", "--project-dir", str(self.root)]):
            result = subprocess.run([sys.executable, "-IB", str(PROMPTS / "review-prompt-source.py"), *args],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 2)
            self.assertIn("--binding", result.stderr)

    def test_existing_template_rendering_and_dedicated_reviewer_order(self):
        project = self.register("alpine", "auditor")
        _, _, _, texts = self.load(project, self.binding)
        self.assertTrue(texts["auditor"].startswith("common\n\ncommon\n\ndsh-review-attachments\n\ndsh-reviewer\n\n## 项目专项规则 · alpine"))
        self.assertIn("其他项目跳过本节", texts["auditor"])
        self.assertEqual(texts["another"], "common\n\ndsh-reviewer")
        self.assertIn("mac-reviewer\n\n## 项目专项规则 · alpine", texts["mac-reviewer"])
        for name, expected in {
            "first": "740e226c09714ed655fce4b77767366615bcb26f00c7f638380a09d4a1dc3a89",
            "second": "b0f234f396bd15b28cb4003442e1ce00f668c4a49af45e2b698ca0a9041f833f",
        }.items():
            for rule in ("在原卡换回原执行者", "排队先等原号", "旧 in_review 后返修失败仍属未交件"):
                self.assertIn(rule, texts[name])
            self.assertEqual(hashlib.sha256(texts[name].encode()).hexdigest(), expected)

    def test_project_report_channel_keeps_shared_review_and_resubmission(self):
        project = self.register("alpine", "auditor")
        file = project / "deployment/workspace-prompts/review-workflows.json"
        config = json.loads(file.read_bytes())
        config["workflows"]["alpine"] = [
            "review_report", "alpine", "report_receipt", "resubmit_or_block", "review_routes"]
        file.write_text(json.dumps(config))
        self.site["projects"]["alpine"]["sha256"]["workspace-prompts/" + file.name] = (
            hashlib.sha256(file.read_bytes()).hexdigest())
        self.binding.write_text(json.dumps(self.site))
        _, _, _, texts = self.load(project, self.binding)
        for name in ("first", "second", "alpine"):
            for rule in ("失败报告须包含", "回复型Run按平台要求用正确parent",
                         "核生效工作流、质量团队队列和实际接手", "旧 in_review 后返修失败仍属未交件",
                         "具名审查员", "自动返工最多3轮"):
                self.assertEqual(texts[name].count(rule), 1)
            self.assertEqual("报告以 /note" in texts[name], name != "alpine")
            self.assertEqual("\nalpine\n" in texts[name], name == "alpine")

    def test_project_isolation(self):
        a = self.register("alpine", "auditor")
        b = self.register("marine", "another")
        _, _, _, base = self.load(binding=self.binding)
        for current, other, target, untouched in ((a, b, "auditor", "another"), (b, a, "another", "auditor")):
            _, _, _, texts = self.load(current, self.binding)
            self.assertNotIn(other.name, "".join(texts.values()))
            self.assertEqual(texts[untouched], base[untouched])
            for key in ("first", "second"):
                self.assertEqual(texts[key], base[key])
            for key in ("mac-reviewer", "quality-routing", target):
                self.assertTrue(texts[key].startswith(base[key] + "\n\n## 项目专项规则 · " + current.name))
                self.assertTrue(texts[key].endswith("\n\n" + current.name))
            self.assertTrue(texts[current.name].startswith(current.name + "\n"))
            self.assertIn(current.name, json.loads(texts["delivery-handoff"]))

    def test_project_cannot_grant_itself_another_role_or_path(self):
        project = self.register("alpine", "auditor")
        with self.assertRaises(ValueError):
            self.load(self.root, self.binding)
        file = project / "deployment/workspace-prompts/review-workflows.json"
        data = json.loads(file.read_bytes())
        for change in (dict(workflows={"first": ["review_routes"]}),
                       dict(paragraphs={"review_routes": "override"}),
                       dict(dsh={"another": ["workspace-prompts/extra.txt"]}),
                       dict(dsh={"auditor": ["../private.txt"]})):
            file.write_text(json.dumps(dict(data, **change)))
            with self.assertRaisesRegex(ValueError, "differs from binding"):
                self.load(project, self.binding)
            self.site["projects"]["alpine"]["sha256"]["workspace-prompts/" + file.name] = hashlib.sha256(file.read_bytes()).hexdigest()
            self.binding.write_text(json.dumps(self.site))
            with self.assertRaises(ValueError):
                self.load(project, self.binding)
