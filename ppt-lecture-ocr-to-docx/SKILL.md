---
name: ppt-lecture-ocr-to-docx
description: 把讲义式/课件式课程视频合集（尤其是 B 站多分 P 的 PPT 录屏课，如「XX 实战 94 讲」）转为一份带多级导航大纲的 Word 文档，逐讲逐页呈现 PPT 文字、可选附口播逐字稿。当用户给出课程合集链接并要求「整理文稿和 PPT」「PPT 内容用文字或截图呈现，不单独出 PPT」「生成大纲方便按大纲预览」「94 讲/95 集全部整理」时应使用本技能。核心路线是本地 macOS Vision OCR 直接识别画面，全程离线、不依赖 B 站登录态或官方字幕；与走语音转写 + AI 重组要点的 video-to-docx-summary 技能互补，本技能适用于「要求逐页还原 PPT 原内容、集数多、需保真」的场景。
agent_created: true
---

# PPT Lecture OCR to Docx

## Overview

把讲义式课程视频（画面是 PPT 幻灯片 + 底部烧录字幕）整理成一份**按分 P 分章、带 Word 导航大纲**的文档，逐页还原 PPT 文字，并尽力补齐口播逐字稿。

整条流水线的设计前提是**先判断视频类型再选路线**：

| 视频类型 | 最优路线 |
|---|---|
| 讲义式 PPT 录屏（PPT 本身就是完整讲稿） | **本技能**：本地 Vision OCR 逐页提取 PPT 文字，不依赖字幕/登录态 |
| 口播为主、PPT 只是配图 | `video-to-docx-summary`：语音转写 + AI 重组要点 |
| 有 B 站官方字幕且能提供 SESSDATA | 直接拉官方字幕作口播稿，PPT 仍走 OCR |

本技能的最大价值不在某段代码，而在**面对「几十小时、上百集、匿名无字幕」这类规模时的决策顺序与避坑清单**——见 `references/decision-log.md`（一步一步的思考过程全文）和 `references/env-pitfalls.md`。

## When to use

- 用户给出 B 站多分 P 课程合集（如 `BV...?p=4`，几十到上百讲），要求整理文稿 + PPT 内容。
- 明确「不需要单独输出 PPT，把 PPT 上的内容呈现出来即可（文字或截图）」「输出 Word」「生成大纲方便按大纲预览」。
- 无法拿到登录态 / 官方字幕，或要求逐页保真还原 PPT，而不是 AI 二次浓缩。
- 视频是深色/浅色 PPT 讲义 + 底部白色烧录字幕。

## 核心决策顺序（一步一步做下去的思考过程）

按顺序做判断，每一步都有明确的「为什么」：

1. **先摸清规模与形态，别急着开工**。用 `x/web-interface/view?bvid=` 拿真实分 P 清单（`pages.json`：page/cid/part/duration），核实总集数与总时长——标题宣称的集数常与真实分 P 不一致。再下载 1 集样本抽几帧，用看图工具确认：是不是 PPT 讲义？字幕是官方字幕还是烧录在画面里？分辨率多少？
2. **判断字幕可得性，决定口播稿路线**。匿名调 `x/player/v2?bvid=&cid=` 看 `subtitle.subtitles`、或 `yt-dlp --list-subs` 看 `auto_captions`；两者为空则说明官方字幕拿不到。此时有两条路：向用户要 `SESSDATA` 拉官方字幕（最快最准），或本地 OCR 烧录字幕。**不要默认用户会提供登录态**，先按「完全离线也能交付」设计。
3. **认清「讲义式课程」这个关键事实**：PPT 逐页文字本身就是最准确、最完整的讲稿主线。因此把 **PPT 逐页 OCR 作为全量主体**（必做、可 100% 覆盖），把**口播逐字稿作为可选加分项**（能补多少补多少，宁缺毋滥），而不是死磕逐字稿导致整体延期。
4. **选 OCR 引擎：本地 Vision 比音频转写快一个量级**。macOS 上 `VNRecognizeTextRequest` accurate 模式识别中英混排 PPT 质量高、零成本、离线；音频转写（whisper）对 29 小时视频要数小时且需先下载音频。先写最小 Swift 工具 `ocr_line.swift` 输出 `height|y|x|text`（带字高和坐标是后续分离字幕/排版的关键），编译后用样本帧测准确率与速度再决定全量参数。
5. **两路抽帧、一次解码**：PPT 主区（上半部 `y=0..550`）按 `PPT_STEP≈16s` 抽帧用于还原幻灯片；底部字幕带按 `SUB_STEP` 抽帧用于口播稿。用 ffmpeg `split=2` 一次解码分两路，避免重复解码。裁剪宽度统一 `min(iw,1280)` 兼容个别窄分辨率分 P。
6. **PPT 页去重是质量核心**：相邻帧多来自同一页，用归一化文本 + `difflib.SequenceMatcher` 相似度（阈值 0.78）或子串包含关系合并为一页；新帧信息更多时替换代表帧。**不要在 PPT 主区按字高过滤**——部分讲义字号大（高度可达 0.10+），按字高过滤会整页误杀。
7. **字幕分离靠「字高 + 位置」双条件**：不同分 P 的烧录字幕纵向位置不一致，统一裁底部 170px，用 `字高>=0.22 且 y<0.52` 筛出大字字幕，滤掉 PPT 底行小字。白字二值化可去页脚粘连但不提速；差分过滤收益仅约 10%，不值得为提速牺牲鲁棒性。
8. **先出保底交付，再逐步补齐**：PPT 全量跑完立刻生成一版带大纲 Word 并校验交付，然后再分批补口播稿。**长任务必须拆成 ≤10 讲的小批次串行跑**——单个后台任务跑约 3 小时会触发执行凭证过期（见参考文档）。
9. **按真实覆盖情况定稿口径**：如实说明 PPT 覆盖多少讲、口播稿覆盖多少讲，不为了「看起来完整」用低质量识别文本铺满全篇。
10. **归档与沉淀**：交付到工作区并向资料库归档；把本次方法链沉淀为技能。

## Workflow

工作目录记作 `<WORK>`（建议 `<项目>/work_tmp/`），所有中间产物放这里；成品 Word 放项目根目录。

### 阶段 0：环境准备

```bash
# 本机 macOS：所需的 python 包 + yt-dlp + swiftc
PY=~/.workbuddy/binaries/python/envs/default/bin/python
$PY -m pip install -q imageio-ffmpeg python-docx pillow
# yt-dlp 一般在 ~/.workbuddy/binaries/python/envs/default/bin/yt-dlp
# ffmpeg 用 imageio_ffmpeg.get_ffmpeg_exe() 获取，系统通常无 ffmpeg 命令
# 编译本地 OCR 工具（一次性）
cd <skill>/scripts && swiftc -O ocr_line.swift -o ocr_line
```

把 `assets/config.template.py` 复制为 `<WORK>/config.py`，填 `BASE / BVID / COURSE_TITLE / UPLOADER / OUT_NAME / NOISE_*`；脚本均从 `<WORK>` 导入 `config`。

### 阶段 1：解析分 P 清单

```bash
$PY scripts/fetch_pages.py <BVID> <WORK>/pages.json
```

产出 `pages.json`（`p/cid/duration/part`）。脚本带浏览器 UA + Referer，失败时用 WebFetch 访问同一 API 端点兜底。

### 阶段 2：批量下载

```bash
$PY scripts/download_all.py <WORK>          # 串行，断点跳过 + 3 次重试
```

`-f 30064+30280 --merge-output-format mp4`（720P 视频 + 音频）。逐集命名 `videos/p%02d.mp4`。**串行下载，不要并发**，避免触发 B 站风控。

### 阶段 3：编译 OCR 工具 + 样本验证

```bash
cd <WORK> && swiftc -O <skill>/scripts/ocr_line.swift -o ocr_line
# 用第 1 集或用户给的分 P 抽 3~5 帧样本，./ocr_line 测准确率
```

确认输出形如 `0.0412|0.8300|0.0500|文字内容`（字高|纵坐标|横坐标|文本），中文识别正确。

### 阶段 4：全量提取 PPT 内容（主力，可断点续传）

```bash
$PY scripts/run_ppt_ocr.py <WORK> 1 95       # 拆成 ≤10 讲的小批更稳妥
```

每讲产出 `frames/pXX/ppt/` 帧与 `ppt_ocr.txt` 缓存，结构化结果写 `data/pXX.json` 的 `slides` 字段。已缓存的讲次重跑会自动跳过 OCR，只重建结构化数据。**务必先跑完这一步并生成保底 Word。**

### 阶段 5（可选）：补口播逐字稿

```bash
$PY scripts/run_sub_ocr.py <WORK> 1 10       # 同样小批量
```

结果写 `data/pXX.json` 的 `transcript` 字段。若时间/质量不划算，可只补前若干讲并在文档说明里如实标注。

### 阶段 6：生成带导航大纲的 Word

```bash
$PY scripts/build_word.py <WORK> [起始P 结束P] [输出.docx]
```

大纲层级：`标题 1` = 每个分 P（含课程总览表 + 每讲原视频超链接）；`标题 2` = 「一、PPT 内容」/「二、讲解文稿」；`标题 3` = PPT 每 8 页一段 / 文稿每 5 分钟一段。导航窗格可按讲折叠展开、快速跳转。

### 阶段 7：校验与交付

```bash
$PY -c "
import docx, zipfile
z=zipfile.ZipFile('<输出.docx>'); print('zip bad:', z.testzip())
d=docx.Document('<输出.docx>')
hs=[(p.style.name,p.text) for p in d.paragraphs if 'Heading' in p.style.name]
print('H1/H2/H3:', *[sum(1 for s,_ in hs if s=='Heading %d'%i) for i in (1,2,3)])
"
```

确认 zip 无损、H1 数 = 分 P 数 + 1、「PPT 内容」节数 = 分 P 数。然后 `present_files` 展示；如需归档用 LibraryUpload 上传资料库。

## Scripts

| 脚本 | 作用 |
|---|---|
| `scripts/fetch_pages.py` | B 站 `x/web-interface/view` 拉分 P 清单 → `pages.json` |
| `scripts/download_all.py` | yt-dlp 串行批量下载，断点跳过 + 重试 |
| `scripts/ocr_line.swift` | macOS Vision accurate OCR，输出 `height\|y\|x\|text` |
| `scripts/pipeline.py` | 公共核心：抽帧、多进程并行 OCR、PPT 页去重、噪声清洗、文稿去重 |
| `scripts/run_ppt_ocr.py` | 全量 PPT 文字提取（主力，不依赖字幕/登录态） |
| `scripts/run_sub_ocr.py` | 可选：底部字幕带提取口播逐字稿 |
| `scripts/build_word.py` | 汇总 `data/pXX.json` → 带三级导航大纲 Word（自包含，无外部依赖） |

## References

- `references/decision-log.md`：**一步一步的思考过程全文**（本次实战从探测到定稿的完整决策链与每个岔路口的取舍理由）。
- `references/env-pitfalls.md`：本机环境、沙箱凭证、OCR 参数、删除保护等实测坑与对策。
- `references/tuning-guide.md`：裁剪区域、字高阈值、去重阈值、抽帧间隔的调参方法与验证手段。

## Assets

- `assets/config.template.py`：工作目录配置模板（复制为 `<WORK>/config.py` 后填写）。
