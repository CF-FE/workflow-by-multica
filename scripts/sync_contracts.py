"""手动发布已推送的交付契约。默认预演，不写入共享知识库。"""
import argparse
from dataclasses import dataclass, field
from difflib import unified_diff
from hashlib import sha256
import json
from pathlib import Path
import posixpath
import re
import subprocess
import sys
from urllib.parse import unquote, urlsplit
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "workflow-by-multica"
NAV = "## 交付契约速查"
SOURCES = {"docs/v3/contracts/delivery.md": "通用交付契约"}
COMMIT = re.compile("[0-9a-f]{40}")


def require(ok, problem):
    if not ok:
        raise ValueError(problem)


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], timeout=40)


def published(repo, name):
    remote = git(repo, "remote", "get-url", "origin").decode().strip()
    require(
        remote.removesuffix(".git") in ("git@github.com:CF-FE/" + name, "https://github.com/CF-FE/" + name),
        "仓库来源不符 " + name,
    )
    head = git(repo, "rev-parse", "refs/remotes/origin/main").decode().strip()
    live = git(repo, "ls-remote", "--exit-code", "origin", "refs/heads/main").decode().split()
    require(live == [head, "refs/heads/main"], "本地 origin/main 落后，请先核对远端 " + name)
    return head


def cli(workspace, *args, body=None):
    return json.loads(
        subprocess.check_output(
            ["multica", "--workspace-id", workspace, *args, "--output", "json"],
            input=None if body is None else body.encode(),
            timeout=35,
        )
    )


def unique_fields(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "契约清单字段重复")
    return obj


@dataclass(frozen=True, eq=False)
class Site:
    workspace: str
    folder: str
    pages: dict
    previous: dict
    projects: dict
    package_bindings: dict = field(default_factory=dict)
    releases: dict = field(default_factory=dict)
    entrypoints: dict = field(default_factory=dict)

    @classmethod
    def parse(cls, raw, directory=None):
        data = json.loads(raw, object_pairs_hook=unique_fields)
        require(isinstance(data, dict) and data.get("releases", {}) == {}, "发行必须来自平台包绑定")
        require(isinstance(data, dict) and type(data.get("schema")) is int
                and data.pop("schema") == 1, "工作区绑定版本无效")
        try:
            site = cls(**data)
        except TypeError as exc:
            raise ValueError("工作区绑定结构无效") from exc
        require(all(isinstance(x, dict) for x in (site.pages, site.previous, site.projects))
                and set(site.pages) == set(SOURCES), "通用契约清单不符")
        ids = [site.workspace, site.folder, *site.pages.values()]
        require(all(isinstance(x, str) and str(UUID(x)) == x and UUID(x).int for x in ids)
                and len(ids) == len(set(ids)), "工作区、目录或页面 ID 无效")
        require(set(site.previous) <= set(site.pages.values())
                and all(isinstance(h, str) and re.fullmatch("[a-f0-9]{64}", h)
                        for h in [*site.previous.values(), *site.projects.values()]), "绑定摘要无效")
        require(isinstance(site.package_bindings, dict) and set(site.package_bindings) <= set(site.projects),
                "未登记的包绑定")
        for repo, name in site.package_bindings.items():
            require(directory and isinstance(name, str) and re.fullmatch(r"[\w-]+[.]json", name), "包绑定文件名无效")
            path = directory.parent / "workspace-prompts" / name
            require(path.resolve(strict=True) == path, "包绑定不得重定向")
            policy = json.loads(path.read_bytes(), object_pairs_hook=unique_fields)
            require(policy["version"] == "project-packages/1" and policy["workspace"] == site.workspace
                    and policy["repository"] in ("git@github.com:CF-FE/"+repo+".git", "https://github.com/CF-FE/"+repo+".git")
                    and COMMIT.fullmatch(policy["revision"]), "专业包发行来源不符")
            site.releases[repo] = (policy["project"], policy["revision"])
        require(isinstance(site.entrypoints, dict) and set(site.entrypoints) <= set(site.releases)
                and all(isinstance(v, dict) and v for v in site.entrypoints.values()),
                "入口缺少发行绑定")
        return site


@dataclass(frozen=True)
class Contract:
    path: str
    title: str
    id: str
    previous_sha256: str = ""


@dataclass(frozen=True)
class Project:
    repository: str
    workspace_id: str
    project_id: str
    title: str
    folder_id: str
    contracts_folder_id: str
    home_id: str
    home_title: str
    anchor: str
    contracts: tuple[Contract, ...]

    @classmethod
    def parse(cls, raw, site):
        try:
            data = json.loads(raw, object_pairs_hook=unique_fields)
            contracts = tuple(Contract(**item) for item in data.pop("contracts"))
            project = cls(**data, contracts=contracts)
        except (TypeError, KeyError, AttributeError) as exc:
            raise ValueError("契约清单结构不符") from exc
        require(project.workspace_id == site.workspace, "项目工作区不符")
        require(isinstance(project.repository, str)
                and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", project.repository)
                and project.repository.lower() != REPOSITORY, "无效的项目仓库")
        require(contracts and isinstance(project.anchor, str) and project.anchor.startswith("## ")
                and project.anchor != NAV, "项目契约或导航锚点为空或无效")
        ids = [project.project_id, project.folder_id, project.contracts_folder_id, project.home_id,
               site.folder, site.workspace, *site.pages.values()]
        for item in contracts:
            require(isinstance(item.path, str) and re.fullmatch(r"docs/contracts/[\w.-]+[.]md", item.path),
                    "项目契约路径无效")
            if item.id != "":
                ids.append(item.id)
            require(item.previous_sha256 == "" or (item.id and isinstance(item.previous_sha256, str)
                    and re.fullmatch("[0-9a-f]{64}", item.previous_sha256)), "原页摘要无效")
        require(all(isinstance(uid, str) and str(UUID(uid)) == uid for uid in ids)
                and len(ids) == len(set(ids)), "页面或目录 ID 无效或重复")
        titles = [project.title, project.home_title, project.anchor, *(item.title for item in contracts)]
        require(all(isinstance(t, str) and t.strip() == t and t and len(t.splitlines()) == 1
                    and not re.search(r"[][\\]", t) for t in titles), "标题或锚点无效")
        require(len({item.path for item in contracts}) == len({item.title for item in contracts}) == len(contracts),
                "项目契约标题或路径重复")
        return project


@dataclass(frozen=True)
class Source:
    repo: Path
    name: str
    path: str
    head: str
    project: Project | None = None
    site: Site | None = None

    @property
    def contract(self):
        if self.project is None:
            uid = self.site.pages[self.path] if self.site else ""
            return Contract(self.path, SOURCES[self.path], uid, self.site.previous.get(uid, "") if self.site else "")
        item, = [c for c in self.project.contracts if c.path == self.path]
        return item

    @property
    def folder(self):
        return self.project.contracts_folder_id if self.project else self.site.folder

    @property
    def destination(self):
        prefix = self.project.title + "/" if self.project else ""
        return prefix + "交付契约/" + self.title

    @property
    def title(self):
        return self.contract.title

    def version(self):
        if self.project and self.site and self.name in self.site.releases:
            project_id, rev = self.site.releases[self.name]
            require(project_id == self.project.project_id, "专业包项目身份不符")
            git(self.repo, "merge-base", "--is-ancestor", rev, self.head)
        else:
            rev = git(self.repo, "log", "-1", "--format=%H", self.head, "--", self.path).decode().strip()
        if not rev and not self.contract.id:
            return None  # Newly registered, never pushed to this repo's main.
        require(COMMIT.fullmatch(rev), "缺发布提交 " + self.path)
        require(
            git(self.repo, "rev-parse", self.head + ":" + self.path)
            == git(self.repo, "rev-parse", rev + ":" + self.path),
            "来源版本不一致",
        )
        return rev

    def url(self, rev, path):
        return f"https://github.com/CF-FE/{self.name}/blob/{rev}/{path}"

    def render(self, rev):
        if rev is None:
            raw = (self.repo / self.path).read_bytes()
        else:
            require(COMMIT.fullmatch(rev), "无效的提交")
            raw = git(self.repo, "show", rev + ":" + self.path)
        text = raw.decode().strip()
        title, rest = text.split("\n", 1)
        require(
            title.startswith("# ") and re.match(r"\**v\d", rest.strip()) and "mention://" not in text,
            "文档格式或受众需复查 " + self.path,
        )

        def link(match):
            addr = match[1]
            u = urlsplit(addr)
            if addr.startswith(("#", "https://")):
                return match[0]
            require(
                not (u.scheme or u.netloc or u.query or addr.startswith("/") or "\\" in addr)
                and re.fullmatch(r"[\w./-]+", u.path),
                "不支持的引用 " + addr,
            )
            path = posixpath.normpath(posixpath.join(posixpath.dirname(self.path), u.path))
            require(not path.startswith("../") and path != "..", "引用越界")
            if rev is None:
                local = self.repo / path
                require(local.resolve() == local and local.is_file(), "本地缺引用 " + path)
                return match[0]
            require(git(self.repo, "cat-file", "-t", rev + ":" + path).strip() == b"blob", "定版缺引用 " + path)
            return "](" + self.url(rev, path) + ("#" + u.fragment if u.fragment else "") + ")"

        content = re.sub(r"\]\(([^)]+)\)", link, rest.strip())
        if rev is None:
            return text
        return (
            f"[仓库定版]({self.url(rev,self.path)}) · `{rev}`\n\n"
            f"源文件 SHA-256 `{sha256(raw).hexdigest()}`\n\n"
            "本页供速查。以原任务选定的版本和范围为准，换版不改变在途约定。\n\n"
            f"{title}\n\n{content}"
        )


def check_page(workspace, page, title, folder, uid):
    require(
        page["workspace_id"] == workspace
        and page["visibility"] == "workspace"
        and page["folder_id"] == folder
        and page["id"] == uid
        and page["title"] == title
        and page["revision"] >= 1,
        "页面身份或目录有变化 " + title,
    )
    return page


def listing(project, site):
    tree = cli(site.workspace, "doc", "list", "--scope", "workspace")
    expected = [("交付契约", None, site.folder)]
    if project:
        expected += [(project.title, None, project.folder_id),
                     ("交付契约", project.folder_id, project.contracts_folder_id)]
    for title, parent, uid in expected:
        folders = [i for i in tree["folders"] if i["title"] == title and i["parent_id"] == parent]
        require(
            len(folders) == 1
            and folders[0]["id"] == uid
            and folders[0]["workspace_id"] == site.workspace
            and folders[0]["visibility"] == "workspace",
            "目录不唯一或不可见 " + uid,
        )
    return tree["docs"]


def existing(src, docs):
    uid = src.contract.id
    hits = [d for d in docs if (d["title"] == src.title and d["folder_id"] == src.folder) or d["id"] == uid]
    if not hits and not uid:
        require(not any(d["title"] == src.title for d in docs), "其他目录已有同名页，先核原页 " + src.title)
        return None
    require(len(hits) == 1, "查不到原页或有重名 " + src.title)
    uid = uid or hits[0]["id"]
    require(str(UUID(uid)) == uid and hits[0]["id"] == uid, "原页 ID 不一致")
    return check_page(src.site.workspace, cli(src.site.workspace, "doc", "get", uid), src.title, src.folder, uid)


def inspect_page(src, docs):
    rev = src.version()
    prev = existing(src, docs)
    if not rev:
        require(prev is None, "已有知识页但主线无来源 " + src.path)
        print("待首次推送，跳过", src.destination)
        return None
    new = src.render(rev)
    if prev and prev["content"] != new:
        # Old repository commits are not ancestors of this repository. Only
        # an exact per-page baseline can cross that boundary.
        if sha256(prev["content"].encode()).hexdigest() == src.contract.previous_sha256:
            return prev, new
        old = re.match(r"\[仓库定版\]\(https://github.com/CF-FE/[\w.-]+/blob/([a-f0-9]{40})/", prev["content"])
        require(old and prev["content"] == src.render(old[1]), "独立编辑或来源不符 " + src.title)
        git(src.repo, "merge-base", "--is-ancestor", old[1], rev)
    return prev, new


def publish(project, src, prev, body):
    # One writer. Never resend a create/update after a missing response.
    require(existing(src, listing(project, src.site)) == prev, "写前页面变化 " + src.title)
    if prev:
        cmd = ["update", prev["id"], "--base-revision", str(prev["revision"])]
    else:
        cmd = ["create", "--title", src.title, "--visibility", "workspace"]
        if src.folder:
            cmd.extend(["--folder", src.folder])
    try:
        cli(src.site.workspace, "doc", *cmd, "--content-stdin", "--message", "同步仓库定版 " + src.title, body=body)
    except (subprocess.SubprocessError, json.JSONDecodeError):
        current = existing(src, listing(project, src.site))
        if not current or current["content"] != body:
            raise
        return current
    current = existing(src, listing(project, src.site))
    require(current and current["content"] == body, "发布读回不符 " + src.title)
    return current


def home(project):
    return check_page(project.workspace_id, cli(project.workspace_id, "doc", "get", project.home_id), project.home_title, project.folder_id, project.home_id)


def navigation(project, pages):
    links = [f"[{s.title}](mention://doc/{p['id']})" for s, p in pages.items() if p]
    return "\n\n".join([NAV, " · ".join(links), project.anchor]) if links else project.anchor


def previous_navigation(project, front, pages):
    """Accept only the exact generated block, including earlier partial releases."""
    anchor = project.anchor
    require(front.count(anchor) == 1 and front.count(NAV) <= 1, "首页锚点变化")
    require("## 作业手册速查" not in front and "## 执行模板速查" not in front, "首页旧导航需人工核对")
    start = front.index(NAV) if NAV in front else front.index(anchor)
    old = front[start:front.index(anchor) + len(anchor)]
    linked = {s: p for s, p in pages.items() if p and "mention://doc/" + p["id"] in old}
    require(old == navigation(project, linked), "首页导航需合并")
    if NAV in front:
        require(all(s in linked for s in pages if s.contract.id), "首页原契约链接缺失")
    return old


def choose(project, plan, nav_needed):
    """One explicit choice for this exact preview. An empty answer always cancels."""
    items = []
    for src, (prev, body) in plan.items():
        old = prev["content"] if prev else ""
        if old == body:
            continue
        items.append(src)
        print(f"\n[{len(items)}] {src.destination}")
        print(
            "\n".join(unified_diff(old.splitlines(), body.splitlines(), "知识库原页", "已推送定版", lineterm="", n=2))
        )
    if nav_needed:
        items.append(project.home_id)
        print(f"\n[{len(items)}] {project.home_title} · 补入已发布页与本次新建页的导航，保留其他内容")
    if not items:
        return set()
    choice = input("发布到所选工作区的共享知识库。输入要发布的序号（逗号分隔），全部输入 all，回车取消：").strip()
    if not choice:
        return set()
    if choice == "all":
        return set(items)
    numbers = [s.strip() for s in choice.replace("，", ",").split(",")]
    require(all(s.isdecimal() and 1 <= int(s) <= len(items) for s in numbers), "序号无效，未发布")
    return {items[int(s) - 1] for s in numbers}


def check_entrypoints(src, overview, front):
    """Only configured current instructions participate. Original issues keep their pins."""
    site = src.site
    entries = site.entrypoints.get(src.name, {})
    for key, paths in entries.items():
        if key == "home":
            content = front
        elif key == "overview":
            content = overview
        else:
            require(str(UUID(key)) == key, "岗位标识无效")
            agent = cli(site.workspace, "agent", "get", key)
            require(agent["workspace_id"] == site.workspace and agent["id"] == key
                    and not agent.get("archived_at"), "岗位身份不符")
            content = agent["instructions"]
        require(isinstance(paths, list) and paths, "入口未指定文件")
        versions = {}
        for url in re.findall(r"https://github\.com/[^\s<>\x60\x22\x27)]+", content, re.I):
            parts = unquote(urlsplit(url).path).strip("/").split("/", 4)
            if (len(parts) == 5 and parts[0].lower() == "cf-fe"
                    and parts[1].lower() == src.name.lower() and parts[2] in ("blob", "tree")):
                versions.setdefault(posixpath.normpath(parts[4]), set()).add(parts[3])
        for path in paths:
            require(re.fullmatch(r"[\w./-]+", path) and ".." not in path.split("/"), "入口路径无效")
            revision = site.releases[src.name][1]
            require(git(src.repo, "cat-file", "-t", revision + ":" + path).strip() == b"blob", "入口目标缺失")
            require(versions.get(path) == {revision}, f"入口版本不符 {key} {path}")


def sync(project, sources, apply=False, *, manual=False):
    site = sources[0].site
    require(site and all(s.site is site for s in sources), "缺少统一工作区绑定")
    expected = [(REPOSITORY, path, None) for path in SOURCES]
    if project:
        require(project.workspace_id == site.workspace, "项目工作区不符")
        expected.extend((project.repository, item.path, project) for item in project.contracts)
    require([(s.name, s.path, s.project) for s in sources] == expected, "发布清单与页面映射不一致")
    if project:
        remote = cli(site.workspace, "project", "get", project.project_id)
        require(remote["id"] == project.project_id and remote["workspace_id"] == site.workspace
                and remote["title"] == project.title and remote["visibility"] == "workspace"
                and not remote.get("archived_at"), "项目或可见范围不符")
    docs = listing(project, site)
    plan = {}
    for src in sources:
        item = inspect_page(src, docs)
        if item is not None:
            plan[src] = item
    front = home(project)["content"] if project else ""
    if project and project.repository in site.entrypoints:
        check_entrypoints(sources[-1], remote["description"], front)
    pages = {s: p for s, (p, _) in plan.items()}
    old_nav = previous_navigation(project, front, pages) if project else ""
    nav_needed = bool(project and (old_nav != navigation(project, pages) or not all(pages.values())))
    if manual:
        selected = choose(project, plan, nav_needed)
        if not selected:
            print(
                "未选中任何变更。"
                if nav_needed or any(not p or p["content"] != body for p, body in plan.values())
                else "已推送的登记页和首页均一致。"
            )
            return 0
        # Never replace the reviewed preview with a newer commit after selection.
        for repo, name, head in {(s.repo, s.name, s.head) for s in sources}:
            require(published(repo, name) == head, "远端提交已变，请重新预演")
        require(not project or home(project)["content"] == front, "首页已变，请重新预演")
        docs = listing(project, site)
        for src in sources:
            if src in selected:
                require(existing(src, docs) == pages[src], "知识页已变，请重新预演 " + src.title)
        apply = True
    else:
        selected = set(plan)
        if project:
            selected.add(project.home_id)
    changes = 0
    for src, (prev, body) in plan.items():
        if src not in selected:
            continue
        change = not prev or prev["content"] != body
        if change:
            changes += 1
            if apply:
                pages[src] = publish(project, src, prev, body)
        page = pages[src] or {}
        print(
            src.destination,
            ("更新" if prev else "新增") if change else "一致",
            page.get("id", "-"),
            page.get("revision", "-"),
            sha256(body.encode()).hexdigest()[:12],
        )
    if project and project.home_id in selected and (old_nav != navigation(project, pages) or (not apply and nav_needed)):
        changes += 1
        print("首页补导航")
        if apply:
            block = navigation(project, pages)
            require(not project or home(project)["content"] == front, "首页在发布期间变化")
            # Include the predecessor for the first insertion. The anchor alone survives an edit.
            old = old_nav
            if old_nav == project.anchor:
                prefix = front[:front.index(old_nav)].rstrip().splitlines()
                require(prefix, "首页缺少导航前文")
                pos = front.index(project.anchor)
                old = front[front.rindex(prefix[-1], 0, pos):pos + len(project.anchor)]
            updated = front.replace(old_nav, block)
            try:
                cli(site.workspace, "doc", "edit", project.home_id, "--old", old, "--new", old.replace(old_nav, block),
                    "--message", "同步交付契约速查导航")
            except (subprocess.SubprocessError, json.JSONDecodeError):
                if home(project)["content"] != updated:
                    raise
            require(home(project)["content"] == updated, "首页合并后需对账")
    if manual:
        docs = listing(project, site)
        for src in sources:
            if src in selected:
                require(existing(src, docs)["content"] == plan[src][1], "读回不一致 " + src.title)
        if project and project.home_id in selected:
            require(navigation(project, pages) in home(project)["content"], "首页导航需复查")
        else:
            require(not project or home(project)["content"] == front, "首页发生并发修改，请核对导航")
        print("已核对所选页面，未选项保留原状。")
    elif apply:
        require(sync(project, sources) == 0, "发布后不一致")
    return changes


def load_sources(directory, site):
    if directory is None:
        head = published(ROOT, REPOSITORY)
        return None, [Source(ROOT, REPOSITORY, path, head, site=site) for path in SOURCES]

    # Resolve the manifest from the same published tree as its contracts. Never
    # let a local edit redirect page IDs or approve a replacement baseline.
    repo = directory.resolve(strict=True)
    require(Path(git(repo, "rev-parse", "--show-toplevel").decode().strip()).resolve() == repo,
            "请指定项目仓库根目录")
    head = git(repo, "rev-parse", "refs/remotes/origin/main").decode().strip()
    require(COMMIT.fullmatch(head), "缺项目仓库 origin/main")
    raw = git(repo, "show", head + ":contract-sync.json")
    project = Project.parse(raw, site)
    require(site.projects.get(project.repository) == sha256(raw).hexdigest(), "未登记项目或项目清单摘要不符")
    require(published(repo, project.repository) == head, "项目仓库定版已变化")
    common_head = published(ROOT, REPOSITORY)
    sources = [Source(ROOT, REPOSITORY, path, common_head, site=site) for path in SOURCES]
    sources.extend(Source(repo, project.repository, c.path, head, project, site) for c in project.contracts)
    return project, sources


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--site", type=Path, help="平台维护的工作区绑定")
    parser.add_argument("--project-dir", type=Path, help="提供 contract-sync.json 的项目仓库根目录")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--manual", action="store_true", help="查看逐页差异，选择要发布的条目，回车取消")
    group.add_argument("--apply", action="store_true", help="明确授权整批发布时直接写入全部差异")
    group.add_argument("--check", action="store_true", help="只读检查，不一致时返回非零")
    args = parser.parse_args()
    if not args.site:
        if args.project_dir or args.apply or args.manual:
            parser.error("项目检查及线上写入需要 --site")
        for path in SOURCES:
            src = Source(ROOT, REPOSITORY, path, "")
            src.render(None)
            print("本地检查通过", path)
        return 0
    if args.project_dir:
        require(not args.site.resolve(strict=True).is_relative_to(args.project_dir.resolve(strict=True)),
                "不能使用项目仓内的工作区绑定")
    site = Site.parse(args.site.read_bytes(), args.site.resolve(strict=True).parent)
    project, sources = load_sources(args.project_dir, site)
    count = sync(project, sources, args.apply, manual=args.manual)
    print("本次变更" if args.apply or args.manual else "待同步", count)
    return int(args.check and count > 0)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (EOFError, KeyboardInterrupt):
        sys.exit("已停止。若中断发生在发布期间，先用 --check 核对结果。")
    except (ValueError, OSError, KeyError, TypeError, subprocess.SubprocessError) as error:
        sys.exit(f"同步停止。{error}。先核对原页与 origin/main，禁止盲目重发。")
