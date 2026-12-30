# deliverables 目录说明

本目录存放课程最终交付材料。文件中的实验数字应与 `reports/experiments/` 下的 JSON/Markdown 一致；本说明只建立文件索引，不修改材料内容。

## 文件清单

| 文件 | 类型 | 用途与说明 |
|---|---|---|
| `实验报告.pdf` | PDF | 最终实验报告，含系统、数据、实验、性能、复现与分工等章节 |
| `实验报告.docx` | Word | 实验报告可编辑版本，由 `scripts/build_deliverables.py` 生成 |
| `答辩PPT.pdf` | PDF | 答辩演示文稿的 PDF 版本 |
| `答辩PPT.pptx` | PowerPoint | 答辩演示文稿可编辑版本，由 `scripts/build_slides.cjs` 生成 |
| `演示视频_带字幕.mp4` | MP4 | 课程演示视频，时长约 3 分 10 秒，使用新版页面截图和更新后的幻灯片画面，字幕已烧录，已加入中文 AI 配音（按 `汇报讲稿.txt` 生成） |
| `汇报讲稿.txt` | 文本 | 汇报讲解稿，配合演示视频或现场演示使用 |
| `演示字幕.srt` | 字幕 | 演示视频对应的字幕文本与时间轴 |
| `汇报数据.json` | JSON | 从实验结果中整理的汇报取数文件，供 PPT 和讲稿引用 |
| `两人各20次提交计划.txt` | 文本 | 两人后续提交安排，内容与 `docs/两人各20次提交计划.md` 对应 |
| `给陈浩坚_先看这里.txt` | 文本 | 陈浩坚的 Git 与仓库维护分工说明，内容与 `docs/队友操作说明.md` 对应 |

## 材料之间的关系

- `实验报告`、`答辩PPT` 和 `汇报讲稿` 中的数字来自 `reports/experiments/*.json`，整理后的取数在 `汇报数据.json`。
- 演示视频当前使用 `assets/demo/01.png` 至 `10.png` 与 `assets/demo/durations.json` 组织画面；画面内嵌字幕的文本在 `演示字幕.srt`。配音按 `汇报讲稿.txt` 生成。
- 如果前端界面或实验结果发生更新，需要同步更新演示视频、PPT 以及报告中的截图和数字，避免材料和仓库版本不一致。

## 重建入口

- 生成报告 Word 与 `汇报数据.json`：安装 `requirements-artifacts.txt` 后运行 `python scripts/build_deliverables.py`。
- 生成答辩 PPT：安装 `package.json` 中的 npm 依赖后运行 `node scripts/build_slides.cjs`。
- 生成演示视频：使用 `scripts/encode_video.py` 或 `scripts/build_video.py`；这两个脚本生成的是无配音底版，当前视频已于 2026-12-31 按新版 UI 重新生成画面并加入中文 AI 配音。具体画面素材与运行环境以脚本和 `assets/demo/` 为准。
- 当前演示视频为静态截图版本，画面已更新为新版界面，并与 2026-12-31 版 PPT 的页面一致；审核展示使用真实 DeepSeek 在线模型，音频为按 `汇报讲稿.txt` 生成的中文 AI 配音。

## 提交前检查

- [x] 报告 PDF 与 Word 内容一致
- [x] PPT 的 PDF 与 PPTX 内容一致
- [x] 报告、PPT、视频和讲稿中的数字一致，且能对应到 `reports/experiments/` 下的文件
- [x] 演示视频与最终页面一致
- [x] 材料中没有 API 密钥、个人配置或临时运行目录
