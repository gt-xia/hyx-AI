# video-to-docx-summary

把视频或音频来源（B站 / 小红书 / YouTube 等平台链接，或本地文件）转写成文字、过滤营销与冗余、重组为结构化大纲，并生成带关键截图的高级 Word 总结文档。

## 目录结构

```
video-to-docx-summary/
├── SKILL.md                          # 完整工作流与实战经验
├── scripts/                          # 各阶段可执行脚本
│   ├── fetch_meta.py                 # 解析链接/本地文件，产出 meta.json
│   ├── download_media.py             # 下载媒体 + 提取 16k WAV
│   ├── transcribe.py                 # faster-whisper 并行转写
│   ├── clean_text.py                 # 繁转简 + 术语纠正 + 营销过滤
│   ├── extract_frames.py             # 抽帧 + 信息量筛选 + 转 PNG
│   ├── orchestrate.py                # 阶段 2-5 一键编排
│   ├── build_docx.py                 # 生成 Word 文档
│   └── verify_docx.py                # 渲染 PDF 检测空白页
├── assets/                           # 配置与内容模板
│   ├── clean_config.template.json    # 术语纠正与营销过滤词表
│   └── content_data.template.py      # 大纲内容数据模板
└── references/                       # 方法论与踩坑速查
    ├── platform-adapters.md
    ├── content-organization.md
    └── troubleshooting.md
```

## 快速开始

```bash
pip3 install -q requests faster-whisper opencc-python-reimplemented python-docx pillow pymupdf
# 需 ffmpeg；libreoffice 仅验证阶段需要

python3 scripts/fetch_meta.py "<链接或本地路径>" <工作目录>
python3 scripts/orchestrate.py <工作目录> download
# 阅读 clean/cNN.txt，按 assets/content_data.template.py 填写 content_data.py（大纲）
python3 scripts/build_docx.py <工作目录> <输出.docx>
python3 scripts/verify_docx.py <输出.docx>
```

各阶段均可断点续传，中断后重跑安全。详细步骤、平台适配与关键经验见 [SKILL.md](SKILL.md)。
