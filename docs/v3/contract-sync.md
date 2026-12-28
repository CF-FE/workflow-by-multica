# 交付契约的同步和查阅

协作仓维护[通用交付契约](contracts/delivery.md)、[发布程序](../../scripts/sync_contracts.py)和[推送提醒](../../hooks/pre-push)。项目仓维护 `docs/contracts/`、项目专业工具和根目录的 `contract-sync.json`。Multica 共享知识页供速查。原卡锁定的提交、附件、授权和停令仍有效，不能随知识页更新自动换版。

## 接入一个项目

在项目仓提交以下格式的 JSON。示例为占位说明，实际使用时填写同一工作区内核实过的 ID 和原文。工作区 ID 必须匹配平台绑定的工作区。项目主目录与项目同名。工作区根目录的「交付契约」存通用页，项目目录的「交付契约」存项目页，按父目录与 ID 区分。首页和文件夹均应已存在且对工作区可见。

```json
{
  "repository": "example-project",
  "workspace_id": "<工作区 UUID>",
  "project_id": "<项目 UUID>",
  "title": "示例项目",
  "folder_id": "<项目主目录 UUID>",
  "contracts_folder_id": "<项目内交付契约目录 UUID>",
  "home_id": "<项目首页 UUID>",
  "home_title": "示例项目入口",
  "anchor": "## 从原卡开始",
  "contracts": [
    {
      "path": "docs/contracts/report.md",
      "title": "报告交付契约",
      "id": "<原知识页 UUID>"
    }
  ]
}
```

- `repository` 是 CF-FE 下项目仓的仓名。只在经核实的本地仓库运行。脚本分别检查两仓的 GitHub 来源、本地 `origin/main` 和远端主线，读取已推送的项目清单，忽略工作树草稿。
- `anchor` 是首页唯一的二级标题。「交付契约速查」紧靠其上，先列通用页，再按清单顺序列项目页。标题不含 Markdown 链接。旧导航缺页、链接顺序变化或夹有人工正文时，先核原版再合并。
- 只发布显式登记的可共享契约。新页用 `"id": ""`，首发后核实并回填 ID。已固定的页不能清空 ID 后再建。已存在的跨仓旧页需额外填写该项的 `previous_sha256`，即原页完整正文 UTF-8 字节的 SHA-256 小写十六进制值。先将线上原件与可信旧版渲染结果逐字节核对，禁止直接把未知编辑当作可覆盖的基线。通用页首次换源摘要由平台维护。
- 契约以一级标题起首，下一段以版本号（如 `v1`）开头。平台站点清单的 package_bindings 按项目仓名指定同级 workspace-prompts 下的包绑定文件名。登记项目按包的受信发行提交选版，并校验项目、工作区、仓库、主线祖先和契约原件。entrypoints 按仓名映射首页 home、项目概览 overview 及岗位 UUID 到必查路径列表。换版先核定并更新这些指引，再同步六类或其他已登记契约。未登记配套版本时取每份文件最近一次进入主线的提交，核文件与该提交一致，把同仓相对链接解析成当次提交中的文件链接。跨仓引用请直接使用完整提交的 HTTPS 链接。私有输入、凭据和授权回执留在原入口。

## 预演与发布

协作仓不内置线上 ID。维护者从独立平台仓选取已核定的[工作区绑定](https://github.com/CF-FE/multica-platform/tree/main/deployment/contracts)，显式传给 `--site`。版本 `schema: 1` 的 `workspace`、`folder` 指定工作区与通用目录，`pages` 绑定通用来源相对路径和知识页 ID，`previous` 按页 ID 记录允许换源的旧页摘要。`projects` 按项目仓名登记已核准的 `contract-sync.json` 原始字节 SHA-256。项目不得自授发布范围，不得将项目提供的文件作为平台绑定。清单变化时先独立核实目标、权限、导航与旧页摘要，再由维护者更新平台登记，不能自动采信新摘要。

在协作仓根目录运行。无绑定时只核本地通用契约和相对引用，不调用 Git 远端或 Multica。仅选绑定时只核线上通用页，不查项目或首页。两者齐备才装配该项目页和导航。

```sh
python3 -B scripts/sync_contracts.py --check
: "${SITE:?请指定平台维护的绑定文件}"
python3 -B scripts/sync_contracts.py --site "$SITE" --check
: "${PROJECT_DIR:?请指定已核定项目仓根目录}"
python3 -B scripts/sync_contracts.py --site "$SITE" --project-dir "$PROJECT_DIR" --check
```

默认只预演。`--check` 有差异或核验异常时返回非零。推送后由公子决定发布范围。经授权，将 `--check` 替换为 `--manual` 查看差异，输入序号（多项以逗号分隔）选择页面，输入 `all` 选全部，回车取消。首页导航单独选取，只纳入已发布页和本次新建页。仅当公子明确授权整批写入才使用 `--apply`。不设置自动同步。

脚本按原 ID 和修订号更新并读回。遇到重名、可见性或目录变化、独立编辑、来源不明、原页丢失，停止并核对原件。跨页操作没有事务，中断时保留原绑定和项目参数，先用 `--check` 核对已写项目，按原页或原目录和标题查回，不盲目重发。条款回退应在所属仓提交修正版。页面恢复遵循[知识库操作](../../skills/multica-backend/references/knowledge-base-operations.md#修改与恢复)，不能恢复已撤销的权限。

## 可选推送提醒

协作仓和项目仓可安装同一份 [pre-push](../../hooks/pre-push)。分别检查 `git config --get core.hooksPath` 与 `git rev-parse --git-path hooks/pre-push`，原有钩子先核职责，避免覆盖。仅在默认路径未安装时复制脚本并核对可执行位。提醒仅比较推送范围中的 `docs/v3/contracts/`、`docs/contracts/` 和 `contract-sync.json`。新分支优先比较与本地 `origin/main` 的共同祖先。标签、删除分支和未提交内容不触发。钩子不联网、不发布、不阻止推送。推送成功、发布成功和在途任务验收分别核对。

## 离线测试

```sh
python3 -B -m unittest discover -s tests -p 'test_contract*.py'
```

测试使用隔离仓和模拟知识页，覆盖两仓定版、原页防覆盖、部分选择、推送范围、并发冲突和失联查回。
