# V3 协作接口

按[服务职责](../docs/service-responsibilities.md)选择入口。以下资料用于核实调用字段、反馈和回执。部署状态、调用权限和原卡验收仍须分别核实。

| 协作环节 | 本仓资料 | 迁入时的 CF-FE 来源 |
| --- | --- | --- |
| 登记决定、核对切换条件、追踪结果 | [登记](decision-service/docs/v2/registration-contract.md) · [切换与恢复](decision-service/docs/v2/migration-and-cutover.md) · [审计](decision-service/docs/v2/audit-contract.md) · [API](decision-service/docs/api-contract.md) · [巡查](decision-service/docs/v2/dot-worker.md) · [接入](decision-service/docs/deployment.md) · [反馈](decision-service/docs/outcome-feedback.md) | `decision-service@1f190df48072973539a7b1832e41b9b50a1d43e5` |
| 已登记的 v1 反馈 | [原版字段与样例](pins/decision-service/0955a0870a607b74e134098a3be6458a9069f9a6/docs/api-contract.md#字面字段与最小样例) | `decision-service@0955a0870a607b74e134098a3be6458a9069f9a6` |
| 项目经验检索与沉淀 | [Hindsight MCP 契约](herdr-4-codexcloud/mcp/hindsight-memory/CONTRACT.md) | `herdr-4-codexcloud@97f9678c74004a0d0c349fc5d4c63dcb4c171e3d` |
| 跨端委托与送达核对 | [Task Mailbox 协议](task-mailbox-mcp/SPEC.md) | `task-mailbox-mcp@786b640287630bf4e82c67e8fa9596a5b0488f58` |

部署说明中的 JP 备份和委托手册已改指现行维护源。资料沿用源路径。`pins/` 保留反馈规范指定的旧版样例，供原号对账。范围外的上游实现、部署和背景资料用固定提交链接追溯。此目录不含服务程序、实例配置或运行凭据。
