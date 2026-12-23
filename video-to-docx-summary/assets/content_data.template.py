# -*- coding: utf-8 -*-
"""内容数据模板：复制到工作目录为 content_data.py，由 AI 阅读清洗文本后填写。

BOOK 结构：
  title/subtitle/source : 封面信息
  intro.headline/points  : 导读
  roadmap                : 课程知识地图（列表）
  parts                  : 板块列表，每个板块含 title/intro/chapters
    chapters             : 每章含 title/pages/img/points
      pages              : 对应集数（int 列表），用于标注"对应课程"和覆盖率校验
      img                : selected_png/pNN.png 的路径，None 表示不配图
      points             : 人工/AI 提炼的核心要点（2-6 条），过滤掉营销与口水话

APPENDIX：全部集数索引，来自 meta.json 的 pages。
"""
import os, json

BASE = os.path.dirname(os.path.abspath(__file__))
META = json.load(open(os.path.join(BASE, 'meta.json')))

def img(pg):
    p = os.path.join(BASE, 'selected_png', f'p{pg:02d}.png')
    return p if os.path.exists(p) else None

BOOK = {
    "title": "（课程名称）· 知识大纲",
    "subtitle": "（一句话定位）",
    "source": "（来源平台/UP主/集数/时长）",
    "intro": {
        "headline": "这份文档整理了什么",
        "points": [
            "（说明课程主线与覆盖内容）",
            "（说明已过滤营销与冗余）",
            "（说明大纲结构与配图方式）",
        ],
    },
    "roadmap": [
        "板块一 · （主题）",
        "板块二 · （主题）",
    ],
    "parts": [
        {
            "title": "板块一　（主题）",
            "intro": "（板块导语）",
            "chapters": [
                {
                    "title": "1.1　（章节标题，自动生成风格）",
                    "pages": [1, 2, 3],
                    "img": img(2),
                    "points": [
                        "（核心要点 1，写成可落地的技术观点）",
                        "（核心要点 2）",
                    ],
                },
            ],
        },
    ],
}

# 覆盖率自检：确保所有集数都被纳入章节
assigned = set()
for part in BOOK["parts"]:
    for ch in part["chapters"]:
        assigned.update(ch["pages"])
ALL = set(p["page"] for p in META["pages"])
MISSING = sorted(ALL - assigned)
print("已覆盖:", len(assigned & ALL), "/", len(ALL), "缺失:", MISSING)

APPENDIX = [
    {"page": p["page"], "part": p["part"], "duration": p["duration"]}
    for p in META["pages"]
]
