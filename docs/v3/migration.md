# V3 迁移清单

**现行边界**　[通用规范和接入工具](project-integration.md)由本仓维护。项目专用契约、Skill、素材、写者和测试归[凡人项目仓](https://github.com/CF-FE/fanren-work)。新件从所属项目仓定版，原卡和历史提交不换版。下列清单记录首迁，路径按当时提交解释。

2026-12-28，[项目仓 V3 切换提交](https://github.com/CF-FE/fanren-work/commit/7cc5658bd202dc90912029af5212a6b7afa1bad6)承接六份契约、五个专岗包、部署与独验。原 61 件媒体文件沿用，旧版 80 条路径已退出。原卡锁定的历史版本从 Git 取回。以下清单不用于当前派工。

## 首迁历史范围

迁移源为 multica-4-dot 工作树（基线 ddda1ca4d5828893203d5039815db302144d711f），含尚未提交的现行改动。按现行 V3 入口及其实际依赖选取。

| 范围 | 目标 | 核验内容 |
|---|---|---|
| 协作设计 | docs/v3/ | 方案、升级、实施、评审、事件、独审、ADR-011、工作目录与回收 |
| 4+1 视图 | docs/v3/views/ | 五套 SVG、PNG、合册 PDF 与导航 |
| 治理与建岗 | docs/、roles/ | 服务职责、角色库、运行时选型、小队方法、Herdr 岗位及工程和产品方法来源 |
| 交办与复审 | skills/、deployment/workspace-prompts/ | 协作与后端 Skill、项目归属、岗位指令、项目分工、复审路由和生成器、巡查 |
| 契约 | docs/v3/contracts/、projects/fanren-work/docs/contracts/ | 一份通用、六份专业，原知识页 ID 和在途版本不变 |
| 发布工具 | scripts/、hooks/、tests/ | 单仓定版、旧页防覆盖、推送提醒、离线测试 |
| 专业履约 | projects/fanren-work/ | 台本、音频、视觉、字幕、装配五包和依赖、对应测试 |
| 受管配音 | deployment/fanren-audio/、authorization/ | 现行 416 入口、构建、原号恢复、内置监控、必要授权适配及离线测试 |
| 隔离与核验 | deployment/workspace-safety/、deployment/dsh-ops/ | 附件、工作树安全、岗位核读与独审 |
| 外部接口 | integrations/ | 现行流程依赖的决策、记忆和信箱资料 |

排除 V1/V2 工作流、旧手册模板、已删除复盘、跨机首录和独立看护旧入口、平台整套部署、业务素材与私有配置。历史证据保留原提交。仓库迁入不更改线上挂载、原账、停令或验收状态，也不执行旧仓归档。

## 首迁切换记录（历史）

2026-12-27，V3 新件按[协作方案 §3.2](project-collaboration-proposal.md#32-选择依赖和接续方式)和[凡人分工](https://github.com/CF-FE/fanren-work/blob/main/deployment/workspace-prompts/fanren-project.txt)组织。任务依赖沿父子树传递，成果可按版本共享。独审不借用生产权限。下文首迁快照保留当时状态，后续变化以本节和 Git 记录为准。

| 入口 | 切换结果 |
|---|---|
| 维护仓与记忆 | 工作流、契约和角色在本仓维护，平台服务与备份在 [multica-platform](https://github.com/CF-FE/multica-platform) 维护。Hindsight 显示名 workflow-by-multica，bank ID 仍为 multica-4-dot。原 Git 仓已于 2026-12-28 归档，[末版](https://github.com/CF-FE/multica-4-dot/commit/8d14cf495d13c4ceca601d914457869f2562f251)仅供追溯。新件从本仓选版，平台维护从平台仓取件。 |
| 项目与平台 | [Decision Service 联调](https://github.com/CF-FE/decision-service/commit/1e43cbe2411b68ce4ecf2067d4fb6067a0019b39)已切至平台仓，[凡人项目](https://github.com/CF-FE/fanren-work/commit/1a9d2a1eaf024deb005f9074cd6390be29bc121e)保留业务资产和原卡选版。七份契约沿原知识页 ID 换源并核对一致。 |
| 岗位与工具 | 协作 Skill 1.49.22、后端 0.17.3 和 Guard 1.0.25 沿原 ID 更新。Win [取包与独验](https://github.com/CF-FE/fanren-work/blob/main/deployment/dsh-ops/fanren-skill-read.md)按岗位交付完整制作包或同版摘录，不再发放旧音频读本。 |
| 验收 | 独立检出复验 322 项通过，5 项需要私有输入。Win 已按四岗五包隔离复验。取包核对不构成自然业务交付验收。混合制作脚本不向独审岗分发，缺获准核验入口时须标明未验。 |

### 切换后的独立复核

[指定评审](thread://01a2b5dd-4611-7581-95b1-048f26834a67)复核了[树形接续](project-collaboration-proposal.md#32-选择依赖和接续方式)、[四岗取包](https://github.com/CF-FE/fanren-work/blob/main/deployment/dsh-ops/fanren-skill-read.md)和线上分工。上轮三项问题已处理。实际岗位能否独立履约，仍要由下一件符合授权的自然交付确认。

1. 制作岗以当次身份取得本岗定版工具，独立制作、自检、交付和处理返修。
2. 质量岗按[独验边界](../quality-review-methods.md#v3-独验边界)核对实物，用同版标准识别错件并复审。无错件样本时不虚报已验证识错。
3. 父级核收后给下游定版输入。执行叶子无需催同级，局部换版不阻塞无关分支。不为验证发起生产或增加常设审批。

## 来源与范围复核

| 来源 | 定版和处理 |
|---|---|
| multica-4-dot | 上述基线叠加迁入时工作树。协作 Skill 1.49.21、后端 Skill 0.17.2，包含当时未跟踪的[项目分工](https://github.com/CF-FE/fanren-work/blob/main/deployment/workspace-prompts/fanren-project.txt)。保留执行权限、原账和回执的边界。 |
| fanren-work | [039d5d3 加六份工作树修改](https://github.com/CF-FE/workflow-by-multica/blob/3d42f2682020329f6ae1bbda6ac3afdf026c8063/projects/fanren-work/MIGRATION.md)。五包共 35 件按原字节迁入。六份项目契约使用本仓相对链接，历史页和原卡定版不变。 |
| Herdr 与第三方岗位 | [来源与许可](../../roles/README.md)列出 Herdr 742ab342、agent-skills 8c99fa36、pm-skills 9af7bfd0。旧合并岗位仅作参考，不覆盖 V3 分工。 |
| 接口 | [服务版本表](../../integrations/README.md)保留调用规范。Decision Service 自身的 v2 接口仍为本流程所用。Multica 平台、授权服务和信箱继续独立运行。 |

[文件级迁移清单](migration-files.tsv)记录迁入时的路径、原文件和 SHA-256，清单不包含自身。源版本在各目录索引中列明。后续正常维护以 Git 定版为准，无需重写迁移快照。

## 独立交叉评审及处理

2026-12-27，[专业岗独立交付评审会话](thread://01a2b5dd-4611-7581-95b1-048f26834a67)复核了清单及原仓工作树。以下四项已纳入本地迁移，线上切换另计。

| 风险 | 处理与证据 |
|---|---|
| 新件仍从旧仓取包 | [取包器](https://github.com/CF-FE/fanren-work/blob/main/deployment/dsh-ops/fanren_skill_read.py)改用本仓完整提交、分岗路径和包摘要。Win 宿主切换时须为准备和运行指定同一份 `--revision`。旧件保留原缓存。首迁保留的旧音频读本已在 421af8e 退出取包。独验摘录来自同版制作包。 |
| 只取 HEAD 丢失音频工具更新 | 工作树整包摘要 `4e38ff243059da0d87eb4bfeda7d5ebeaa859146768487031ea1386ff8bafe75` 与[发行工具](https://github.com/CF-FE/fanren-work/blob/main/deployment/fanren-audio/local_release.py)一致。 |
| 按旧文件名裁剪会破坏构建 | 416 保留 job_observer.py、first_episode.py、role_source.py、maintain.ps1 及构建适配。授权绑定置空，隔离测试使用虚构记录。按音频契约保留条件适用的单票核验和桥接，不恢复旧首录流程。 |
| 两仓历史不相连，旧页无法按新仓祖先关系验证 | [同步程序](../../scripts/sync_contracts.py)首次仅接受同一 ID 的原版整页摘要，独立编辑拒绝覆盖。基线用旧脚本渲染，通用 4905618、台本 fe2da1d、其余五份 44ee964。后续仍核提交祖先及正文。 |

先验能力、父级备料、专业岗独立交付、质量独验和父级核收沿用现行方案。统一三入口和分批验收仍属评审建议。本次不改业务契约。QA101 的历史结果与后续停令查[416 记录](https://github.com/CF-FE/fanren-work/blob/main/deployment/fanren-audio/host416.md)和原卡，迁移不构成上岗或复产验收。

## 首迁时的离线验收与未验范围

仅用本仓文件创建临时 Git 仓并独立克隆，按[根目录命令](../../README.md)及[五包命令](https://github.com/CF-FE/workflow-by-multica/blob/3d42f2682020329f6ae1bbda6ac3afdf026c8063/projects/fanren-work/MIGRATION.md)验证。318 项通过，其中协作与来源 93、岗位核读及独审 22、工作目录安全 33、受管配音 12、Node 22、项目 136。项目测试有一条 fontTools 弃用提示。另用本地 Git 代替远端验证两类稀疏检出和缓存复用。检查七份契约同提交渲染、岗位索引、相对链接、原页冲突拒绝和受管构建。

未带入私有 416 输入，构建套件跳过 5 项原件测试，完整宿主与 QA 套件未运行。未用真实 Win 主机、GPU 或业务任务验证，不代表五岗完成自然交付。未设置远端主线、安装本机钩子、发布知识页、修改挂载、更新 bank、切换宿主或归档旧仓。归档前应核新仓远端提交、线上旧页差异、岗位实际取包回执、在途旧件可读性和独立运行的平台维护归属。若切换失败，保留原挂载与原号，按已核版本恢复，不重派或重发。
