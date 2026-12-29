# Windows DSH 独立工作区

## 现行工作方式

同卡同版已获准普通件用[当前 Run 原生下载](../../skills/multica-backend/references/access.md#普通附件)，复审在本次 Run 的新目录重新取件。受管结构化附件沿[专项入口](../../docs/v3/workspace-safety.md#win-dsh-工作树附件隔离)，仍须首次 Run、工作树和授权声明。下方 in_place 目录重定向不覆盖 workdir 或 worktree。目录选择不授予业务许可。

隔离委派沿本次 Run 默认根。pwsh 省略 workdir，先用 Get-Location 核实。禁止猜路径或复用前一次目录。工具要求必填时 workdir 可传空字符串，justification 填实际用途。标准库测试用 DSH 专用 Python。遇 ENOENT 先查工具实际传入的目录和程序，不以此认定 ACL 被拒或解释器缺失。

普通委派只按 Multica 原生在途身份、委派和项目执行方式选目录。启动器不读取 review-workspace.json。普通生产与工程沿原生目录执行。以下条件全部满足时才分离工作区。

1. Agent 最近 50 项与原 Issue 在途列表都唯一命中当前 running Run，工作区、任务、岗位、运行时、实际 cwd、触发评论与委派源一致。须为 precise 的 comment delegation，evidence.ref_id 与原触发相同。人工 fresh 重跑须在最近任务中精确核回原委派、同一岗位、运行时及触发。启动时 work_dir 可尚未上报，已有值必须匹配。
2. Issue 在 in_review，受托岗位与主责不同，项目未归档。原生委派来源与未删除、未编辑的触发记录一致，不解析正文。主责、委派人均无需是项目负责人。普通 in_progress 委派保留原目录。进行中的工程验收允许本卡主责接受另一岗位的明确隔离委派，仍须核完整委派链。只选工作目录，不授审核资格或生产许可。需要在进行中卡片隔离审核时，由委派 Run 在原生定向评论首行写紧凑 JSON `{"mode":"isolated_review","issue":"卡UUID","agent":"受托岗位UUID","source":"本次委派Run UUID"}`，按此键序代入实际 ID。只选目录，不授予权限。审核中卡片的非主责原生委派无需声明。
3. runtime list 的当前 daemon 对应 project resource list 唯一 local_directory，execution_mode 为 in_place，目录等于实际 cwd。原生 worktree 保留。原生读回缺失、身份不符或资源不明均不切换。需原地写的工作应由实际执行者作为原生 assignee 承接或走原地工程路径，不能从自由文本判断非主责受托人的写入需求。

**附件处理。** 在 `in_progress` 卡，现任项目负责人可沿同样的原生定向委派链，首行用 `{"mode":"isolated_task","issue":"卡UUID","agent":"受托岗位UUID","source":"本次委派Run UUID"}`。只用于在独立目录处理获准附件、取证或生成可回传的文件。核当前目录与 `MULTICA_DSH_TASK_WORKSPACE` 一致后才处理。没有该标志时回报未选中。审核仍用原声明和 `MULTICA_DSH_REVIEW_WORKSPACE`。两者不混用。

从运行账号的 LOCALAPPDATA 派生 MulticaReview 或 MulticaTask 独立根，按工作区、项目、Issue、岗位和 Run 五项标识的 JSON 数组计算 SHA-256 子目录。只重写该任务的 execute.cwd，移除旧会话复用，限制子进程 TEMP、TMP、TMPDIR 到与工作根同级的 <摘要>-tmp，避免 DSH 拒绝嵌套的临时根。实际路径重定向、与生产目录重叠或创建受限时拒绝启动。退出仅清理仍在原位置的空 tmp，非空证据保留。重启重新核在途，同号复用，不同 Run 隔离。原生守护进程的项目锁、账号 ACL、岗位和模型均不改变。目录选择不认证听辨能力，也不授予生产权限。

**原地实派。** 普通 direct Run 保留项目原目录。当前 Windows DSH 准备可写根需要调用者拥有该目录并具备 WRITE_OWNER。共享根不满足时，派发前改选能在原地执行的获权运行时，不能把附件模式用于索引写入。先验本机身份、原件和只读操作清单，再核实际执行权。遇环境失败按[终态接回](../../skills/workspace-coordination/references/continuation-triggers.md#交回件时触发下一步)处置，不递归修复 ACL 或切到完全权限。

### 2026-12-20 部署回执

win-work 空闲时仅替换 `~/.multica/integrations/dsh/review-workspace.cjs`，从 `89b6e65e2157` 至 `1ddcf27a5a15`（SHA-256 前缀）。启动器 `b328e2039f92` 与脚本权限未变。两端 Node 12 项通过。宿主用模拟原生委派、已装路由与真实 AclSandbox 验证新独立目录和同级临时区读写、清理。另核越界拒写及只读拒写。新模式自然委派待验。回退先核原脚本无后续修改、DSH 空闲，验证同目录 `review-workspace.cjs.router-20261220-1411.bak` 原摘要，原子恢复并对比权限和启动器。停用新声明，保留旧审核路径和既有工作成果。

## 限时指定工作目录

只有指定项目的原卡明确需要受管工作目录时，维护人才能把项目仓定版的 `assignment-workspace.json` 装在本脚本旁的受保护目录。只允许宿主维护人写入。缺省不启用，不从 Run、参数、工作目录或评论中采纳配置。配置字段为 `workspace`、`project`、`issue`、`agent` 四个 UUID、`directory`（既有 Windows 本地绝对目录）和 `expires`（带毫秒的 UTC ISO 时间）。旧宿主含专有规则时，升级前须核对原规则，并在有效期内同步受管配置，不能只替换脚本。

配置可用单个对象或非空对象数组。整份配置中的原卡不得重复，目录按 Windows 路径忽略大小写和分隔符差异后不得相同或互为父子。安装数组前须确认启动器支持多条绑定。配置格式错误、重复、重叠或文件被重定向时拒绝启动。

逐条查询同工作区、同岗位且未过期的原卡活动 Run。当前 Run ID 必须在这些结果中只出现一次，再复核原生在办卡、项目、受派人和实际目录。查询失败、过期、冲突或不匹配时不选指定目录，沿用常规流程，不改变原卡授权与状态。回退先核在途与已用数据，恢复已核旧启动器和匹配配置。

## 部署与验收

在宿主空闲时核原启动器、脚本及历史配置摘要并备份，归档旧 JSON。运行 `node --test deployment/dsh-ops/review-workspace.test.cjs`。将脚本放在当前启动器旁，保留原 profile 与钩子配置，仅以固定参数分流，替换下列宿主路径。

```bat
if /I "%~1 %~2 %~3"=="--profile multica --stdio" if "%~4"=="" goto review_workspace
call "<原DSH.cmd绝对路径>" %*
exit /b %errorlevel%
:review_workspace
"<已安装Node.exe绝对路径>" "%~dp0review-workspace.cjs" "<原DSH.cmd绝对路径>"
exit /b %errorlevel%
```

隔离覆盖跨项目、岗位、并发身份、重建上下文、错误证据、worktree、重定向和清理。生产另核原生委派及实际工具 cwd、临时目录清理、写者原地操作、原件读取和回件。受限 Python 临时文件另核 [tempfile 适配](python/README.md)。回退前核对空闲及备份后变更，恢复原生直启并保留既有证据，避免重开旧特殊路由。

## 2026-12-17 通用切换验收

脚本 deee7d52、启动器 b328e203。旧精确路由与音频专用路由已退出，宿主私有备份 native-20261217190843。运行初期 work_dir 尚未回填，核当前 daemon 所属资源、实际 cwd 与 execute.cwd。原先嵌套临时根会被 Windows 沙箱拒绝，改用各 Run 独立的同级根。生产根仍属 Administrators，未改 ACL。九组隔离用例通过，包括非项目负责人、错绑、原地制作、跨项目、并发及重启。

[CLOU-173 审核中](http://10.207.56.3:3000/cloud-work/issues/CLOU-173#comment-01a283bc-9dca-7458-a8ce-9adedd16103e) Run 01a283bb-1c3b-713a-aacb-4fe91f3589a4 与[进行中](http://10.207.56.3:3000/cloud-work/issues/CLOU-173#comment-01a283be-63ef-747e-bbd7-59df92200ce4) Run 01a283bd-af69-7a6f-b7c3-e7fadd08367d 均核实不同工作根、独立 TEMP/TMP、两处随机文件写读与清理、原卡回程。后者读回原卡，向 /tmp 重定向被拒。仅测试文件已清理，不保证 DSH 的非空缓存被删除。不同项目及普通生产写入未做实机操作。
