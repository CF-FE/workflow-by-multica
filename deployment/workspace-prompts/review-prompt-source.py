"""Render workflow text and verify each reviewer's own live responsibilities."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys


ROOT = Path(__file__).resolve().parent
WORKSPACE = "e25be43b-82b6-419d-9085-bb5c5700b1af"
QUALITY_TEAM = "a6e2a426-e1d8-4e2d-ae90-118567d5f536"


def check_review(workflow, workflow_id, expected):
    steps = workflow["steps"]
    reviews = [step for step in steps if step["status_key"] == "in_review"]
    if workflow["id"] != workflow_id or len(reviews) != 1:
        raise SystemExit(f"{workflow_id}: expected one in_review step on the requested workflow")
    step = reviews[0]
    if step.get("handler") != {"type": "squad", "id": QUALITY_TEAM}:
        raise SystemExit(f"{workflow_id}: review handler differs from the quality squad")
    if step.get("route_by_instructions") is not True or step.get("next_status_key") or step.get("back_status_key"):
        raise SystemExit(f"{workflow_id}: expected instruction routing without fixed next/back")
    if step.get("instructions") != expected:
        raise SystemExit(f"{workflow_id}: workflow review instructions differ")
    missing = set(re.findall(r"\{\{status:([^}]+)\}\}", expected)) - {s["status_key"] for s in steps}
    if missing:
        raise SystemExit(f"{workflow_id}: unavailable review statuses: {sorted(missing)}")


def cli_json(*args):
    command = ["multica", "--workspace-id", WORKSPACE, *args, "--output", "json"]
    return json.loads(subprocess.check_output(command))


def check_team(team, members, briefs, config, routing):
    agents = {m["member_id"]: m["role"] for m in members if m["member_type"] == "agent"}
    if (team["id"] != QUALITY_TEAM or team["workspace_id"] != WORKSPACE
            or team["handoff_mode"] != "leader" or briefs["handoff_mode"] != "leader"
            or agents.get(config["id"]) != config["role"] or team["leader_id"] == config["id"]
            or team["instructions"].count(routing) != 1):
        raise SystemExit("quality team role, handoff or dispatch instructions differ")
    rows = briefs["briefs"]
    if ({r["member_id"] for r in rows} != set(agents)
            or [r["member_id"] for r in rows if r["is_leader"]] != [team["leader_id"]]
            or any(routing not in r["brief"] for r in rows)):
        raise SystemExit("quality team briefs incomplete")


def check_mac(config, agent, skills, prompt):
    expected = dict(config["agent"], id=config["id"], workspace_id=WORKSPACE, instructions=prompt,
                    invocation_targets=[{"target_type": "workspace", "target_id": WORKSPACE}])
    for key, value in expected.items():
        if agent.get(key) != value:
            raise SystemExit(f"Mac reviewer differs: {key}")
    if sorted(s["name"] for s in skills if s["enabled"]) != sorted(config["skills"]):
        raise SystemExit("Mac reviewer skills differ")


def extension_path(deploy, relative):
    path = (deploy / relative).resolve(strict=True)
    if Path(relative).is_absolute() or not path.is_relative_to(deploy) or not path.is_file():
        raise ValueError(f"invalid project file: {relative}")
    return path


def project_sources(project_dir=None):
    """Extend the base workflow catalogue from an explicitly selected checkout."""
    workflows = json.loads((ROOT / "review-workflows.json").read_bytes())
    handoff = json.loads((ROOT / "delivery-handoff.json").read_bytes())
    reviewers = json.loads((ROOT / "dsh-reviewers.json").read_bytes())
    segments = ("mac-reviewer", "quality-routing")
    texts = {name: (ROOT / (name + ".txt")).read_text().rstrip()
             for name in segments}
    binding = json.loads((ROOT.parent / "workspace-safety/attachment-binding.json").read_bytes())
    reviewer_text = (ROOT / "dsh-reviewer.txt").read_text().removesuffix("\n")
    for reviewer in reviewers:
        texts[reviewer] = reviewer_text
        if reviewer == binding["agent"]:
            first, rest = reviewer_text.split("\n\n", 1)
            dedicated = (ROOT / "dsh-review-attachments.txt").read_text().rstrip()
            texts[reviewer] = "\n\n".join((first, dedicated, rest))
    if project_dir is not None:
        deploy = project_dir.resolve(strict=True) / "deployment"
        project = json.loads(extension_path(deploy, "workspace-prompts/review-workflows.json").read_bytes())
        for key in ("paragraphs", "workflows"):
            extend(workflows[key], project[key])
        extend(handoff, json.loads(extension_path(deploy, "workspace-prompts/delivery-handoff.json").read_bytes()))
        for name in segments:
            extra = extension_path(deploy, f"workspace-prompts/{name}.txt").read_text().rstrip()
            if extra:
                texts[name] += "\n\n" + extra
        for reviewer, paths in project.get("dsh", {}).items():
            if reviewer not in reviewers or not isinstance(paths, list) or not paths:
                raise ValueError(f"invalid reviewer extension: {reviewer}")
            for relative in paths:
                path = extension_path(deploy, relative)
                if path.suffix not in (".md", ".txt"):
                    raise ValueError(f"invalid prompt path: {relative}")
                texts[reviewer] = texts[reviewer].removesuffix("\n") + "\n\n" + path.read_text(encoding="utf-8")
    for workflow_id, order in workflows["workflows"].items():
        if workflow_id in texts or workflow_id in ("delivery-handoff", "review-workflows"):
            raise ValueError(f"reserved workflow ID: {workflow_id}")
        if not isinstance(order, list) or order.count("review_routes") != 1:
            raise ValueError(f"{workflow_id}: expected one review_routes paragraph")
        texts[workflow_id] = "\n".join(workflows["paragraphs"][key] for key in order)
    for name, data in (("review-workflows", workflows), ("delivery-handoff", handoff)):
        texts[name] = json.dumps(data, ensure_ascii=False, indent=2)
    return workflows, reviewers, binding, texts


def extend(common, additions):
    duplicate = common.keys() & additions.keys()
    if duplicate:
        raise ValueError(f"project cannot replace existing keys: {sorted(duplicate)}")
    common.update(additions)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("render", "lint", "check"))
    parser.add_argument("id", nargs="?", help="Workflow or DSH reviewer ID, review-workflows, delivery-handoff, quality-routing or mac-reviewer")
    parser.add_argument("--project-dir", type=Path, help="Project checkout with deployment/workspace-prompts")
    args = parser.parse_args()
    if (args.command == "render") != (args.id is not None):
        parser.error("only render requires an ID")
    try:
        workflows, reviewers, binding, texts = project_sources(args.project_dir)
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

    config = json.loads((ROOT / "mac-reviewer.json").read_bytes())
    routing = texts["quality-routing"]
    check_team(cli_json("squad", "get", QUALITY_TEAM), cli_json("squad", "member", "list", QUALITY_TEAM),
               cli_json("squad", "briefs", QUALITY_TEAM), config, routing)
    mac = config["id"]
    prompt = texts["mac-reviewer"]
    agent = cli_json("agent", "get", mac)
    check_mac(config, agent, cli_json("agent", "skills", "list", mac), prompt)
    # Model selection is maintained in Multica independently of reviewer permissions.
    print(f"{mac} model={agent.get('model') or 'default'} effort={agent.get('thinking_level') or 'default'}")
    report(QUALITY_TEAM, routing)
    report(mac, prompt)

    for reviewer_id, role in reviewers.items():
        agent = cli_json("agent", "get", reviewer_id)
        expected = texts[reviewer_id]
        if reviewer_id == binding["agent"]:
            if agent["runtime_id"] != binding["runtime"] or agent["workspace_id"] != binding["workspace"]:
                raise SystemExit(f"{reviewer_id}: attachment runtime differs")
        if agent["id"] != reviewer_id or agent["instructions"] != expected:
            raise SystemExit(f"{reviewer_id}: reviewer instructions differ")
        if agent["model"] != role["model"] or agent["description"] != role["description"]:
            raise SystemExit(f"{reviewer_id}: reviewer model or description differs")
        report(reviewer_id, expected)

    for workflow_id in workflows["workflows"]:
        expected = texts[workflow_id]
        workflow = cli_json("workflow", "get", workflow_id)
        check_review(workflow, workflow_id, expected)
        report(workflow_id, expected)


def report(object_id, text):
    print(f"{object_id} {len(text)} {hashlib.sha256(text.encode('utf-8')).hexdigest()}")


if __name__ == "__main__":
    main()
