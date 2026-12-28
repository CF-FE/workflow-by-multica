"""No network, workspace credentials or real Docs writes."""
from contextlib import redirect_stdout
from copy import deepcopy
from dataclasses import replace
import json
import tempfile
from io import StringIO
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch
from uuid import uuid4

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1] / "scripts"), *sys.path]):
    import sync_contracts as sync


SITE = sync.Site(str(uuid4()), str(uuid4()), {p:str(uuid4()) for p in sync.SOURCES}, {}, {})


def manifest():
    return dict(repository="example", title="Example Project", workspace_id=SITE.workspace,
                project_id=str(uuid4()), folder_id=str(uuid4()), contracts_folder_id=str(uuid4()),
                home_id=str(uuid4()), home_title="Example home", anchor="## Instructions",
                contracts=[dict(path="docs/contracts/report.md", title="Review", id=str(uuid4()),
                                previous_sha256=sync.sha256(b"original page").hexdigest())])


class Manifest(unittest.TestCase):
    def test_every_required_target_rejects_float_and_mixed_links(self):
        project = sync.Project.parse(json.dumps(manifest()), SITE)
        paths = ["docs/guide.md", "config/policy.json", "skills/demo/SKILL.md"]
        rev = "b"*40
        site = replace(SITE, releases={"example": (project.project_id, rev)},
                       entrypoints={"example": {"home": paths, "overview": paths}})
        src = sync.Source(Path("."), "example", paths[0], rev, project, site)
        links = [src.url(rev, path) for path in paths]
        current = " ".join("[v](" + link + "?plain=1#part)" for link in links)
        with patch.object(sync, "git", return_value=b"blob"):
            sync.check_entrypoints(src, current, current)
            for link in links:
                for bad in (current.replace(link, link.replace(rev, "main")),
                            current + " [old](" + link.replace(rev, "c"*40) + "?plain=1)",
                            current + " <" + link.replace(rev, "main") + "#part>"):
                    with self.subTest(link=link, bad=bad):
                        for pair in ((current, bad), (bad, current)):
                            with self.assertRaisesRegex(ValueError, "入口版本"):
                                sync.check_entrypoints(src, *pair)

    def test_external_package_binding_scopes_and_redirection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            folder = root / "workspace-prompts"
            folder.mkdir()
            raw = dict(vars(SITE), schema=1, projects={"example": "a"*64},
                       package_bindings={"example": "release.json"})
            policy = dict(version="project-packages/1", workspace=SITE.workspace,
                          repository="git@github.com:CF-FE/example.git",
                          project=str(uuid4()), revision="b"*40)
            path = folder / "release.json"
            path.write_text(json.dumps(policy))
            site = sync.Site.parse(json.dumps(raw), root / "contracts")
            self.assertEqual(site.releases["example"], (policy["project"], "b"*40))
            for field, value in (("workspace", str(uuid4())), ("revision", "main"),
                                 ("repository", "git@github.com:CF-FE/unrelated.git")):
                path.write_text(json.dumps(dict(policy, **{field: value})))
                with self.assertRaisesRegex(ValueError, "发行来源"):
                    sync.Site.parse(json.dumps(raw), root / "contracts")
            path.rename(root / "other")
            path.symlink_to(root / "other")
            with self.assertRaisesRegex(ValueError, "重定向"):
                sync.Site.parse(json.dumps(raw), root / "contracts")

    def test_release_drives_links_even_without_contract_edit(self):
        project = sync.Project.parse(json.dumps(manifest()), SITE)
        rev, head = "b"*40, "d"*40
        path = project.contracts[0].path
        site = replace(SITE, releases={"example": (project.project_id, rev)},
                       entrypoints={"example": {"overview": [path]}})
        src = sync.Source(Path("."), "example", path, head, project, site)
        with patch.object(sync, "git", return_value=b"blob"):
            self.assertEqual(src.version(), rev)
            current = "[new](" + src.url(rev, path) + ")"
            sync.check_entrypoints(src, current, "")
            for content in ("", current.replace(rev, head), current + current.replace(rev, head)):
                with self.assertRaisesRegex(ValueError, "入口版本"):
                    sync.check_entrypoints(src, content, "")
            with self.assertRaisesRegex(ValueError, "项目身份"):
                replace(src, project=replace(project, project_id=str(uuid4()))).version()
        with patch.object(sync, "git", side_effect=[b"", b"new", b"old"]):
            with self.assertRaisesRegex(ValueError, "来源版本"):
                src.version()

    def test_site_requires_version_scope_and_exact_pages(self):
        raw = dict(vars(SITE), schema=1)
        site = sync.Site.parse(json.dumps(raw))
        self.assertEqual(site.workspace, SITE.workspace)
        for change in (dict(schema=2), dict(folder=SITE.workspace), dict(pages={}),
                       dict(previous={str(uuid4()): "a"*64}), dict(projects={"example": "abc"})):
            with self.subTest(change=change), self.assertRaises(ValueError):
                sync.Site.parse(json.dumps(dict(raw, **change)))

    def test_scope_paths_and_baseline(self):
        for field, value in [("workspace_id", str(uuid4())), ("repository", sync.REPOSITORY),
                             ("repository", "wrong/name"), ("contracts", []), ("anchor", sync.NAV),
                             ("home_id", SITE.folder), ("title", "Untrusted\nlink")]:
            data = manifest()
            data[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                sync.Project.parse(json.dumps(data), SITE)
        for field, value in [("id", SITE.folder), ("id", "invalid"), ("title", "[link](here)"),
                             ("previous_sha256", "abc"), ("id", ""), ("path", "../contracts/a.md"),
                             ("path", "docs/manuals/old.md"), ("path", "docs/contracts/../../x.md")]:
            data = manifest()
            data["contracts"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                sync.Project.parse(json.dumps(data), SITE)
        data = manifest()
        data["contracts"].append(dict(data["contracts"][0], id=str(uuid4())))
        with self.assertRaises(ValueError):
            sync.Project.parse(json.dumps(data), SITE)

    def test_duplicate_json_keys(self):
        raw = json.dumps(manifest())
        with self.assertRaisesRegex(ValueError, "字段重复"):
            sync.Project.parse('{"title":"other",' + raw[1:], SITE)

    def test_published_manifest_and_separate_heads(self):
        repo = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        (repo / "contract-sync.json").write_text("dirty and invalid")
        data = manifest()

        site = replace(SITE, projects={"example": sync.sha256(json.dumps(data).encode()).hexdigest()})

        def git(root, *args):
            self.assertEqual(root, repo)
            return {
                ("rev-parse", "--show-toplevel"): str(repo).encode(),
                ("rev-parse", "refs/remotes/origin/main"): b"a" * 40,
                ("show", "a" * 40 + ":contract-sync.json"): json.dumps(data).encode(),
            }[args]
        with patch.object(sync, "git", git), patch.object(sync, "published", side_effect=["a"*40, "b"*40]):
            project, sources = sync.load_sources(repo, site)
        with patch.object(sync, "git", git), patch.object(sync, "published") as remote:
            for policy in (SITE, replace(site, projects={"example": "a"*64})):
                with self.assertRaisesRegex(ValueError, "摘要不符"):
                    sync.load_sources(repo, policy)
            remote.assert_not_called()
        self.assertEqual(project.title, data["title"])
        self.assertEqual([(s.repo, s.head) for s in sources], [(sync.ROOT, "b"*40), (repo, "a"*40)])
        with patch.object(sync, "git", git), patch.object(sync, "published", return_value="c"*40):
            with self.assertRaisesRegex(ValueError, "定版已变化"):
                sync.load_sources(repo, site)


class Publication(unittest.TestCase):
    def setUp(self):
        self.output = self.enterContext(redirect_stdout(StringIO()))
        self.project = sync.Project.parse(json.dumps(manifest()), SITE)
        self.sources = [sync.Source(Path("."), sync.REPOSITORY, path, "a"*40, site=SITE) for path in sync.SOURCES]
        self.project_sources()
        self.folders = [self.row(self.project.folder_id, self.project.title, parent_id=None),
                        self.row(SITE.folder, "交付契约", parent_id=None),
                        self.row(self.project.contracts_folder_id, "交付契约", parent_id=self.project.folder_id)]
        self.docs = {}
        self.changes = []
        self.lost = False
        self.enterContext(patch.object(sync, "git", self.git))
        self.enterContext(patch.object(sync, "cli", self.cli))
        for src in self.sources:
            uid = src.contract.id
            self.docs[uid] = self.row(uid, src.title, folder_id=src.folder, content=src.render("a" * 40))
        self.front = self.row(
            self.project.home_id, self.project.home_title, folder_id=self.project.folder_id, content="保留原文\n\n" + self.project.anchor + "\n\n保留后文"
        )
        self.docs[self.project.home_id] = self.front

    def project_sources(self):
        self.sources = [src for src in self.sources if src.project is None]
        self.sources.extend(sync.Source(Path("example"), self.project.repository, item.path, "a"*40, self.project, SITE)
                            for item in self.project.contracts)

    @staticmethod
    def row(uid, title, **values):
        return dict(id=uid, workspace_id=SITE.workspace, visibility="workspace", revision=1, title=title, **values)

    @staticmethod
    def git(repo, verb, *args):
        if verb == "log":
            return b"a" * 40
        if verb == "show":
            return "# 测试\n\nv1 · 定稿\n\n[条款](../guide.md#要点)".encode()
        if verb == "cat-file":
            return b"blob\n"
        if verb in ("merge-base", "rev-parse"):
            return b"same"
        raise AssertionError(verb)

    def cli(self, workspace, kind, verb, *args, body=None):
        self.assertEqual(workspace, SITE.workspace)
        if kind == "project":
            return self.row(self.project.project_id, self.project.title)
        self.assertEqual(kind, "doc")
        if verb == "list":
            self.assertEqual(args, ("--scope", "workspace"))
            return deepcopy(dict(docs=list(self.docs.values()), folders=self.folders))
        if verb == "create":
            uid = str(uuid4())
            page = self.row(uid, args[args.index("--title")+1], folder_id=args[args.index("--folder")+1], content=body)
            self.docs[uid] = page
            self.changes.append((verb, uid))
            if self.lost:
                raise subprocess.TimeoutExpired("doc", 1)
            return deepcopy(page)
        page = self.docs[args[0]]
        if verb == "get":
            return deepcopy(page)
        self.changes.append((verb, page["id"]))
        if verb == "edit":
            old = args[args.index("--old") + 1]
            new = args[args.index("--new") + 1]
            self.assertEqual(page["content"].count(old), 1)
            page["content"] = page["content"].replace(old, new)
            self.assertNotIn(old, page["content"])
        else:
            self.assertEqual(verb, "update")
            self.assertEqual(args[args.index("--base-revision") + 1], str(page["revision"]))
            page["content"] = body
        page["revision"] += 1
        if self.lost:
            raise subprocess.TimeoutExpired("doc", 1)

    def test_common_only_has_no_project_or_home(self):
        self.folders = [x for x in self.folders if x["id"] == SITE.folder]
        sources = self.sources[:1]
        with patch.object(sync, "home", side_effect=AssertionError("project home")):
            self.assertEqual(sync.sync(None, sources), 0)
            self.assertFalse(self.changes)
            src, = sources
            self.docs[src.contract.id]["content"] = src.render("c" * 40)
            with patch("builtins.input", return_value="all"), patch.object(sync, "published", return_value=src.head):
                self.assertEqual(sync.sync(None, sources, manual=True), 1)
            self.assertEqual(self.changes, [("update", src.contract.id)])

    def test_preview_apply_and_no_op(self):
        self.assertEqual(sync.sync(self.project, self.sources), 1)
        self.assertEqual(self.changes, [])
        self.assertEqual(sync.sync(self.project, self.sources, True), 1)
        self.assertEqual(sync.sync(self.project, self.sources, True), 0)
        self.assertEqual(self.changes, [("edit", self.project.home_id)])
        self.assertTrue(self.front["content"].startswith("保留原文"))
        self.assertTrue(self.front["content"].endswith("保留后文"))
        for item in [s.contract.id for s in self.sources]:
            self.assertEqual(self.front["content"].count("mention://doc/" + item), 1)

    def test_legacy_page_must_match_the_exact_id_and_body(self):
        src = self.sources[-1]
        uid = src.contract.id
        body = "original page"
        self.docs[uid]["content"] = body
        _, rendered = sync.inspect_page(src, list(self.docs.values()))
        self.assertIn("/example/blob/", rendered)
        self.assertIn("/docs/contracts/", rendered)
        self.assertIn("/example/blob/" + "a" * 40 + "/docs/guide.md#要点", rendered)
        self.docs[uid]["content"] += " edited"
        with self.assertRaises(ValueError):
            sync.inspect_page(src, list(self.docs.values()))

    def test_lost_reply_update_by_original_id_once(self):
        src = self.sources[0]
        uid = src.contract.id
        self.docs[uid]["content"] = src.render("b" * 40)
        self.lost = True
        sync.sync(self.project, self.sources, True)
        self.assertIn("blob/" + "a" * 40 + "/docs/v3/guide.md#要点", self.docs[uid]["content"])
        self.assertEqual(self.changes, [("update", uid), ("edit", self.project.home_id)])

    def test_stale_conflicting_or_missing_doc_stops_before_write(self):
        uid = self.sources[-1].contract.id
        for change in (
            dict(content="独立编辑"),
            dict(folder_id=SITE.folder),
            dict(visibility="private"),
            dict(title="已改名"),
        ):
            with patch.dict(self.docs[uid], change), self.assertRaises(ValueError):
                sync.sync(self.project, self.sources, True)
        del self.docs[uid]
        with self.assertRaises(ValueError):
            sync.sync(self.project, self.sources, True)
        self.assertEqual(self.changes, [])

    def test_ambiguous_or_moved_folders_stop(self):
        with patch.dict(self.folders[-1], parent_id=None), self.assertRaises(ValueError):
            sync.sync(self.project, self.sources, True)
        self.folders.append(self.folders[1].copy())
        with self.assertRaises(ValueError):
            sync.sync(self.project, self.sources, True)
        self.assertFalse(self.changes)

    def test_parallel_change_and_duplicate_name_stop(self):
        src = self.sources[1]
        prev = self.docs[src.contract.id].copy()
        self.docs[prev["id"]]["revision"] += 1
        with self.assertRaises(ValueError):
            sync.publish(self.project, src, prev, "不得覆盖")
        self.docs["duplicate"] = dict(prev, id="duplicate")
        with self.assertRaises(ValueError):
            sync.sync(self.project, self.sources, True)
        self.assertFalse(self.changes)

    def test_old_or_modified_navigation_is_not_replaced(self):
        self.front["content"] = sync.NAV + "\n\n自定义入口\n\n" + self.project.anchor
        with self.assertRaises(ValueError):
            sync.sync(self.project, self.sources, True)
        self.assertFalse(self.changes)

    def test_manual_blank_cancels_and_invalid_selection_never_writes(self):
        with patch("builtins.input", return_value=""):
            self.assertEqual(sync.sync(self.project, self.sources, manual=True), 0)
        for bad in ("0", "1,9", "-1", "a", "yes"):
            with patch("builtins.input", return_value=bad), self.assertRaises(ValueError):
                sync.sync(self.project, self.sources, manual=True)
        self.assertFalse(self.changes)

    def test_manual_selected_update_only_and_changed_source_stop(self):
        for src in self.sources[:2]:
            self.docs[src.contract.id]["content"] = src.render("b" * 40)
        with patch("builtins.input", return_value="all"), patch.object(
            sync, "published", return_value="c" * 40
        ):
            with self.assertRaises(ValueError):
                sync.sync(self.project, self.sources, manual=True)
        self.assertFalse(self.changes)
        with patch("builtins.input", return_value="2"), patch.object(
            sync, "published", return_value="a" * 40
        ):
            self.assertEqual(sync.sync(self.project, self.sources, manual=True), 1)
        self.assertEqual(self.changes, [("update", self.sources[1].contract.id)])
        self.assertEqual(sync.sync(self.project, self.sources), 2)

    def test_home_only_rechecks_project_head(self):
        def published(repo, name):
            return ("b" if name == self.project.repository else "a") * 40
        with patch("builtins.input", return_value="1"), patch.object(sync, "published", published):
            with self.assertRaisesRegex(ValueError, "远端提交已变"):
                sync.sync(self.project, self.sources, manual=True)
        self.assertFalse(self.changes)

    def test_manual_home_only_and_clean_run_no_prompt(self):
        with patch("builtins.input", return_value="1"), patch.object(sync, "published", return_value="a"*40):
            self.assertEqual(sync.sync(self.project, self.sources, manual=True), 1)
        self.assertEqual(self.changes, [("edit", self.project.home_id)])
        with patch("builtins.input", side_effect=AssertionError("unexpected prompt")):
            self.assertEqual(sync.sync(self.project, self.sources, manual=True), 0)

    def test_retired_sources_stay_out_of_publication(self):
        self.assertEqual({Path(s.path).stem for s in self.sources}, {"delivery", "report"})
        for title in ("作业手册", "执行模板"):
            self.front["content"] = f"## {title}速查\n\n" + self.project.anchor
            with self.assertRaisesRegex(ValueError, "旧导航"):
                sync.sync(self.project, self.sources, True)
        self.assertFalse(self.changes)

    def legacy_home(self):
        block = sync.navigation(self.project, {src: self.docs[src.contract.id] for src in self.sources})
        self.front["content"] = self.front["content"].replace(self.project.anchor, block)
        # Synthetic new contracts exercise first publication without registering retired sources.
        self.new_paths = ["docs/contracts/example-a.md", "docs/contracts/example-b.md"]
        items = tuple(sync.Contract(p, Path(p).stem, "") for p in self.new_paths)
        self.project = replace(self.project, contracts=self.project.contracts + items)
        self.project_sources()
        return block

    def test_pending_sources_keep_existing_contracts_usable(self):
        self.legacy_home()

        def pending(repo, verb, *args):
            if verb == "log" and args[-1] in self.new_paths:
                return b""
            return self.git(repo, verb, *args)
        with patch.object(sync, "git", pending):
            self.assertEqual(sync.sync(self.project, self.sources), 0)
            self.assertEqual(self.output.getvalue().count("待首次推送"), len(self.new_paths))
            first, new, last = self.project.contracts
            self.project = replace(self.project, contracts=(first, replace(new, id=str(uuid4())), last))
            self.project_sources()
            with self.assertRaises(ValueError):
                sync.sync(self.project, self.sources, True)
        self.assertFalse(self.changes)

    def test_unpinned_page_in_different_folder_is_not_recreated(self):
        self.legacy_home()
        uid = str(uuid4())
        self.docs[uid] = self.row(uid, self.project.contracts[1].title, folder_id=self.project.folder_id)
        with self.assertRaisesRegex(ValueError, "其他目录已有同名页"):
            sync.sync(self.project, self.sources, True)
        self.assertFalse(self.changes)

    def test_contract_partial_selection_lost_create_and_navigation(self):
        old = self.legacy_home()
        home_index = len(self.new_paths) + 1
        self.assertEqual(sync.sync(self.project, self.sources), home_index)
        self.assertFalse(self.changes)
        self.lost = True
        with patch("builtins.input", return_value=f"2,{home_index}"), patch.object(sync, "published", return_value="a"*40):
            self.assertEqual(sync.sync(self.project, self.sources, manual=True), 2)
        self.assertIn("Example Project/交付契约/example-b", self.output.getvalue())
        self.assertEqual(self.docs[self.changes[0][1]]["folder_id"], self.project.contracts_folder_id)
        self.assertIn(old.split(self.project.anchor)[0].rstrip(), self.front["content"])
        self.assertNotIn("执行模板速查", self.front["content"])
        self.assertEqual(sync.sync(self.project, self.sources, True), len(self.new_paths))
        self.assertEqual(sync.sync(self.project, self.sources), 0)
        self.assertEqual([v for v, _ in self.changes].count("create"), len(self.new_paths))
        self.assertEqual(self.front["content"].count("mention://doc/"), len(self.sources))
        self.assertIn("example-a", self.front["content"])
        self.assertIn("example-b", self.front["content"])
        for src in self.sources:
            page, = [row for row in self.docs.values() if row["title"] == src.title]
            self.assertEqual(page["folder_id"], self.project.contracts_folder_id if src.project else SITE.folder)

    def test_skip_home_and_refuse_edited_navigation(self):
        self.legacy_home()
        before = self.front["content"]
        with patch("builtins.input", return_value="1"), patch.object(sync, "published", return_value="a"*40):
            self.assertEqual(sync.sync(self.project, self.sources, manual=True), 1)
        self.assertEqual(self.front["content"], before)
        self.front["content"] = before.replace(self.project.anchor, "已有维护说明\n" + self.project.anchor)
        with self.assertRaises(ValueError):
            sync.sync(self.project, self.sources, True)
        self.assertEqual(len(self.changes), 1)
