# 项目仓接入 V3

协作仓发布跨项目复用的协作规范、角色能力、验权接口、交付契约和检查工具。项目负责人在项目仓维护业务输入、专业标准、工具、运行配置和验收样件。每项只有一个维护来源，不复制项目树到协作仓。

| 责任 | 项目仓提供 | 协作仓如何使用 |
|---|---|---|
| 项目负责人 | 分工、专用资源、成果目录和项目契约 | 原卡写明仓库、完整提交、相对路径、可核原料与授权边界 |
| 专业岗 | 项目 Skill、程序、依赖锁、适用样板及测试 | 按岗定版取包，凭原生身份执行。代码可读不授予生产权限 |
| 质量岗 | 同版核验入口和验收标准 | 用独立身份实取原件并验证错件会被拒，不能借用生产端凭据 |
| 维护者 | 需要同步知识页时提供 contract-sync.json，需要自定义审核时提供 deployment/workspace-prompts | 仅显式选择的项目参与组装。无项目配置时只核通用部分 |

## 在协作仓检验

以 PROJECT 指向独立项目仓的本地检出。BINDING 和 SITE 分别为平台已核准的审核绑定与知识页映射。空配置只运行本地检查。见[整改清单及验收标准](remediation.md)。只执行实际采用的集成。离线核验与线上检查分开，预演不修改线上。

```sh
python3 -IB deployment/workspace-prompts/review-prompt-source.py lint
python3 -IB deployment/workspace-prompts/review-prompt-source.py lint --binding "$BINDING" --project-dir "$PROJECT"
python3 -IB deployment/workspace-prompts/review-prompt-source.py render review-workflows --binding "$BINDING" --project-dir "$PROJECT"
python3 -B scripts/sync_contracts.py --site "$SITE" --project-dir "$PROJECT"
```

按[契约同步说明](contract-sync.md)核对项目映射、固定提交及知识页。项目仓引用[通用交付契约](contracts/delivery.md)时锁定已验证的提交和内容摘要。跨项目复用时先验证第二个使用者是否具备相同的输入、输出和验收语义，再把共用行为提取到通用接口，保留项目差异和真实用例在项目侧。

## 换源

1. 先在目标项目仓核对完整输入、专岗包、验收工具和本机适配器。对比源文件摘要、导出内容与权限，按原 ID 保留历史与审计记录。
2. 新派工提交前确认角色实际可取对应版本。已交办件继续使用原卡固定版本。在线提示、运行时缓存、知识页分别核对，不以推送成功代替上线证明。
3. 原卡复核实际 Run、交件、独审、退修和父级核收。结果未知沿执行号恢复。回退时选择上一个可验证提交，不复制旧工作流或重置已消费授权。

## 定版包的发布校验

维护者从已受信的平台绑定读取工作区、项目、允许仓库、完整提交、读取器路径及摘要、角色分工、包树与独验摘录摘要。包标识只在该项目内有效。项目提供的说明和摘录不得自行改变角色范围。当项目主线已经前移时，PROJECT 使用受信绑定修订的独立检出，保留原仓 origin 地址。维护期导出按该提交的 Git 文件集合核对字节，运行缓存仍检查实际全目录。执行前先核读取器，不能先运行未知项目导出程序。只在受控检出内由维护者执行已核过的同版导出。调用方不得提供受信绑定。

```sh
python3 -IB scripts/project_packages.py --binding "$PACKAGE_BINDING" --root "$PROJECT" --preflight
# 运行该项目定版的离线证据导出，将 JSON 保存到 EVIDENCE，禁止使用其他项目的发行脚本。
python3 -IB scripts/project_packages.py --binding "$PACKAGE_BINDING" --root "$PROJECT" < "$EVIDENCE"
```

核对通过仅说明版源匹配。宿主需在交付时校验实际原生身份、任务和目录，按绑定分发完整包或独验副本。独验自测包含同名错件和反向范围。内容核验不替代文件系统访问控制，也不授生产、签名或外发权限。
