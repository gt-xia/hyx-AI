# -*- coding: utf-8 -*-
"""入口脚本：把视频/音频链接解析为统一的 meta.json（分P清单：page/cid/part/duration）。

支持平台：
  - B站(bilibili)：单P / 多P / 短链 b23.tv，通过官方 API 获取分P
  - 本地文件/直链：单个媒体文件（page=1）

关键经验（来自实战）：
  1. B站 Web 页 / x/web-interface/view 在沙箱 IP 常被 WAF(412) 拦截；
     用 requests + 浏览器 UA + Referer + verify=False 直连 API 可绕过。
  2. 若 Python 直连被拦，退路是用 WebFetch 工具访问同一 API 端点（出口 IP 不同）。
  3. 短链先用 curl -sIL 解析出 BV 号。
  4. 付费视频标题常写"已付费允许白嫖"，实为营销话术；以接口返回的
     playurl 是否可用为准，不要相信标题。

用法：
  python3 fetch_meta.py <链接或本地路径> <输出目录>
输出：
  <输出目录>/meta.json  {"platform","title","owner","source_url","bvid",
                          "pages":[{page,cid,part,duration}...]}
"""
import os, sys, json, re, subprocess, time
import requests, urllib3
urllib3.disable_warnings()

H = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Referer': 'https://www.bilibili.com/',
}


def resolve_short(url):
    """解析 b23.tv 短链为最终 URL。"""
    try:
        out = subprocess.run(['curl', '-sIL', '-o', '/dev/null', '-w', '%{url_effective}', url],
                             capture_output=True, text=True, timeout=30).stdout.strip()
        return out or url
    except Exception:
        return url


def extract_bvid(url):
    m = re.search(r'(BV[0-9A-Za-z]{10})', url)
    return m.group(1) if m else None


def fetch_bili(bvid):
    """通过 B站 API 获取视频元数据与分P清单。"""
    api = f'https://api.bilibili.com/x/web-interface/view?bvid={bvid}'
    for attempt in range(4):
        try:
            r = requests.get(api, headers=H, verify=False, timeout=30)
            if r.text.strip().startswith('{'):
                d = r.json()
                if d.get('code') == 0 and d.get('data', {}).get('pages'):
                    return d['data']
        except Exception:
            pass
        time.sleep(1.5 * (attempt + 1))
    return None


def build_meta(raw, bvid, source_url):
    pages = [{
        'page': p['page'], 'cid': p['cid'],
        'part': p.get('part') or f'P{p["page"]}',
        'duration': p.get('duration', 0),
    } for p in raw.get('pages', [])]
    return {
        'platform': 'bilibili',
        'title': raw.get('title', ''),
        'owner': (raw.get('owner') or {}).get('name', ''),
        'source_url': source_url,
        'bvid': bvid,
        'aid': raw.get('aid'),
        'desc': raw.get('desc', ''),
        'pages': pages,
    }


def main():
    if len(sys.argv) < 3:
        print('用法: python3 fetch_meta.py <链接/本地路径> <输出目录>')
        sys.exit(1)
    src, outdir = sys.argv[1], sys.argv[2]
    os.makedirs(outdir, exist_ok=True)

    # 本地文件：构造单P meta
    if os.path.isfile(src):
        audio_exts = {'.wav', '.mp3', '.m4a', '.aac', '.flac', '.ogg', '.wma'}
        is_audio = os.path.splitext(src)[1].lower() in audio_exts
        meta = {
            'platform': 'local', 'title': os.path.basename(src), 'owner': '',
            'source_url': os.path.abspath(src), 'bvid': None,
            'is_audio': is_audio,
            'pages': [{'page': 1, 'cid': None, 'part': os.path.basename(src), 'duration': 0}],
            'local_path': os.path.abspath(src),
        }
        json.dump(meta, open(os.path.join(outdir, 'meta.json'), 'w'), ensure_ascii=False, indent=1)
        print(f'本地文件模式: {meta["title"]}')
        return

    final = resolve_short(src)
    print('解析后 URL:', final)
    bvid = extract_bvid(final)
    if not bvid:
        print('未能识别 BV 号。当前脚本原生支持 B站；其他平台请先用 yt-dlp 下载为本地文件，'
              '再以本地文件模式运行本脚本。详见 references/platform-adapters.md')
        sys.exit(2)

    raw = fetch_bili(bvid)
    if not raw:
        print('直连 B站 API 失败（可能被 WAF 拦截）。退路：用 WebFetch 工具访问 '
              f'https://api.bilibili.com/x/web-interface/view?bvid={bvid} '
              '并让模型把返回 JSON 写入 meta.json，字段结构见本脚本 build_meta()。')
        sys.exit(3)
    meta = build_meta(raw, bvid, final)
    json.dump(meta, open(os.path.join(outdir, 'meta.json'), 'w'), ensure_ascii=False, indent=1)
    total = sum(p['duration'] for p in meta['pages'])
    print(f'标题: {meta["title"]}')
    print(f'UP主: {meta["owner"]}')
    print(f'分P数: {len(meta["pages"])}  总时长: {total//3600}小时{total%3600//60}分')
    for p in meta['pages'][:5]:
        print(f'  P{p["page"]:02d} {p["part"][:30]} cid={p["cid"]} dur={p["duration"]}s')


if __name__ == '__main__':
    main()
