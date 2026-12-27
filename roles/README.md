# 角色原件与方法库

按交付结果查阅 [V3 岗位定义与首单验收](../docs/role-library.md)，再按[选型指南](../docs/harness-role-guide.md)确认运行时和工具。岗位指令在本仓维护。下列固定版本供追溯和复用，历史任职、派发资格、宿主能力与上游安装命令均不构成当前授权。

| 本地资料 | 来源与固定提交 | 收录范围 |
| --- | --- | --- |
| [Worker 与角色库](herdr-4-codexcloud/docs/worker-library/README.md) | CF-FE/herdr-4-codexcloud · `742ab342355b32b70e2bac5ab8cc64290d56e23b` | Worker 1.0.0、角色 1.0.3、[组织分工](herdr-4-codexcloud/skill/organization-collaboration/SKILL.md) |
| [工程岗位](agent-skills/docs/agents.md) | addyosmani/agent-skills · `8c99fa36d90068c82d547f7c12a9d67a3e95f4ee` | 5 份岗位原件、[工程方法](agent-skills/skills/)、命令及参考资料，保留 [MIT 许可](agent-skills/LICENSE) |
| [产品方法](pm-skills/README.md) | phuryn/pm-skills · `9af7bfd0bc47fdad43c2eaa7a43cd13918e7aaef` | 按岗位选录的方法及命令，含[迁移说明](pm-skills/pm-ai-shipping/README.md)，保留 [MIT 许可](pm-skills/LICENSE) |

原件沿用来源仓库相对目录。产品索引按 V3 用途重编。关联说明中超出角色库范围的旧执行器、测试和运维记录链接指向相同提交。本仓不安装历史插件或启用旧调度器。

## 历史角色原件

例如，旧的「声音生产与字幕后期」把三个岗位放在一起。V3 按[项目分工](../deployment/workspace-prompts/fanren-project.txt)分派配音、字幕和装配，按各自契约交接，不沿用原合并职责。

[共同职责](herdr-4-codexcloud/docs/worker-library/roles/common.md) · [机器可读索引](herdr-4-codexcloud/docs/worker-library/roles/index.json) · [来源清单](herdr-4-codexcloud/docs/worker-library/source-manifest.json)

| 岗位 | 标识 | 当时用途 |
| --- | --- | --- |
| [云端Dot（组织总负责人导航）](herdr-4-codexcloud/docs/worker-library/roles/workspace/coordinator.md) | `cloud_dot_organization_lead` | 组织导航 |
| [视觉设计师](herdr-4-codexcloud/docs/worker-library/roles/workspace/visual.md) | `workspace_visual` | 专业职责 |
| [研究分析师](herdr-4-codexcloud/docs/worker-library/roles/workspace/research.md) | `workspace_research` | 专业职责 |
| [质量审查员](herdr-4-codexcloud/docs/worker-library/roles/workspace/quality.md) | `workspace_quality` | 专业职责 |
| [运行工程师](herdr-4-codexcloud/docs/worker-library/roles/workspace/runtime.md) | `workspace_runtime` | 专业职责 |
| [知识管理员](herdr-4-codexcloud/docs/worker-library/roles/workspace/knowledge.md) | `workspace_knowledge` | 专业职责 |
| [辩证复核专员](herdr-4-codexcloud/docs/worker-library/roles/workspace/dialectic.md) | `workspace_dialectic` | 专业职责 |
| [凡人项目负责人](herdr-4-codexcloud/docs/worker-library/roles/projects/fanren-owner.md) | `fanren_owner` | 组织导航 |
| [原著考据与剧情策划](herdr-4-codexcloud/docs/worker-library/roles/projects/fanren-canon-story.md) | `fanren_canon_story` | 专业职责 |
| [演义编剧与人物表演](herdr-4-codexcloud/docs/worker-library/roles/projects/fanren-script-performance.md) | `fanren_script_performance` | 专业职责 |
| [声音生产与字幕后期](herdr-4-codexcloud/docs/worker-library/roles/projects/fanren-audio-production.md) | `fanren_audio_production` | 专业职责 |
| [软件实现](herdr-4-codexcloud/docs/worker-library/roles/workspace/software-implementation.md) | `software_implementation` | 专业职责 |
| [产物处理](herdr-4-codexcloud/docs/worker-library/roles/workspace/artifact-processing.md) | `artifact_processing` | 专业职责 |
