# -*- coding: utf-8 -*-
"""抽帧 + 信息量筛选 + 转 PNG：为每个分P视频挑选最适合配图的截图。

关键经验（来自实战）：
  - 均匀取 8 个时间点（8%~92%），跳过片头片尾。
  - 信息量评分 = 边缘密度*2 + 对比度*0.3；对比度<15 视为空白/加载页，扣分。
    这样能自动过滤网页空白/加载帧，选到思维导图/PPT/OCR 文字密集的画面。
  - python-docx 的 add_picture 对某些 JPEG 抛 UnrecognizedImageError；
    统一用 Pillow 转 PNG 再嵌入，可彻底规避。

用法：python3 extract_frames.py <工作目录> [每集张数=8]
输出：frames/pNN/*.jpg（候选）, selected/pNN.png（每集最佳）, selected_png/pNN.png
"""
import os, json, glob, subprocess, shutil, sys
from PIL import Image, ImageStat, ImageFilter


def score_image(path):
    im = Image.open(path).convert('L').resize((320, 180))
    contrast = ImageStat.Stat(im).stddev[0]
    edge = ImageStat.Stat(im.filter(ImageFilter.FIND_EDGES)).mean[0]
    return contrast, edge


def main():
    if len(sys.argv) < 2:
        print('用法: python3 extract_frames.py <工作目录> [每集张数]')
        sys.exit(1)
    base = os.path.abspath(sys.argv[1])
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 8
    vdir = os.path.join(base, 'videos')
    fdir = os.path.join(base, 'frames')
    sdir = os.path.join(base, 'selected')
    pdir = os.path.join(base, 'selected_png')
    for d in (fdir, sdir, pdir):
        os.makedirs(d, exist_ok=True)
    meta = json.load(open(os.path.join(base, 'meta.json')))

    # 纯音频文件没有画面，跳过抽帧配图环节
    if meta.get('is_audio'):
        print('检测到纯音频文件，跳过抽帧配图（音频无可配画面）')
        return

    # 1) 抽帧
    for p in meta['pages']:
        pg = p['page']
        vp = os.path.join(vdir, f'v{pg:02d}.mp4')
        if not os.path.exists(vp):
            continue
        outdir = os.path.join(fdir, f'p{pg:02d}')
        if os.path.exists(outdir) and len(glob.glob(outdir + '/*.jpg')) >= n:
            continue
        os.makedirs(outdir, exist_ok=True)
        dur = p['duration'] or 180
        fracs = [0.08 + 0.84 * i / (n - 1) for i in range(n)]
        for i, frac in enumerate(fracs):
            out = os.path.join(outdir, f'{i:02d}.jpg')
            if os.path.exists(out):
                continue
            try:
                subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', str(int(dur * frac)),
                                '-i', vp, '-frames:v', '1', '-vf', 'scale=1280:-1', out],
                               timeout=30, check=True)
            except Exception:
                pass

    # 2) 筛选 + 转 PNG
    for d in sorted(glob.glob(os.path.join(fdir, 'p*'))):
        frames = glob.glob(os.path.join(d, '*.jpg'))
        if not frames:
            continue
        best, best_score = None, -1e9
        for f in frames:
            try:
                contrast, edge = score_image(f)
            except Exception:
                continue
            s = edge * 2 + contrast * 0.3
            if contrast < 15:
                s -= 50
            if s > best_score:
                best_score, best = s, f
        if not best:
            continue
        name = os.path.basename(d)
        png = os.path.join(pdir, f'{name}.png')
        Image.open(best).convert('RGB').save(png, 'PNG')
        shutil.copy(png, os.path.join(sdir, f'{name}.png'))
        contrast, edge = score_image(best)
        flag = ' ⚠️低信息' if contrast < 18 else ''
        print(f'{name}: 边缘{edge:.1f} 对比度{contrast:.1f}{flag}')

    print('抽帧与筛选完成:', pdir)


if __name__ == '__main__':
    main()
