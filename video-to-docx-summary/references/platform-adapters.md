# 平台适配指南

不同平台获取视频/音频内容的策略。核心原则：**拿到媒体文件或分P清单后，后续流程完全统一**。

## B站（bilibili）

最完整的支持，脚本原生适配。

### 链接类型
- 短链 `https://b23.tv/XXXX` → 用 `curl -sIL -o /dev/null -w '%{url_effective}'` 解析出 BV 号。
- 长链 `https://www.bilibili.com/video/BVxxxx` → 正则直接提取 `BV[0-9A-Za-z]{10}`。

### 元数据获取
`x/web-interface/view?bvid=` 返回分P清单（pages: page/cid/part/duration）。

**WAF(412) 绕过优先级**：
1. requests + 浏览器 UA + `Referer: https://www.bilibili.com/` + `verify=False` 直连（多数情况可过）。
2. 若失败：改用 WebFetch 工具访问同一 API（出口 IP 不同），让模型原样返回 JSON 字段并写入 meta.json。
3. Playwright 渲染网页通常也会被 412 拦，不作为首选。
4. yt-dlp 可用于下载，但在沙箱可能遇到 SSL 证书问题（加 `nocheckcertificate`）与风控。

### 播放地址与下载
`x/player/playurl?bvid=&cid=&qn=16&fnval=0` 返回 `data.durl[0].url`（含 backup_url 备用）。
- 用 requests 带 headers 下载视频到本地；ffmpeg 直连 CDN 会 403。
- 检查 `is_preview` 和 `timelength`：试看片段时长远小于总时长，说明付费视频只放试看，此时不要伪装成完整内容，应提示用户。
- 观察：不少"付费课程"实际所有分P都能拿到完整流，标题"允许白嫖"是引流话术；一切以接口为准。

### 字幕
`x/player/v2?bvid=&cid=` 的 `data.subtitle.subtitles`。个人上传视频常无字幕轨（`need_login_subtitle: true`, `subtitles: []`），此时必须走本地语音转写。

## 小红书

无稳定公开 API，用 yt-dlp 下载：
```bash
yt-dlp -f "best[ext=mp4]/best" -o "video.%(ext)s" "<笔记链接>"
```
下载后走本地文件模式：`python3 fetch_meta.py <本地mp4> <工作目录>`。
图文笔记（图片+文字）不走语音转写，直接提取图片正文即可。

## YouTube

yt-dlp 支持完善：
```bash
yt-dlp -f "bestaudio/best" -o "audio.%(ext)s" "<视频链接>"
```
有字幕时优先下载字幕（`--write-subs --sub-langs zh.*,en.*`）跳过转写；无字幕再转写。下载后走本地文件模式。

## 本地文件

任意本地视频/音频（mp4/mp3/m4a/wav...）直接：
```bash
python3 scripts/fetch_meta.py <本地路径> <工作目录>
```
会生成 page=1 的单P meta。后续 download_media.py 会复制文件并提取 16k WAV。

## 多集/合集

- B站多P：一个 BV 下多个 page，脚本已自动处理。
- B站合集（多个 BV）：逐个 BV 运行 fetch_meta.py，把 pages 合并到同一 meta.json，cid 保留各自来源。
- 其他平台合集：用 `yt-dlp --flat-playlist --dump-json` 拿到条目列表，逐个下载后合并。
