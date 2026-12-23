# -*- coding: utf-8 -*-
"""批量下载媒体并提取 16kHz 单声道 WAV 音频（供语音转写）。

关键经验（来自实战）：
  - ffmpeg 直连 B站 CDN 会 403（缺 Referer/UA）；先用 requests 带正确 headers
    下载视频到本地，再用 ffmpeg 从本地文件提取音频，可稳定绕过。
  - 360P(qn=16) 足够：转写只需音频，截帧 360P 也够清晰（思维导图/PPT 录屏）。
  - 断点续传：已存在且足够大的文件直接跳过；失败重试 + 备用 CDN。
  - 付费视频：playurl 若返回 is_preview 且时长远小于 timelength，说明只有试看片段，
    此时应提示用户，不要伪装成完整内容。

用法：
  python3 download_media.py <工作目录>
依赖：meta.json 位于工作目录；ffmpeg 已安装。
输出：videos/vNN.mp4, audio/aNN.wav, download_log.json
"""
import os, json, subprocess, time, shutil, sys
import requests, urllib3
urllib3.disable_warnings()

H = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
                  '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Referer': 'https://www.bilibili.com/',
}


def get_playurl(bvid, cid):
    for attempt in range(4):
        try:
            r = requests.get(
                f'https://api.bilibili.com/x/player/playurl?bvid={bvid}&cid={cid}&qn=16&fnval=0',
                headers=H, verify=False, timeout=25)
            d = r.json()
            data = d.get('data', {})
            if d.get('code') == 0 and data.get('durl'):
                first = data['durl'][0]
                preview = data.get('is_preview', False)
                return first, preview, data.get('timelength', 0) / 1000
        except Exception:
            pass
        time.sleep(1.5 * (attempt + 1))
    return None, False, 0


def download_file(urls, out_path, min_size=50000):
    if os.path.exists(out_path) and os.path.getsize(out_path) > min_size:
        return True
    for u in urls:
        try:
            resp = requests.get(u, headers=H, verify=False, timeout=180)
            if resp.status_code in (200, 206) and len(resp.content) > min_size:
                with open(out_path, 'wb') as f:
                    f.write(resp.content)
                return True
        except Exception:
            continue
    return False


def extract_audio(video_path, audio_path):
    if os.path.exists(audio_path) and os.path.getsize(audio_path) > 100000:
        return True
    try:
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', video_path,
                        '-vn', '-ar', '16000', '-ac', '1', '-c:a', 'pcm_s16le', audio_path],
                       timeout=300, check=True)
        return os.path.exists(audio_path) and os.path.getsize(audio_path) > 100000
    except Exception:
        return False


def main():
    if len(sys.argv) < 2:
        print('用法: python3 download_media.py <工作目录>')
        sys.exit(1)
    base = os.path.abspath(sys.argv[1])
    meta = json.load(open(os.path.join(base, 'meta.json')))
    pages = meta['pages']
    vdir = os.path.join(base, 'videos'); adir = os.path.join(base, 'audio')
    os.makedirs(vdir, exist_ok=True); os.makedirs(adir, exist_ok=True)

    log = []
    for p in pages:
        pg = p['page']
        vpath = os.path.join(vdir, f'v{pg:02d}.mp4')
        apath = os.path.join(adir, f'a{pg:02d}.wav')
        if os.path.exists(apath) and os.path.getsize(apath) > 100000:
            print(f'P{pg:02d} 已存在，跳过', flush=True)
            continue

        if meta.get('platform') == 'local' and meta.get('local_path'):
            # 本地文件模式：区分纯音频与视频
            src = meta['local_path']
            ext = os.path.splitext(src)[1].lower()
            audio_exts = {'.wav', '.mp3', '.m4a', '.aac', '.flac', '.ogg', '.wma'}
            if ext in audio_exts:
                # 纯音频：直接转 16k 单声道 WAV，不复制成 mp4、不抽帧
                try:
                    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', src,
                                    '-ar', '16000', '-ac', '1', '-c:a', 'pcm_s16le', apath],
                                   timeout=300, check=True)
                    ok = os.path.exists(apath) and os.path.getsize(apath) > 100000
                except Exception:
                    ok = False
                print(f'P{pg:02d} 本地音频转换 {"OK" if ok else "失败"}', flush=True)
            else:
                # 视频：复制到 videos 保留画面供抽帧，再提音频
                if not os.path.exists(vpath):
                    shutil.copy(src, vpath)
                ok = extract_audio(vpath, apath)
                print(f'P{pg:02d} 本地视频音频提取 {"OK" if ok else "失败"}', flush=True)
            log.append({'page': pg, 'ok': ok})
            continue

        bvid = meta['bvid']; cid = p['cid']
        first, preview, total = get_playurl(bvid, cid)
        if not first:
            print(f'P{pg:02d} 获取播放地址失败', flush=True)
            log.append({'page': pg, 'error': 'no_playurl'})
            continue
        if preview:
            print(f'⚠️ P{pg:02d} 仅为试看片段（可能是付费视频）', flush=True)
        urls = [first['url']] + first.get('backup_url', [])
        if not download_file(urls, vpath):
            print(f'P{pg:02d} 视频下载失败', flush=True)
            log.append({'page': pg, 'error': 'download_failed'})
            continue
        ok = extract_audio(vpath, apath)
        print(f'P{pg:02d} {"OK" if ok else "音频提取失败"} 视频{os.path.getsize(vpath)//1024}KB', flush=True)
        log.append({'page': pg, 'ok': ok, 'preview': preview})
        json.dump(log, open(os.path.join(base, 'download_log.json'), 'w'), ensure_ascii=False, indent=1)

    fails = [x for x in log if not x.get('ok')]
    print(f'=== 完成，失败 {len(fails)} 项 ===', flush=True)
    if fails:
        print(fails, flush=True)


if __name__ == '__main__':
    main()
