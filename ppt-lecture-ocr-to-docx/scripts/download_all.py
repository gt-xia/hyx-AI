# -*- coding: utf-8 -*-
"""串行批量下载全部分 P（断点跳过 + 3 次重试）。

用法: python download_all.py <WORK>
"""
import os, sys, subprocess, time
import imageio_ffmpeg
import pipeline as P


def ok(path):
    return os.path.exists(path) and os.path.getsize(path) > 200000


def main(work):
    P.init(work)
    os.makedirs(P.VD, exist_ok=True)
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    ydl = getattr(P.C, "YDL", os.path.expanduser(
        "~/.workbuddy/binaries/python/envs/default/bin/yt-dlp"))
    fmt = getattr(P.C, "VIDEO_FORMAT", "30064+30280")
    pages = P.load_pages(work)
    for pg in pages:
        p = pg["p"]
        out = os.path.join(P.VD, "p%02d.mp4" % p)
        if ok(out):
            print("[skip] p%02d" % p, flush=True)
            continue
        url = "https://www.bilibili.com/video/%s?p=%d" % (P.C.BVID, p)
        for attempt in range(3):
            cmd = [ydl, "-f", fmt, "--merge-output-format", "mp4",
                   "--ffmpeg-location", ff, "--no-warnings", "--no-part",
                   "-o", out, url]
            r = subprocess.run(cmd, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True)
            if ok(out):
                print("[ok] p%02d %d bytes (try %d)" %
                      (p, os.path.getsize(out), attempt + 1), flush=True)
                break
            print("[fail] p%02d try %d: %s" %
                  (p, attempt + 1, r.stdout[-400:]), flush=True)
            time.sleep(2)
        else:
            print("[GIVEUP] p%02d" % p, flush=True)
    print("[DONE]", sum(1 for pg in pages if ok(os.path.join(P.VD, "p%02d.mp4" % pg["p"]))),
          "/", len(pages), flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
