---
name: video-to-docx-summary
description: 把视频或音频链接（B站/小红书/YouTube 等平台，或本地文件）转写成文字、过滤营销与冗余、重组为结构化大纲，并生成带关键截图的高级 Word 总结文档。当用户提供视频/音频链接（如 b23.tv 短链、BV 号、课程合集、播客、讲座录音）并要求"转成文字""总结成文档""整理成大纲""汇总课程/视频内容"时，应使用本技能。适用于多集课程、长视频、访谈、播客、会议录音等需要归档与结构化复习的场景。
agent_created: true
---

# Video to Docx Summary

## Overview

把任意视频/音频来源转化为一份结构化、可大纲浏览、带关键截图的 Word 总结文档。整条流水线分为「机器可做」与「AI 必须介入」两部分：下载、转写、清洗、抽帧由脚本自动完成；内容大纲与要点提炼必须由 AI 阅读清洗文本后完成，因为这是整个产出质量的核心，不能只看标题臆测。

## When to use

- 用户给出 B站短链（b23.tv/...）、BV 号、视频/音频直链或本地文件，要求转文字、做总结、整理成 Word 文档或大纲。
- 多集课程、系列视频、讲座、播客、访谈、会议录音的归档与结构化复习。
- 用户强调"过滤营销/啰嗦""自动生成标题""配截图""方便按大纲查看"。

## 用户硬性约定（必须遵守，来自实战反馈）

1. **不生成单独的目录页**。Word 依靠内置多级标题（Heading 1/2/3）提供大纲视图（导航窗格）即可。禁止插入 TOC 域或"目录"页。
2. **不留空白页**。封面只放极少量空段落，内容量控制在 1 页内；绝不用大量空段落撑高度（曾经因 14 个空段落导致第 2 页空白）。
3. **保留多级标题**，用户可在 Word 中折叠/展开查看大纲层级。
4. **过滤营销与冗余**：卖课引流、一键三连、加群扫码、直播互动、重复口播一律剔除。
5. **术语按领域规范书写**：ASR 同音误识要在清洗阶段纠正（如 用例/日志/断言/Skill/RAG 等）。

## Workflow

### 阶段 0：环境准备

一次性安装依赖（沙箱/本机）：

```bash
pip3 install -q requests faster-whisper opencc-python-reimplemented python-docx pillow pymupdf
apt-get update -qq && apt-get install -y ffmpeg libreoffice-writer -qq   # libreoffice 仅验证阶段需要
```

确认 `ffmpeg -version` 可用。无 GPU 时用 CPU int8 即可；有 NVIDIA GPU 可把 transcribe.py 的 device 改为 cuda 大幅加速。

### 阶段 1：解析链接，获取元数据

```bash
python3 scripts/fetch_meta.py "<链接或本地路径>" <工作目录>
```

产出 `meta.json`（分P清单：page/cid/part/duration）。平台适配要点见 `references/platform-adapters.md`。

**关键经验**：
- B站网页与 `x/web-interface/view` 在云沙箱 IP 常被 WAF(412) 拦截。脚本用「浏览器 UA + Referer + verify=False」直连 API 可绕过；若仍失败，改用 WebFetch 工具访问同一 API 端点（出口 IP 不同），让模型把返回 JSON 写入 meta.json。
- 短链 `b23.tv/...` 先用 curl -sIL 解析出 BV 号。
- 标题含"已付费允许白嫖"多为营销话术，以接口实际返回为准。先探测 playurl 是否返回完整流、是否 `is_preview`（试看片段）。
- 小红书/YouTube 无稳定公开 API，优先用 yt-dlp 下载为本地文件，再走本地文件模式。
- 务必先核实集数：标题宣称的集数（如"256集"）与真实分P数（如74集）常不一致，以 API 返回的 pages 为准。

### 阶段 2-5：一键流水线（下载→转写→清洗→抽帧）

```bash
python3 scripts/orchestrate.py <工作目录> download
```

该脚本自动按 CPU 核数起多个转写 worker，串起四个阶段。每步都支持断点续传，中断后重跑安全。也可分阶段单独运行；各脚本用法见文件头注释。

**纯音频文件（mp3/wav/m4a/flac/aac）走同一套流程，且有专门的优化分支**：`fetch_meta.py` 会写入 `is_audio=true`；`download_media.py` 直接把音频转成 16k WAV（不复制成 mp4）；`extract_frames.py` 检测到该标记会**自动跳过抽帧配图**（音频没有画面）。因此音频文件产出的 Word 不含截图，其余大纲结构一致。

**关键经验（务必遵守）**：
- **下载**：ffmpeg 直连 B站 CDN 会 403（缺 headers）；先用 requests 带正确 headers 下载视频到本地，再从本地文件提取 16k 单声道 WAV。360P(qn=16) 足够转写与截帧。
- **转写**：用 `small` 模型（质量明显好于 base），CPU int8，参数 `language='zh', vad_filter=True, beam_size=1, condition_on_previous_text=False`。多 worker 数 = CPU 核数 - 1，每个 worker `cpu_threads=2`。保留每段的 start/end 时间戳。
- **清洗**：繁体用 opencc 转简体；术语纠正用长词优先的词表；**营销过滤只删短语片段，绝不删整句**（整句删除会把技术内容删空，曾导致某集 0 字）。词表放 `clean_config.json`，模板见 `assets/clean_config.template.json`。
- **抽帧**：均匀取 8 个时间点（8%~92%），按「边缘密度×2 + 对比度×0.3」评分选信息量最高的一帧，对比度<15 视为空白/加载页扣分。**必须把选中的 JPEG 转成 PNG**——python-docx 的 add_picture 对某些 JPEG 抛 UnrecognizedImageError。
- 若某集转写缺失，单独重跑 transcribe.py 即可（断点续传会跳过已完成的）。

### 阶段 6：AI 提炼大纲（核心，不可省略）

1. 阅读 `clean/cNN.txt`（全部清洗文本）。内容多时先浏览每集标题+头尾+主题关键词，再精读关键集全文。
2. 把内容重组为「板块 → 章节 → 要点」分级大纲。每个章节覆盖若干集，每章提炼 2-6 条可落地要点，自动生成标题（如"1.2　接口分析与文档梳理：分步校验"）。
3. 复制 `assets/content_data.template.py` 为工作目录的 `content_data.py`，填写 `BOOK` 与 `APPENDIX`。模板自带的覆盖率自检会提示哪些集未被纳入章节——**必须做到全部集数 100% 覆盖**。
4. 为关键章节设置 `img=img(集号)` 配图（配置文件中已提供 `img()` 函数，指向 selected_png/pNN.png）。只给信息量高的集配图，约每 3-5 集一张即可。

详细的组织方法论见 `references/content-organization.md`。

### 阶段 7：生成 Word 文档

```bash
python3 scripts/build_docx.py <工作目录> <输出.docx>
```

脚本已固化用户约定：无目录页、无空白页封面、保留多级标题、要点列表、配图、集数索引附录、页脚页码。

### 阶段 8：渲染验证（强烈建议）

```bash
python3 scripts/verify_docx.py <输出.docx>
```

把 Word 渲染成 PDF 逐页统计文字量，自动检测空白页。这一步能发现肉眼/结构分析发现不了的空白页问题。

### 阶段 9：交付

把 docx 复制到 `/workspace`，用 present_files 展示；如需归档，用 LibraryUpload 上传知识库（更新已有节点时传 file_id）。

## Scripts

| 脚本 | 作用 |
|------|------|
| `scripts/fetch_meta.py` | 链接→meta.json（B站多P解析、短链解析、本地文件模式） |
| `scripts/download_media.py` | 批量下载媒体+提取 WAV（断点续传、备用CDN、试看检测） |
| `scripts/transcribe.py` | faster-whisper 并行转写（分片、断点续传、等待音频就绪） |
| `scripts/clean_text.py` | 繁转简+术语纠正+营销过滤（配置驱动） |
| `scripts/extract_frames.py` | 抽帧+信息量筛选+转 PNG |
| `scripts/orchestrate.py` | 阶段 2-5 一键编排 |
| `scripts/build_docx.py` | 生成 Word（固化用户约定） |
| `scripts/verify_docx.py` | 渲染 PDF 检测空白页 |

## References

- `references/platform-adapters.md`：各平台链接获取方法与 WAF 绕过策略。
- `references/content-organization.md`：大纲重组与要点提炼方法论、常见坑。
- `references/troubleshooting.md`：全流程踩坑速查表。

## Assets

- `assets/content_data.template.py`：内容数据模板（复制到工作目录填写）。
- `assets/clean_config.template.json`：术语纠正与营销过滤词表模板。
