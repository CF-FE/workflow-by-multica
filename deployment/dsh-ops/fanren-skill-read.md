# Win DSH 从 GitHub 读取凡人 Skill

适用 cloud-work 的音频制作、产物处理、Win 质量审查员与隔离质量审核员。工作区 MCP `fanren-repo`（`69d1f366-dcb7-4c67-86c3-2f7ec333e542`）仅分配这四岗，使用 stdio，按 Run 启动。保留 DSH 的仓库 MCP 规则，不要求岗位使用 Git、SSH、HTTP 或共享 Skill。

凡人项目的音频工具和 `fanren-audio` 长期配给 Win 音频制作岗。原卡指定受管安装版时，直接使用[本机已核版本](../fanren-audio/host416.md)，制作入口仅本岗本人调用。质量岗使用同版验收入口。按件核定原料、版本、交付与专项授权，停用临时考核身份不删除岗位工具。以下取包流程仅用于原卡指定仓库取包的情况。

## 岗位调用

用 `read_fanren_skill`，唯一参数 `skill` 取 `fanren-script`、`fanren-audio`、`fanren-visual`、`fanren-subtitle` 或 `fanren-assembly`。先核返回的 `commit` 和 `source` 与原卡选版一致，再核 `access`、`directory` 和逐件 `sha256`。取到程序不授予任何业务动作。

| Win 岗位 | full 完整岗位包 | review 同版验收摘录 |
|---|---|---|
| 音频制作 | 音频 0.6.1 | 其他四类 |
| 产物处理 | 字幕和装配，分件任责 | 其他三类 |
| 质量审查员、质量审核员 | 无 | 全部五类 |

编剧、视觉设计师在其他宿主任责。此入口不向任何 Win 岗位发放完整台本或视觉包。所有摘录均从同一提交的完整包验摘要后提取，独审岗不领用生产包或生产权限。旧 0.2.4 音频读本不再下发。

- `full` 在原卡授权内按当前目录的 SKILL.md 执行。用返回的 `python_executable` 及 `-X utf8 -B`，PowerShell 按需设 `[Console]::OutputEncoding=[System.Text.Encoding]::UTF8` 和 `$env:PYTHONUTF8='1'`。音频生产仅限受管安装版。
- `review` 只含各包 SKILL.md 中独验所需章节及核验方法。字幕另附同版 `scripts/check_srt.py`，只能核正文和时码。音频按[受管整轨核验](../fanren-audio/host416.md)使用 `station.py verify --mp3-sha256` 和独立取得的摘要，单槽按[独听指引](audio-review-instructions.md)用 `review_listen.py`。整轨核验需要所有分件核收，不能替代实听。
- 台本、视觉、音频、字幕和装配的混合程序同时有制作功能，摘录内的命令供核对验法，不分发这些脚本。未部署相应的独验入口时，把未验项和影响交父级解决，不得借用生产身份或将自检视作独验。
- 每次调用按四岗、工作区、原生任务 ID 和宿主目录核验，检查 daemon 目录归属、受管环境、原卡的凡人项目绑定和活动 Run。仅接受宿主固定 CLI 及当次 Run 身份，失联或缺证拒绝。复用旧 workdir 仅适用于同卡同岗质量组长，并核当前 daemon 上下文。隔离审查根限 worktree。
- 副本在本 Run 的 `fanren-skills/<包名>-<access>-<提交前12位>/`。缓存、原件或已交副本不符时停止，保留冲突现场。不要重用其他 Run 的副本。

### 工具受限时

整轨 verify 需要有效期内、无停令和撤销、全部分件核收齐备。只读查历史件按[质量小队的核验边界](../../docs/quality-review-methods.md#v3-独验边界)办理。复核不解停、不重录。独验摘录提供标准，不证明核验程序已可用。

## 宿主维护

源码见 [fanren_skill_read.py](fanren_skill_read.py)。安装目录为 win-work 的 `%USERPROFILE%\.multica\integrations\fanren-skill-read`。MCP 命令采用本机 Python 3.11.15 绝对路径，参数 `-I -B -S` 和安装目录中的脚本绝对路径。不要固定 cwd，使用 Daemon 传入的任务工作树。业务脚本使用同目录下的独立 venv，Pillow 13.0.0、fontTools 4.69.1。未修改系统、DSH 或录音解释器。

仅宿主维护人在核准提交后，使用原 Python 运行 `reader-<完整提交>.py --revision <完整提交> --prepare`。准备程序按本仓固定路径稀疏检出，核五包完整摘要。旧版缓存保留回退。原 MCP 启动路径 `fanren_skill_read.py` 为固定版本入口，核维护版脚本摘要后传入同一提交，不接受调用方设置版本。确认四岗无在途后再原子切换，回退恢复原入口与匹配缓存。

先运行 `python3 -B -m unittest discover -s deployment/dsh-ops -p test_fanren_skill_read.py` 和 `python3 -B -m unittest discover -s tests -p test_v3_sources.py`。切换后核宿主脚本、真实缓存与 MCP 工具列表。真实岗位的原生凭据、独验工具和使用效果仍需获准的新 Run 验证。

## 迁移前的现场记录

2026-12-26，Win 配音岗仅在读取 `fanren-audio` 时固定 [0.3.0，7d5f6673](https://github.com/CF-FE/fanren-work/commit/7d5f6673d634e8d82daa81ae99241e018f2d3805)，取包器按原生 `MULTICA_AGENT_ID` 选择 `AUDIO_REV` 和 `AUDIO_PIN`。新缓存缺失或摘要不符时拒绝交件。实际 Run 必须核返回的 commit，身份未传入时不能拿默认版替代。该版的正式和 QA 调用端均未启用。Win 维护侧核五件摘要、帮助入口及 25 项合成测试通过。回退用同目录 `previous-fe2da1de-into-7d5f6673.py`（SHA-256 前缀 `aa844c1c`）及原缓存，保留在途和历史。

其他包和其他岗位仍固定 [fe2da1d](https://github.com/CF-FE/fanren-work/commit/fe2da1de9a5ab4b22db0bfa9ddd0cedd8d154eea)。换版时从可信定版提交的每个包按相对路径排序，用 `verified` 的原字节算法复算并复核五个摘要，更新 REV 与 PINS。保留旧版本和绑定供回退。仅由宿主维护人在获准换版后运行脚本的 `--prepare`，通过 GitHub SSH 只读稀疏检出并校验。缓存命中仍验摘要；缺失或已变更时岗位调用直接报错，不自动更新。GitHub 账户密钥只供宿主维护，MCP 工具无密钥、地址、分支或命令参数。

新发行先运行 `python3 -B -m unittest discover -s deployment/dsh-ops -p test_fanren_skill_read.py`，核目标机脚本与包摘要，再用新 Run 验证。回退时按原 MCP ID 恢复已核发行，或只对受影响岗位用 `multica agent mcp disable <agent-id> <server-id>` 并读回，不动其他服务、工作区资源及全局 SSH 配置。

项目字幕 0.2.2，台本、视觉、装配 0.2.3，音频 0.2.4（配音岗 0.3.0）在 Win 使用上述解释器及当前工作树继承权限的专属新目录。音频独占新目录，回执最后写入。装配用包内 pack 和 restore 核双包。不得在其他 Run 目录清理或重用残件。Mac 视觉和装配复验使用 `~/.venvs/fanren-skills/bin/python -B`，核对 Pillow 13.0.0、fontTools 4.69.1 及本机 FFmpeg、FFprobe。仅用于已获准的操作。
