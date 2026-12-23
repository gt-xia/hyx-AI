# -*- coding: utf-8 -*-
"""全量提取各分 P 的 PPT 文字内容（不依赖字幕/登录态），写入 data/pXX.json。

用法: python run_ppt_ocr.py <WORK> [起始P] [结束P]
建议拆成 ≤10 讲的小批次串行执行，避免单个后台任务过长导致凭证过期。
"""
import os, sys, glob, subprocess, time
import imageio_ffmpeg
import pipeline as P


def run(p):
    t0 = time.time()
    mp4 = os.path.join(P.VD, "p%02d.mp4" % p)
    if not os.path.exists(mp4):
        print("[NOFILE] p%02d" % p, flush=True)
        return
    pd = os.path.join(P.FD, "p%02d" % p, "ppt")
    os.makedirs(pd, exist_ok=True)
    pfiles = sorted(glob.glob(os.path.join(pd, "*.jpg")))
    cache = os.path.join(P.FD, "p%02d" % p, "ppt_ocr.txt")
    if not pfiles or not os.path.exists(cache):
        if not pfiles:
            ff = imageio_ffmpeg.get_ffmpeg_exe()
            cmd = [ff, "-y", "-i", mp4, "-vf",
                   "fps=1/%s,crop='min(iw,1280)':550:0:0" % P.PPT_STEP,
                   "-q:v", "4", os.path.join(pd, "s_%04d.jpg"), "-loglevel", "error"]
            r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            if r.returncode != 0:
                print("[EXTRACT FAIL] p%02d %s" % (p, r.stderr[-200:]), flush=True)
                return
            pfiles = sorted(glob.glob(os.path.join(pd, "*.jpg")))
        raw = P.ocr_files(pfiles)
        P.dump_ocr(pfiles, raw, cache)
    blocks = P.load_ocr(cache)
    slides = P.build_slides([(f, blocks.get(f, [])) for f in pfiles])
    P.save_data(p, slides=slides, ppt_frames=len(pfiles))
    print("[ppt] p%02d frames=%d slides=%d %.1fs" %
          (p, len(pfiles), len(slides), time.time() - t0), flush=True)


def main(work, a=1, b=None):
    P.init(work)
    pages = P.load_pages(work)
    b = b or len(pages)
    for pg in pages:
        if a <= pg["p"] <= b:
            run(pg["p"])


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 1,
         int(sys.argv[3]) if len(sys.argv) > 3 else None)
