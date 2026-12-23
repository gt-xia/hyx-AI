# -*- coding: utf-8 -*-
"""可选：提取口播逐字稿（底部烧录字幕 → OCR → 分离大字 → 去重拼接）。

用法: python run_sub_ocr.py <WORK> <起始P> <结束P>
注意：不同视频字幕纵向位置/清晰度不一致，质量不达标时宁可不收录。
"""
import os, sys, glob, re, time
import imageio_ffmpeg
import pipeline as P

SUB_STEP = 5.0
SUB_DIR = "sub3"   # 重抽时换目录名，避免批量删帧触发安全删除确认


def run(p):
    t0 = time.time()
    mp4 = os.path.join(P.VD, "p%02d.mp4" % p)
    if not os.path.exists(mp4):
        print("[NOFILE] p%02d" % p, flush=True)
        return
    pdir = os.path.join(P.FD, "p%02d" % p)
    sd = os.path.join(pdir, SUB_DIR)
    os.makedirs(sd, exist_ok=True)
    cache = os.path.join(pdir, SUB_DIR + "_ocr.txt")
    sfiles = sorted(glob.glob(os.path.join(sd, "s_*.jpg")))
    if not sfiles:
        ff = imageio_ffmpeg.get_ffmpeg_exe()
        cmd = [ff, "-y", "-i", mp4, "-vf",
               "fps=1/%s,crop='min(iw,1280)':170:0:550" % SUB_STEP,
               "-q:v", "4", os.path.join(sd, "s_%04d.jpg"), "-loglevel", "error"]
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if r.returncode != 0:
            print("[EXTRACT FAIL] p%02d %s" % (p, r.stderr[-200:]), flush=True)
            return
        sfiles = sorted(glob.glob(os.path.join(sd, "s_*.jpg")))
    if not os.path.exists(cache) or os.path.getsize(cache) == 0:
        raw = P.ocr_files(sfiles)
        P.dump_ocr(sfiles, raw, cache)
    blocks = P.load_ocr(cache)
    # 底部 170px：烧录字幕字高 >=0.22 且靠下(y<0.52)；PPT 正文小字 y 更高、页码字高<0.12
    entries = []
    for idx, f in enumerate(sfiles):
        t = idx * SUB_STEP + SUB_STEP / 2
        big = [ln for ln in blocks.get(f, []) if ln[0] >= 0.22 and ln[1] < 0.52]
        if not big:
            continue
        big.sort(key=lambda x: -x[1])
        txt = re.sub(r"\s+", "", "".join(x[3].strip() for x in big))
        txt = re.sub(r"^[….,，、\-—]+", "", txt)
        if len(txt) >= 2:
            entries.append((t, txt))
    tr = P.dedup_entries(entries)
    P.save_data(p, transcript=tr, sub_frames=len(sfiles))
    print("[sub] p%02d frames=%d lines=%d %.1fs" %
          (p, len(sfiles), len(tr), time.time() - t0), flush=True)


def main(work, a, b):
    P.init(work)
    for pg in P.load_pages(work):
        if a <= pg["p"] <= b:
            run(pg["p"])


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]))
