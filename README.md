# Workflow by Multica · V3

本仓统一维护 V3 协作规则、角色、交付契约、项目 Skill 和执行工具。项目进度、验收、停令和在途版本以所属 Multica 原卡为准。

[迁移清单与交叉评审](docs/v3/migration.md) · [4+1 架构图](docs/v3/views/README.md) · [五图合册](docs/v3/views/multica-v3.pdf)

## 开展一次交付

任务依赖按树形组织。每个非根任务只认一个直接父级，父级向下给定版输入，子级向上交成果。同级不互设前置、不相互催办。需要另一支成果时，由共同父级核收后逐层供给，输入齐备再派工。就绪分支并行，缺件只停相关分支。

专业工具和项目 Skill 随岗长期配备，生产调用权由对应专业岗独占。质量岗可查同版依据、用验收入口独验，负责人核收，均不代生产。共享硬件不转移权限。

1. 按[协作方案](docs/v3/project-collaboration-proposal.md)和[服务职责](docs/service-responsibilities.md)确定交付目标、供给方、执行人、独审人和接收人。用[角色库](docs/role-library.md)、[运行时选型](docs/harness-role-guide.md)和[组队指南](docs/deploy/workspace-squad-onboarding.md)核对任岗条件。外部[角色原件](roles/README.md)仅供追溯。
2. 按 [ADR-011](docs/v3/decisions/011-delivery-contracts.md)在原卡选定[通用契约](docs/v3/contracts/delivery.md)与项目契约。用[后端 Skill](skills/multica-backend/SKILL.md)建项，用[协作 Skill](skills/workspace-coordination/SKILL.md)派工、复审和接续。
3. 参照[凡人项目](projects/fanren-work/README.md)核齐[六份专业契约](projects/fanren-work/docs/contracts/)、[五个岗位包](projects/fanren-work/skills/)和[分工](deployment/workspace-prompts/fanren-project.txt)。配音岗使用[受管入口](deployment/fanren-audio/host416.md)，独审和父级核收分别留证。

## 维护与验证

| 工作 | 入口 |
|---|---|
| 更新规则与岗位 | [项目级指令](deployment/workspace-prompts/) · [复审路由](docs/deploy/self-hosted-workflow-routing.md) · [小队方法](docs/squad-specialization.md) |
| 核对接口和权限 | [接口资料](integrations/README.md) · [授权](skills/authorization-guard/SKILL.md) · [工作目录安全](docs/v3/workspace-safety.md) |
| 发行与恢复 | [契约同步](docs/v3/contract-sync.md) · [定版取包](deployment/dsh-ops/fanren-skill-read.md) · [升级与退役](docs/v3/project-collaboration-upgrade.md) |
| 查设计依据 | [实施与验收](docs/v3/project-collaboration-implementation-plan.md) · [方案评审](docs/v3/project-collaboration-review.md) · [独立盲审](docs/v3/fanren-blind-review.md) · [事件记录](docs/v3/incident-177.md) |

在仓库根运行下列离线检查。五包测试另见[项目验证步骤](projects/fanren-work/MIGRATION.md)。使用 Python 3.11 及支持直接运行 TypeScript 的 Node。

```sh
python3 -B -m unittest discover -s tests
python3 -B -m unittest discover -s deployment/workspace-safety
python3 -B -m unittest discover -s deployment/dsh-ops
python3 -B -m unittest discover -s deployment/fanren-audio -p test_managed_voice.py
python3 -B -I -S deployment/fanren-audio/test_inspect416.py
python3 -B -I -S deployment/fanren-audio/test_local_release.py --build-only
node --test deployment/dsh-ops/*.test.cjs deployment/workspace-safety/guard.test.mjs
```

按[迁移边界](docs/v3/migration.md)区分现行入口和历史证据。旧仓固定提交供复核，外部服务保留各自的运行配置。请勿将私密输入、生产账本或凭据写入本仓。
