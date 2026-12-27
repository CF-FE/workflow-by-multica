# 凡人项目 V3 维护范围

本目录接管 [六份契约](docs/contracts/) 和 [五个岗位包](skills/)。项目名、原卡、签认和在途版本继续按原登记核对。契约链接指向本仓 [通用交付契约](../../docs/v3/contracts/delivery.md)，链接调整会改变文件摘要，既有卡片仍用当时定版。

迁入基线为 CF-FE/fanren-work 的 `039d5d398a081d7e57d132297b966c781fc1e530` 加迁入时音频包的六处工作树文件变动。包括 `SKILL.md`、`references/interface.md`、`scripts/audio.py`、`scripts/monitor.py`、`scripts/qa_client.py` 和 `tests/test_resume.py`。迁入时核过五个岗位包共 35 个受管文件，均与源工作树字节一致。该基线不代表现场部署版本。

- [制作依据](docs/production-reference-guide.md)所引用的声线和封面方法取自原 Qwen 与说书包的参考文档，收在 [专项参考](docs/references/)。声线保留输入与固定声线恢复章节。单票核对步骤由原 decisions/README.md 摘入[宿主说明](docs/audio-episode-binding.md)。旧岗位包、历史工作流和项目备份不随本目录分发。
- [样片索引](assets/voice-samples/README.md)和[封面案例](assets/covers/README.md)保留来源、校验依据与原件链接。二进制素材仍在原项目，按原卡核权取用。模型、私有配置、现场账和凭据留在受管环境。

## 本地验证

在本目录使用配有 pytest、[视觉依赖](skills/fanren-visual/requirements.txt)、ffmpeg、ffprobe 和中文字体的环境。以下为本次 macOS 复验命令，其他宿主按实际字体文件和字形集索引调整。

```sh
COVER_TEST_FONT=/System/Library/Fonts/PingFang.ttc COVER_TEST_FONT_INDEX=0 PYTHONDONTWRITEBYTECODE=1 python3 -B -m pytest -q -p no:cacheprovider -rs skills tests docs/tools
```

迁入时 136 项通过，无跳过。覆盖本地夹具与工具行为，未操作生产宿主、录音或知识页。
