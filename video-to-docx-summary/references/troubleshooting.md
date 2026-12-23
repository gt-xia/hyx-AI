# 全流程踩坑速查表

按实战出现顺序记录，遇到问题时对照排查。

## 1. B站 API 被拦截（412 / 风控页）

**现象**：`x/web-interface/view` 返回 HTML 风控页而非 JSON；Playwright 打开网页也是 412。
**解决**：
- requests + 浏览器 UA + `Referer: https://www.bilibili.com/` + `verify=False`。
- 仍失败则用 WebFetch 工具访问同一 API 端点（出口 IP 不同），让模型返回 JSON 写入 meta.json。
- 注意：playurl 接口有时比 view 接口宽松，可被单独访问。

## 2. SSL 证书错误（yt-dlp / requests）

**现象**：`SSL: CERTIFICATE_VERIFY_FAILED`。
**解决**：yt-dlp 加 `nocheckcertificate: True`；requests 用 `verify=False` 并 `urllib3.disable_warnings()`。

## 3. ffmpeg 直连 CDN 403

**现象**：ffmpeg 直接拉 B站 CDN URL 返回 403，但 requests 下载成功。
**解决**：先用 requests 带 headers 下载视频到本地，再 `ffmpeg -i 本地文件 -vn -ar 16000 -ac 1 -c:a pcm_s16le out.wav`。

## 4. 转写速度慢 / 单进程瓶颈

**现象**：16 小时音频单进程 small 模型约需 2.5 小时。
**解决**：开 CPU核数-1 个 worker 并行分片（取模分配），单 worker cpu_threads=2，总吞吐约 14-16x 实时，压缩到 40 分钟左右。下载与转写可流水线并行（worker 等待音频就绪）。

## 5. 监督器误判导致反复重启

**现象**：写了自愈监督脚本，但 worker 已完成却因判定逻辑问题被反复重启，反而干扰剩余任务。
**解决**：优先依赖各脚本自身的断点续传，监督逻辑要简单可靠；发现误判立即停掉监督器，手动补转缺失集（运行 transcribe.py 会跳过已完成）。避免复杂的自动重启逻辑。

## 6. 清洗后文本变 0 字

**现象**：某集清洗后空了。
**根因**：营销过滤用了"整句删除"，而该集几乎每句都命中关键词（含"直播间""课程"等），被删光。
**解决**：改为只删具体营销**短语片段**（正则匹配片段并替换为空），保留技术句子。清洗后统计字数，<60 字的集告警复查。

## 7. 术语纠正误伤

**现象**：把单字"力"→"用例"导致"能力/压力"被改坏；"结构"→"接口"误伤正常词。
**解决**：术语词表只用**明确的多字同音误识**，长词优先排序；绝不用单字短词做全局替换。

## 8. python-docx 配图失败（UnrecognizedImageError）

**现象**：`add_picture()` 对某些 JPEG 抛异常，文档里没有图片。
**解决**：用 Pillow 把选中帧统一转成 PNG 再嵌入。抽帧脚本已内置该转换。

## 9. 生成文档后第 2 页空白

**现象**：封面后多出一页空白页。
**根因**：封面用了 14 个空段落撑高度，内容溢出到第 2 页，分页符又把导读推到第 3 页。
**解决**：封面空段落减到 2-5 个，内容量控制在 1 页内；build_docx.py 已固化精简封面。

## 10. 目录页不需要

**现象**：用户只要大纲视图（多级标题），不要单独目录页。
**解决**：不插入 TOC 域和"目录"页；用 Heading 1/2/3 样式，Word 导航窗格天然提供大纲视图。build_docx.py 已固化。

## 11. 空白页难发现

**现象**：肉眼或结构分析都不易发现空白页。
**解决**：用 verify_docx.py 把 Word 渲染成 PDF，逐页统计文字量，<20 字且无图的页判定为空白页。需要 libreoffice-writer + pymupdf。

## 12. 繁体字混入

**现象**：转写稿混有繁体字（模型识别波动）。
**解决**：opencc `t2s` 转简体；清洗脚本已内置。

## 13. 知识库更新节点失效

**现象**：LibraryUpload 传旧 file_id 报 "node not found or deleted"。
**解决**：不传 file_id 重新上传（会生成新节点），或先查询当前有效节点 id。
