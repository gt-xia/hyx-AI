# -*- coding: utf-8 -*-
"""用 B 站公开接口拉取分 P 清单 → pages.json。

用法: python fetch_pages.py <BVID> <pages.json>
失败时（WAF 412 等）改用 WebFetch 访问同一 API 端点兜底：
  https://api.bilibili.com/x/web-interface/view?bvid=<BVID>
"""
import sys, json, urllib.request

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"


def fetch(bvid):
    url = "https://api.bilibili.com/x/web-interface/view?bvid=" + bvid
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Referer": "https://www.bilibili.com/video/%s" % bvid,
    })
    r = json.load(urllib.request.urlopen(req, timeout=30))
    if r.get("code") != 0:
        raise RuntimeError("API code=%s msg=%s" % (r.get("code"), r.get("message")))
    data = r["data"]
    pages = [{"p": p["page"], "cid": p["cid"], "duration": p["duration"],
              "part": p["part"]} for p in data.get("pages", [])]
    return data.get("title", ""), data.get("owner", {}).get("name", ""), pages


if __name__ == "__main__":
    bvid = sys.argv[1]
    out = sys.argv[2]
    title, owner, pages = fetch(bvid)
    json.dump(pages, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("title:", title, "| uploader:", owner)
    print("pages:", len(pages), "| total_min:", round(sum(p["duration"] for p in pages) / 60, 1))
    print("saved:", out)
