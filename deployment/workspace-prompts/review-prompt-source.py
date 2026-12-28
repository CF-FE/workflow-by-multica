"""Render workflow text and verify each reviewer's own live responsibilities."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parent


def check_review(site, workflow, workflow_id, expected):
    steps = workflow["steps"]
    reviews = [step for step in steps if step["status_key"] == "in_review"]
    if workflow.get("workspace_id") != site["workspace"] or workflow["id"] != workflow_id or len(reviews) != 1:
        raise SystemExit(f"{workflow_id}: expected one in_review step on the requested workflow")
    actual = workflow.get("project_ids")
    if not isinstance(actual, list) or sorted(actual) != sorted(site["project_ids"][workflow_id]):
        raise SystemExit(f"{workflow_id}: unexpected project bindings")
    step = reviews[0]
    if step.get("handler") != {"type": "squad", "id": site["quality_team"]}:
        raise SystemExit(f"{workflow_id}: review handler differs from the quality squad")
    if step.get("route_by_instructions") is not True or step.get("next_status_key") or step.get("back_status_key"):
        raise SystemExit(f"{workflow_id}: expected instruction routing without fixed next/back")
    if step.get("instructions") != expected:
        raise SystemExit(f"{workflow_id}: workflow review instructions differ")
    missing = set(re.findall(r"\{\{status:([^}]+)\}\}", expected)) - {s["status_key"] for s in steps}
    if missing:
        raise SystemExit(f"{workflow_id}: unavailable review statuses: {sorted(missing)}")


def cli_json(site, *args):
    command = ["multica", "--workspace-id", site["workspace"], *args, "--output", "json"]
    return json.loads(subprocess.check_output(command))


def check_team(site, team, members, briefs, config, routing):
    agents = {m["member_id"]: m["role"] for m in members if m["member_type"] == "agent"}
    if (team["id"] != site["quality_team"] or team["workspace_id"] != site["workspace"]
            or team["handoff_mode"] != "leader" or briefs["handoff_mode"] != "leader"
            or agents.get(config["id"]) != config["role"] or team["leader_id"] == config["id"]
            or team["instructions"].count(routing) != 1):
        raise SystemExit("quality team role, handoff or dispatch instructions differ")
    rows = briefs["briefs"]
    if ({r["member_id"] for r in rows} != set(agents)
            or [r["member_id"] for r in rows if r["is_leader"]] != [team["leader_id"]]
            or any(routing not in r["brief"] for r in rows)):
        raise SystemExit("quality team briefs incomplete")


def check_mac(site, config, agent, skills, prompt):
    expected = dict(config["agent"], id=config["id"], workspace_id=site["workspace"], instructions=prompt,
                    invocation_targets=[{"target_type": "workspace", "target_id": site["workspace"]}])
    for key, value in expected.items():
        if agent.get(key) != value:
            raise SystemExit(f"Mac reviewer differs: {key}")
    if sorted(s["name"] for s in skills if s["enabled"]) != sorted(config["skills"]):
        raise SystemExit("Mac reviewer skills differ")


def project_extension(project_dir, root, site, workflows, handoff, texts, reviewers):
    project_root = project_dir.resolve(strict=True)
    matches = [rule for path, rule in site["projects"].items() if (root / path).resolve() == project_root]
    if len(matches) != 1 or root.is_relative_to(project_root):
        raise ValueError("expected one independently bound project")
    rule, = matches
    deploy = project_root / "deployment"

    def read(relative):
        if relative not in rule["sha256"]:
            raise ValueError(f"unbound project file: {relative}")
        path = deploy / relative
        if path.resolve(strict=True) != path or not path.is_relative_to(deploy) or not path.is_file():
            raise ValueError(f"invalid project file: {relative}")
        content = path.read_bytes()
        if hashlib.sha256(content).hexdigest() != rule["sha256"][relative]:
            raise ValueError(f"project file differs from binding: {relative}")
        return content.decode("utf-8")

    project = json.loads(read("workspace-prompts/review-workflows.json"))
    if set(project["workflows"]) != set(rule["workflows"]) or project.get("dsh", {}) != rule["dsh"]:
        raise ValueError("project routing differs from binding")
    for key in ("paragraphs", "workflows"):
        extend(workflows[key], project[key])
    extend(handoff, json.loads(read("workspace-prompts/delivery-handoff.json")))
    heading = project_heading(project_root.name)
    for name in ("mac-reviewer", "quality-routing"):
        extra = read(f"workspace-prompts/{name}.txt").rstrip()
        if extra:
            texts[name] += heading + extra
    for reviewer, paths in rule["dsh"].items():
        if reviewer not in reviewers or not isinstance(paths, list) or not paths:
            raise ValueError(f"invalid reviewer extension: {reviewer}")
        texts[reviewer] += heading.rstrip("\n")
        for relative in paths:
            if Path(relative).is_absolute() or Path(relative).suffix not in (".md", ".txt"):
                raise ValueError(f"invalid prompt path: {relative}")
            texts[reviewer] = texts[reviewer].removesuffix("\n") + "\n\n" + read(relative)


def project_heading(name):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*", name):
        raise ValueError("invalid project directory")
    return f"\n\n## 项目专项规则 · {name}\n以下仅约束 {name} 项目内的工具与交付。其他项目跳过本节，按本岗通用职责和原卡授权独立核验。不得跨项目取件。\n\n"


def project_sources(project_dir=None, binding=None):
    workflows = json.loads((ROOT / "review-workflows.json").read_bytes())
    handoff = json.loads((ROOT / "delivery-handoff.json").read_bytes())
    texts, site, reviewers = {}, {}, {}
    if binding is not None:
        root = binding.resolve(strict=True).parent
        site = json.loads(binding.read_bytes())
        if not site.get("workspace") or not site.get("quality_team"):
            raise ValueError("missing workspace or team")
        mapping = site["workflows"]
        if set(mapping) != set(workflows["workflows"]) or len(set(mapping.values())) != len(mapping):
            raise ValueError("workflow binding must map each template once")
        workflows["workflows"] = {mapping[k]: v for k, v in workflows["workflows"].items()}
        site["mac"] = json.loads((root / "mac-reviewer.json").read_bytes())
        reviewers = json.loads((root / "dsh-reviewers.json").read_bytes())
        if site["attachment"]["agent"] not in reviewers or not site["attachment"]["runtime"] or not site["mac"]["id"]:
            raise ValueError("missing reviewer binding")
        for name in ("mac-reviewer", "quality-routing"):
            texts[name] = (root / (name + ".txt")).read_text().rstrip()
        reviewer_text = (root / "dsh-reviewer.txt").read_text().removesuffix("\n")
        for reviewer in reviewers:
            texts[reviewer] = reviewer_text
            if reviewer == site["attachment"]["agent"]:
                first, rest = reviewer_text.split("\n\n", 1)
                dedicated = (root / "dsh-review-attachments.txt").read_text().rstrip()
                texts[reviewer] = "\n\n".join((first, dedicated, rest))
    if project_dir is not None:
        if not binding:
            raise ValueError("project loading requires --binding")
        project_extension(project_dir, root, site, workflows, handoff, texts, reviewers)
    for workflow_id, order in workflows["workflows"].items():
        if binding:
            projects = site["project_ids"][workflow_id]
            if (not isinstance(projects, list) or len(projects) != len(set(projects))
                    or not all(isinstance(x, str) and x.strip() for x in projects)):
                raise ValueError("invalid project bindings")
        if workflow_id in texts or workflow_id in ("delivery-handoff", "review-workflows"):
            raise ValueError(f"reserved workflow ID: {workflow_id}")
        if not isinstance(order, list) or order.count("review_routes") != 1:
            raise ValueError(f"{workflow_id}: expected one review_routes paragraph")
        texts[workflow_id] = "\n".join(workflows["paragraphs"][key] for key in order)
    for name, data in (("review-workflows", workflows), ("delivery-handoff", handoff)):
        texts[name] = json.dumps(data, ensure_ascii=False, indent=2)
    return workflows, reviewers, site, texts


def extend(common, additions):
    duplicate = common.keys() & additions.keys()
    if duplicate:
        raise ValueError(f"project cannot replace existing keys: {sorted(duplicate)}")
    common.update(additions)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("render", "lint", "check"))
    parser.add_argument("id", nargs="?", help="Workflow or DSH reviewer ID, review-workflows, delivery-handoff, quality-routing or mac-reviewer")
    parser.add_argument("--binding", type=Path, help="Trusted workspace binding file")
    parser.add_argument("--project-dir", type=Path, help="Project checkout with deployment/workspace-prompts")
    args = parser.parse_args()
    if (args.command == "render") != (args.id is not None):
        parser.error("only render requires an ID")
    if args.command != "lint" and not args.binding:
        parser.error("render and check require --binding")
    try:
        workflows, reviewers, site, texts = project_sources(args.project_dir, args.binding)
    except (OSError, TypeError, ValueError, KeyError) as exc:
        parser.error(str(exc))
    if args.command == "render":
        if args.id not in texts:
            parser.error("unknown render target")
        sys.stdout.buffer.write(texts[args.id].encode("utf-8"))
        return
    if args.command == "lint":
        for workflow_id in workflows["workflows"]:
            report(workflow_id, texts[workflow_id])
        return

    config = site["mac"]
    binding = site["attachment"]
    routing = texts["quality-routing"]
    team_id = site["quality_team"]
    check_team(site, cli_json(site, "squad", "get", team_id), cli_json(site, "squad", "member", "list", team_id),
               cli_json(site, "squad", "briefs", team_id), config, routing)
    mac = config["id"]
    prompt = texts["mac-reviewer"]
    agent = cli_json(site, "agent", "get", mac)
    check_mac(site, config, agent, cli_json(site, "agent", "skills", "list", mac), prompt)
    # Model selection is maintained in Multica independently of reviewer permissions.
    print(f"{mac} model={agent.get('model') or 'default'} effort={agent.get('thinking_level') or 'default'}")
    report(site["quality_team"], routing)
    report(mac, prompt)

    for reviewer_id, role in reviewers.items():
        agent = cli_json(site, "agent", "get", reviewer_id)
        expected = texts[reviewer_id]
        if reviewer_id == binding["agent"]:
            if agent["runtime_id"] != binding["runtime"] or agent["workspace_id"] != site["workspace"]:
                raise SystemExit(f"{reviewer_id}: attachment runtime differs")
        if agent["workspace_id"] != site["workspace"] or agent["id"] != reviewer_id or agent["instructions"] != expected:
            raise SystemExit(f"{reviewer_id}: reviewer instructions differ")
        if agent["model"] != role["model"] or agent["description"] != role["description"]:
            raise SystemExit(f"{reviewer_id}: reviewer model or description differs")
        report(reviewer_id, expected)

    for workflow_id in workflows["workflows"]:
        expected = texts[workflow_id]
        workflow = cli_json(site, "workflow", "get", workflow_id)
        check_review(site, workflow, workflow_id, expected)
        report(workflow_id, expected)


def report(object_id, text):
    print(f"{object_id} {len(text)} {hashlib.sha256(text.encode('utf-8')).hexdigest()}")


if __name__ == "__main__":
    main()
