"""Offline host check of a reviewed reader's JSON evidence against an independent binding."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys


VERSION = "project-packages/1"


def tree_digest(files):
    """Hash exact bytes, independent of lookup order and filesystem metadata."""
    if "SKILL.md" not in files:
        raise ValueError("missing SKILL.md")
    digest = sha256()
    for key in sorted(files):
        if any(part in ("", ".", "..") or "\\" in part or ":" in part for part in key.split("/")):
            raise ValueError("invalid package path")
        digest.update(key.encode() + b"\0" + sha256(files[key]).digest())
    return digest.hexdigest()


def access(binding, workspace, project, agent, name):
    """Identity comes from the verified Run, never from the project manifest."""
    if binding["version"] != VERSION:
        raise ValueError("unsupported package interface")
    if (not workspace or not project or not agent or
            (workspace, project) != (binding["workspace"], binding["project"])):
        raise PermissionError("foreign package scope")
    mode = binding["roles"].get(agent, {}).get(name)
    if mode not in ("full", "review") or name not in binding["packages"]:
        raise PermissionError("package not assigned")
    return mode


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], timeout=30)


def preflight(binding, root):
    """Check host policy and local Git identity before the reader is used."""
    if binding.get("version") != VERSION:
        raise ValueError("unsupported package interface")
    revision = binding["revision"]
    if (not re.fullmatch(r"(?:git@github\.com:|https://github\.com/)[\w.-]+/[\w.-]+[.]git", binding["repository"])
            or not re.fullmatch("[a-f0-9]{40}", revision) or not int(revision, 16)
            or not isinstance(binding["roles"], dict) or not binding["roles"]
            or not isinstance(binding["packages"], dict) or not binding["packages"]):
        raise ValueError("incomplete release")
    for identity in (binding["workspace"], binding["project"], *binding["roles"]):
        if not isinstance(identity, str) or not identity.strip() or identity != identity.strip():
            raise ValueError("empty identity")
    for agent, grants in binding["roles"].items():
        if not isinstance(grants, dict) or not grants:
            raise ValueError("empty role")
        for name in grants:
            access(binding, binding["workspace"], binding["project"], agent, name)
    if (Path(git(root, "rev-parse", "--show-toplevel").decode().strip()).resolve() != root
            or git(root, "remote", "get-url", "origin").decode().strip() != binding["repository"]
            or git(root, "rev-parse", "--verify", "HEAD").decode().strip() != revision):
        raise ValueError("wrong Git repository or revision")
    reader = binding["reader"]
    path = root / reader["path"]
    if (not re.fullmatch(r"[a-zA-Z0-9_./-]+[.]py", reader["path"]) or path.is_symlink()
            or path.resolve(strict=True) != path or not path.is_relative_to(root)
            or Path(reader["path"]).is_absolute() or not path.is_file()):
        raise ValueError("invalid reader path")
    blob = git(root, "cat-file", "blob", revision + ":" + reader["path"])
    if sha256(blob).hexdigest() != reader["sha256"] or path.read_bytes() != blob:
        raise ValueError("reader differs from pinned blob")


def verify_release(binding, evidence, root):
    """Never import project code or open paths from evidence."""
    preflight(binding, root)
    descriptors = dict(evidence)
    excerpts = descriptors.pop("excerpts")
    if descriptors != {k:v for k,v in binding.items() if k != "reader"} or set(excerpts) != set(binding["packages"]):
        raise ValueError("release differs from host binding")
    for name, spec in binding["packages"].items():
        if not re.fullmatch("[a-z0-9][a-z0-9_-]*", name):
            raise ValueError("invalid package name")
        folder = root / "skills" / name
        if folder.resolve(strict=True) != folder or not folder.is_dir():
            raise ValueError("invalid package directory")
        if git(root, "ls-files", "--others", "--exclude-standard", "--", "skills/" + name):
            raise ValueError("untracked package entry")
        data = {}
        entries = git(root, "ls-tree", "-rz", binding["revision"], "--", "skills/" + name).split(b"\0")
        for entry in filter(None, entries):
            meta, relative = entry.decode().split("\t", 1)
            mode, kind, oid = meta.split()
            if mode not in ("100644", "100755") or kind != "blob":
                raise ValueError("redirected or special file")
            path = root / relative
            if path.resolve(strict=True) != path or not path.is_file():
                raise ValueError("redirected or special file")
            content = git(root, "cat-file", "blob", oid)
            if path.read_bytes() != content:
                raise ValueError("package digest mismatch in checkout")
            data[path.relative_to(folder).as_posix()] = content
        if tree_digest(data) != spec["tree"]:
            raise ValueError("package digest mismatch")
        # Review material is a pinned excerpt and explicitly selected, unaltered helpers.
        review = {"SKILL.md": excerpts[name].encode()}
        for key in spec["files"]:
            if key == "SKILL.md" or key not in data or key in review:
                raise ValueError("invalid review file")
            review[key] = data[key]
        if not excerpts[name].strip() or tree_digest(review) != spec["review"]:
            raise ValueError("review digest mismatch")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binding", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--preflight", action="store_true", help="verify checkout and reader before export")
    args = parser.parse_args()
    try:
        policy = json.loads(args.binding.read_bytes())
        root = args.root.resolve(strict=True)
        if args.binding.resolve(strict=True).is_relative_to(root):
            raise ValueError("host binding must be outside the project")
        preflight(policy, root)
        if not args.preflight:
            verify_release(policy, json.load(sys.stdin), root)
    except (subprocess.SubprocessError, OSError, KeyError, ValueError, TypeError, AttributeError) as exc:
        parser.error(str(exc))
    print(policy["repository"], policy["revision"], len(policy["packages"]))
