# 环境与沙箱踩坑速查（实测）

## 本机环境（macOS，8GB Intel i5）

| 坑 | 对策 |
|---|---|
| 系统无 `ffmpeg` / `yt-dlp` 命令 | 都在 `~/.workbuddy/binaries/python/envs/default/bin/`；ffmpeg 用 `imageio_ffmpeg.get_ffmpeg_exe()` 拿路径 |
| huggingface.co 直连 502 | 若走 whisper 需 `HF_ENDPOINT=https://hf-mirror.com` 且 `HF_HUB_DISABLE_XET=1` |
| whisper small int8 约 1x 实时，多进程并行因 swap 风暴慢 5 倍 | 必须串行；这也是本技能改用本地 Vision OCR 的主因 |
| `VNRecognizeTextRequest` 多进程争抢 | 3 个 worker 是吞吐与负载平衡点；超过 4 个会让 load 飙高、相互拖慢 |
| Swift 编译 `ocr_line.swift` | `swiftc -O ocr_line.swift -o ocr_line`，一次编译长期复用 |
| python-docx 加底纹/边框必须按 OOXML schema 顺序插 `w:pBdr`/`w:shd` | 否则 Word 报「文件损坏」；用 `insert_element_before` 按 `_SEQ` 顺序插入（见 `build_word.py` 的 `_insert_ordered`） |
| 某些 JPEG 用 python-docx `add_picture` 报 `UnrecognizedImageError` | 转 PNG 再插入（本技能默认输出文字，不插截图；如需配图注意此项） |
| 个别分 P 分辨率非 1280（如 p58 为 860x720） | 所有 `crop` 宽度写 `'min(iw,1280)'`，不要硬编码 1280 |

## B 站数据与接口

| 坑 | 对策 |
|---|---|
| 匿名拿不到官方字幕 | `x/player/v2` 的 `subtitle.subtitles=[]`、`yt-dlp --list-subs` 无 subs → 不要反复试浏览器 cookie（Chrome 报 `find-generic-password failed / cannot decrypt v10`，Safari 报 `Operation not permitted`），直接请用户给 `SESSDATA` 或走本地 OCR |
| 本机浏览器 cookie 读取受限 | 需要字幕时直接请用户提供 `SESSDATA` 最省事 |
| 标题宣称集数 ≠ 真实分 P 数 | 以 `x/web-interface/view` 返回的 `pages` 为准 |
| 下载并发触发风控 | yt-dlp 串行下载 + 断点跳过 + 3 次重试；`-f 30064+30280 --merge-output-format mp4` |
| B 站网页/API 偶发 WAF(412) | 带浏览器 UA + Referer；仍失败时用 WebFetch 访问同一 API 端点（出口 IP 不同）兜底 |

## 沙箱与任务调度

| 坑 | 对策 |
|---|---|
| **单个后台任务跑约 3 小时会失败**：`execution capability 已过期` | 不是脚本问题。把全量拆成 ≤10 讲的小批次串行执行，每批独立命令 |
| 后台任务失败后残留 OCR 子进程争抢 CPU，load 飙到 40+ | 先 `pkill -f ocr_line`、`pkill -f run_ppt_ocr` 清理干净，确认 `uptime` 回落再续跑 |
| 批量删 >50 个帧文件触发 safe-delete 确认 | 需要重抽帧时换新目录名（如 `sub`→`sub2`→`sub3`），避免 `os.remove` 批量删 |
| 中断后重跑 | 所有阶段都做文件存在性缓存（`ppt_ocr.txt` / `data/pXX.json`），重跑自动跳过已完成讲次，只补缺失 |

## OCR 识别与清洗

| 坑 | 对策 |
|---|---|
| PPT 主区按字高过滤会整页误杀 | 部分讲义标题字号大到高度 0.10+；**PPT 主区不含底部烧录字幕，不做字高过滤**，只做噪声词表清洗 |
| 烧录字幕与 PPT 底行/页脚粘连 | 统一裁底部 170px + `字高>=0.22 且 y<0.52` 双条件筛大字；白字二值化可去粘连但不提速 |
| 不同分 P 字幕 y 位置不一致 | 不要用固定的 60px 窄条；用统一 170px 底部带 + 坐标条件兼容 |
| 差分/二值化等提速手段收益有限 | 白字掩膜差分仅省约 10% 帧，不值得牺牲鲁棒性；优先保证覆盖率与准确性 |
| 固定水印、页码、UP 主名、进度百分比混入 | 维护 `NOISE_EXACT` 精确集 + `NOISE_RE` 正则 + `WATERMARK_RE` / `FOOTER_RE`，在 OCR 后与成文前两次清洗 |

## 已验证的中间产物与工具保留原则

- 全过程产物放 `<项目>/work_tmp/`，**工具脚本、OCR 可执行文件、分 P 清单、data/*.json、缓存帧都要保留**，便于后续补口播稿后直接重生成 Word。
- 任务完成后只清理无用临时测试目录，不删 `videos/`、`data/`、`frames/` 与脚本。
