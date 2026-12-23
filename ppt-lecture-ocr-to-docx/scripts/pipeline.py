# -*- coding: utf-8 -*-
"""公共核心：抽帧、多进程并行 OCR、PPT 页去重、噪声清洗、字幕去重。

所有脚本先调用 init(work) 加载 <WORK>/config.py，再使用本模块的函数。
"""
import os, sys, json, re, glob, subprocess, difflib, time
from concurrent.futures import ThreadPoolExecutor
import imageio_ffmpeg

C = None          # <WORK>/config.py 模块
BASE = VD = FD = DD = OCR = FF = None
NWORK = 3
PPT_STEP = 16.0
SUB_STEP = 5.0
NOISE_EXACT = set()
NOISE_RE = None


def init(work):
    """加载工作目录配置与全局路径。"""
    global C, BASE, VD, FD, DD, OCR, FF, NWORK, PPT_STEP, SUB_STEP, NOISE_EXACT, NOISE_RE
    work = os.path.abspath(work)
    if work not in sys.path:
        sys.path.insert(0, work)
    import config as C
    BASE = getattr(C, "BASE", "")
    if not BASE or BASE.startswith("/absolute/path/to/"):
        BASE = work   # 配置未填 BASE 时自动以传入工作目录为准
    VD = os.path.join(BASE, "videos")
    FD = os.path.join(BASE, "frames")
    DD = os.path.join(BASE, "data")
    OCR = os.path.join(BASE, "ocr_line")   # 已从技能 scripts/ocr_line.swift 编译到工作目录
    FF = imageio_ffmpeg.get_ffmpeg_exe()
    NWORK = getattr(C, "NWORK", 3)
    PPT_STEP = getattr(C, "PPT_STEP", 16.0)
    SUB_STEP = getattr(C, "SUB_STEP", 5.0)
    NOISE_EXACT = set(getattr(C, "NOISE_EXACT", []))
    NOISE_RE = re.compile(getattr(C, "NOISE_RE_PATTERN", r"(?!x)x"), re.I)
    return C


def load_pages(work=None):
    return json.load(open(os.path.join(BASE, "pages.json"), encoding="utf-8"))


def mmss(t):
    return "%02d:%02d" % (int(t) // 60, int(t) % 60)


def norm(s):
    return re.sub(r"[^0-9a-z\u4e00-\u9fa5]", "", s.lower())


def clean_ppt_line(s):
    s = s.strip()
    if not s or len(s) < 2:
        return ""
    if s in NOISE_EXACT or NOISE_RE.match(s):
        return ""
    return re.sub(r"^[〇○●•·▪▸➤\-\s]+", "", s).strip()


def extract_frames(p, sub_step=None, ppt_step=None):
    """一次解码分两路抽帧：字幕带 + PPT 主区。"""
    sub_step = sub_step or SUB_STEP
    ppt_step = ppt_step or PPT_STEP
    mp4 = os.path.join(VD, "p%02d.mp4" % p)
    if not os.path.exists(mp4):
        return False
    sd = os.path.join(FD, "p%02d" % p, "sub")
    pd = os.path.join(FD, "p%02d" % p, "ppt")
    os.makedirs(sd, exist_ok=True)
    os.makedirs(pd, exist_ok=True)
    if glob.glob(os.path.join(sd, "*.jpg")) or glob.glob(os.path.join(pd, "*.jpg")):
        return True
    fc = ("[0:v]split=2[a][b];"
          "[a]fps=1/%s,crop='min(iw,1280)':170:0:550[sub];"
          "[b]fps=1/%s,crop='min(iw,1280)':550:0:0[ppt]" % (sub_step, ppt_step))
    cmd = [FF, "-y", "-i", mp4, "-filter_complex", fc,
           "-map", "[sub]", "-q:v", "4", os.path.join(sd, "s_%04d.jpg"),
           "-map", "[ppt]", "-q:v", "4", os.path.join(pd, "s_%04d.jpg"),
           "-loglevel", "error"]
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if r.returncode != 0:
        print("[extract FAIL] p%02d %s" % (p, r.stderr[-300:]), flush=True)
        return False
    return True


def ocr_files(files):
    """NWORK 个独立进程分片并行 OCR，返回 {path: [(h,y,x,text), ...]}。"""
    if not files:
        return {}
    chunks = [files[i::NWORK] for i in range(NWORK)]
    with ThreadPoolExecutor(max_workers=NWORK) as ex:
        results = list(ex.map(
            lambda ch: subprocess.run([OCR] + ch, capture_output=True, text=True).stdout
            if ch else "", chunks))
    out = {}
    for txt in results:
        cur = None
        for line in txt.splitlines():
            if line.startswith("=== "):
                cur = line[4:-4].strip() if line.endswith("===") else ""
                if cur:
                    out[cur] = []
                continue
            if not cur:
                continue
            parts = line.split("|", 3)
            if len(parts) == 4:
                try:
                    out[cur].append((float(parts[0]), float(parts[1]),
                                     float(parts[2]), parts[3]))
                except ValueError:
                    pass
    return out


def dump_ocr(files, raw, dst):
    with open(dst, "w", encoding="utf-8") as f:
        for fp in files:
            f.write("=== %s ===\n" % fp)
            for h, y, x, s in raw.get(fp, []):
                f.write("%.4f|%.4f|%.4f|%s\n" % (h, y, x, s))


def load_ocr(path):
    blocks, cur = {}, None
    for line in open(path, encoding="utf-8"):
        if line.startswith("=== "):
            cur = line[4:-4].strip()
            blocks[cur] = []
            continue
        if cur:
            parts = line.rstrip("\n").split("|", 3)
            if len(parts) == 4:
                try:
                    blocks[cur].append((float(parts[0]), float(parts[1]),
                                        float(parts[2]), parts[3]))
                except ValueError:
                    pass
    return blocks


def dedup_entries(entries):
    """口播字幕序列去重：相同 / 包含 / 相似度高只留首次。"""
    merged = []
    for t, txt in entries:
        k = norm(txt)
        if not k:
            continue
        if merged:
            pk = norm(merged[-1][1])
            if k == pk:
                continue
            if len(k) > 4 and len(pk) > 4 and (k in pk or pk in k):
                if len(k) > len(pk):
                    merged[-1] = (merged[-1][0], txt)
                continue
            if abs(len(k) - len(pk)) <= 6 and difflib.SequenceMatcher(None, pk, k).ratio() > 0.88:
                continue
        merged.append((t, txt))
    return merged


def build_slides(blocks, step=None):
    """从 PPT 主区 OCR 提取幻灯片文字，相邻相似帧合并为一页。"""
    step = step or PPT_STEP
    pages = []
    for idx, (path, lines) in enumerate(blocks):
        t = idx * step + step / 2
        # PPT 主区不含底部烧录字幕，不做字高过滤（部分讲义字号大至 0.10+ 会误杀）
        kept = [(y, x, c) for h, y, x, s in lines for c in [clean_ppt_line(s)] if c]
        kept.sort(key=lambda z: (-z[0], z[1]))
        rows = []
        for y, x, s in kept:
            if rows and abs(rows[-1][0] - y) < 0.014:
                rows[-1][2].append((x, s))
            else:
                rows.append([y, y, [(x, s)]])
        text_lines = []
        for _, _, segs in rows:
            segs.sort(key=lambda z: z[0])
            text_lines.append(" ".join(s for _, s in segs))
        text = "\n".join(text_lines)
        k = norm(text)
        if len(k) < 8:
            continue
        if pages:
            pk = norm(pages[-1]["text"])
            sim = difflib.SequenceMatcher(None, pk, k).ratio() if pk and k else 0
            if sim > 0.78 or (len(pk) > 15 and len(k) > 15 and (k in pk or pk in k)):
                if len(k) > len(pk):
                    pages[-1] = {"t": t, "text": text, "img": os.path.basename(path)}
                continue
        pages.append({"t": t, "text": text, "img": os.path.basename(path)})
    return pages


def save_data(p, slides=None, transcript=None, ppt_frames=None, sub_frames=None):
    os.makedirs(DD, exist_ok=True)
    fp = os.path.join(DD, "p%02d.json" % p)
    obj = json.load(open(fp, encoding="utf-8")) if os.path.exists(fp) else {"p": p}
    if slides is not None:
        obj["slides"] = slides
    if transcript is not None:
        obj["transcript"] = [[mmss(t), s] for t, s in transcript]
    if ppt_frames is not None:
        obj["ppt_frames"] = ppt_frames
    if sub_frames is not None:
        obj["sub_frames"] = sub_frames
    json.dump(obj, open(fp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return obj
