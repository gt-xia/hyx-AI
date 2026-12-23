# -*- coding: utf-8 -*-
"""工作目录配置模板：复制为 <WORK>/config.py 后按实际课程填写。"""
import os

# 工作目录（所有 videos/ frames/ data/ pages.json / ocr_line 都放这里）
BASE = "/absolute/path/to/work_tmp"

# B 站视频 BV 号与课程信息
BVID = "BV1p2kpzbErT"
COURSE_TITLE = "Agent 实战 94 讲 · 文稿与 PPT 内容整理"
UPLOADER = "AI大模型全栈开发"
COURSE_SUBTITLE = "95 个分P（课前先导 + 94 讲正课）｜ 总时长约 29 小时"
OUT_NAME = "Agent实战94讲_文稿与PPT内容.docx"   # 成品文件名，放在 BASE 的上一级

# yt-dlp 路径（本机环境）
YDL = os.path.expanduser("~/.workbuddy/binaries/python/envs/default/bin/yt-dlp")
VIDEO_FORMAT = "30064+30280"   # 720P 视频 + 音频

# 抽帧与并行参数
PPT_STEP = 16.0   # PPT 主区抽帧间隔（秒）
SUB_STEP = 5.0    # 口播字幕带抽帧间隔（秒）
NWORK = 3         # 并行 OCR 进程数（3 为本机吞吐/负载平衡点）

# 固定水印 / UI 噪声（按实际课程补充）
NOISE_EXACT = {
    "智泊AI", "AI大模型全栈开发", "ZHIPO AI", "ZHIPG", "bilibili",
    "AGENT", "CHAPTER", "LESSON",
}
NOISE_RE_PATTERN = (
    r"^(智泊|ZHIP|AI大模型全栈|\d{1,2}\s*/\s*\d{1,2}$|"
    r"[〇○①-⑩0-9]{1,3}$|已用\s*\d+%?|"
    r"AGENT\s*开发系列|LESSON\s*\d+|CHAPTER.*|"
    r"[-—=_·•、,.:：\s]+)$"
)
WATERMARK_RE_PATTERN = (
    r"(智泊AI|ZHIP[AOG]|AI大模型全栈开发|@南哥AGI研习社|bilibili)"
)
# 成文阶段二次清洗的固定页脚（如烧录字幕粘连的讲师口头禅）
FOOTER_RE_PATTERN = r""
