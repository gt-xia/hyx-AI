# ppt-lecture-ocr-to-docx

把讲义式/课件式课程视频合集（B 站多分 P 的 PPT 录屏课）整理成一份**带多级导航大纲的 Word 文档**：逐讲逐页还原 PPT 文字，可选附口播逐字稿。全程本地离线，不依赖 B 站登录态或官方字幕。

与同仓库 [`video-to-docx-summary`](../video-to-docx-summary) 的区别：

| 技能 | 适用视频 | 路线 |
|---|---|---|
| `ppt-lecture-ocr-to-docx` | 讲义式 PPT 录屏（PPT 即完整讲稿），要求逐页保真、集数多 | 本地 macOS Vision OCR 逐页提取 PPT 文字 |
| `video-to-docx-summary` | 口播为主、PPT 只是配图，允许 AI 二次提炼 | 语音转写 + 清洗 + AI 重组大纲 + 配关键截图 |

## 目录结构

```
ppt-lecture-ocr-to-docx/
├── SKILL.md                       # 核心决策顺序与完整工作流
├── scripts/
│   ├── fetch_pages.py             # B站 API 拉分P清单 → pages.json
│   ├── download_all.py            # yt-dlp 串行批量下载（断点跳过+重试）
│   ├── ocr_line.swift             # macOS Vision accurate OCR（输出 字高|y|x|文本）
│   ├── pipeline.py                # 公共核心：抽帧/并行OCR/页去重/清洗/文稿去重
│   ├── run_ppt_ocr.py             # 全量 PPT 文字提取（主力）
│   ├── run_sub_ocr.py             # 可选：口播逐字稿提取
│   └── build_word.py              # 汇总 → 带三级导航大纲 Word（自包含）
├── references/
│   ├── decision-log.md            # ★ 一步一步的思考过程全文（实战决策链）
│   ├── env-pitfalls.md            # 本机/沙箱/OCR 实测坑与对策
│   └── tuning-guide.md            # 阈值调参方法与质量抽检清单
└── assets/
    └── config.template.py         # 工作目录配置模板
```

## 快速开始

```bash
# 0. 环境
PY=~/.workbuddy/binaries/python/envs/default/bin/python
$PY -m pip install -q imageio-ffmpeg python-docx pillow
# 复制配置模板到工作目录并填写 BVID / COURSE_TITLE / NOISE_* 等
cp assets/config.template.py <WORK>/config.py
# 编译 OCR 工具到工作目录
cd <WORK> && swiftc -O <skill>/scripts/ocr_line.swift -o ocr_line

# 1. 拉分P清单 → 2. 批量下载
$PY scripts/fetch_pages.py <BVID> <WORK>/pages.json
$PY scripts/download_all.py <WORK>

# 3. 全量 PPT 文字（拆成 ≤10 讲小批串行，防凭证过期）
$PY scripts/run_ppt_ocr.py <WORK> 1 10
# ... 逐批跑完

# 4. 生成带大纲 Word
$PY scripts/build_word.py <WORK>

# 5.（可选）补口播逐字稿后重生成
$PY scripts/run_sub_ocr.py <WORK> 1 10
$PY scripts/build_word.py <WORK>
```

详细决策理由、踩坑与调参见 [SKILL.md](SKILL.md) 和 [references/decision-log.md](references/decision-log.md)。
