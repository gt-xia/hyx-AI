# -*- coding: utf-8 -*-
"""并行语音转写：faster-whisper，CPU int8，多 worker 分片，断点续传，等待音频就绪。

关键经验（来自实战）：
  - small 模型质量明显优于 base（专业术语/同音字），CPU 上约 6x 实时；
    base 约 11x 但错误多。技术类课程优先 small。
  - 5 核 CPU 开 4 个 worker，单 worker 用 cpu_threads=2，总吞吐约 14-16x 实时，
    比单进程快很多；worker 数 ≈ CPU 核数 - 1。
  - 必须参数：language='zh', vad_filter=True, beam_size=1,
    condition_on_previous_text=False（后者避免长音频退化/重复）。
  - 输出每个 segment 的 start/end 时间戳，便于后续按内容精准截帧。
  - 断点续传：已存在 transcript 就跳过；worker 等待音频文件就绪（下载与转写可流水线并行）。

用法：
  单进程：python3 transcribe.py <工作目录> 0 1
  4 并行：python3 transcribe.py <工作目录> 0 4 &  ... 1 4 & 2 4 & 3 4 &
依赖：meta.json, audio/aNN.wav；faster-whisper 已安装。
输出：transcripts/tNN.json  {page,part,cid,duration,segments:[{start,end,text}],full_text}
"""
import os, json, time, sys


def main():
    if len(sys.argv) < 2:
        print('用法: python3 transcribe.py <工作目录> [shard] [nshards] [model]')
        sys.exit(1)
    base = os.path.abspath(sys.argv[1])
    shard = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    nshards = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    model_name = sys.argv[4] if len(sys.argv) > 4 else 'small'

    from faster_whisper import WhisperModel
    adir = os.path.join(base, 'audio'); tdir = os.path.join(base, 'transcripts')
    os.makedirs(tdir, exist_ok=True)
    meta = json.load(open(os.path.join(base, 'meta.json')))
    pages = meta['pages']

    model = WhisperModel(model_name, device='cpu', compute_type='int8', cpu_threads=2)
    print(f'[worker {shard}/{nshards}] 模型 {model_name} 就绪', flush=True)
    my_pages = [p for i, p in enumerate(pages) if i % nshards == shard]

    for p in my_pages:
        pg = p['page']
        out = os.path.join(tdir, f't{pg:02d}.json')
        if os.path.exists(out) and os.path.getsize(out) > 100:
            print(f'[w{shard}] t{pg:02d} 已存在，跳过', flush=True)
            continue
        wav = os.path.join(adir, f'a{pg:02d}.wav')
        waited = 0
        while not (os.path.exists(wav) and os.path.getsize(wav) > 100000):
            if waited > 3600:
                print(f'[w{shard}] a{pg:02d} 等待音频超时', flush=True)
                break
            time.sleep(10); waited += 10
        if not (os.path.exists(wav) and os.path.getsize(wav) > 100000):
            continue

        t0 = time.time()
        segs, _ = model.transcribe(
            wav, language='zh', vad_filter=True, beam_size=1,
            condition_on_previous_text=False)
        items = [{'start': round(s.start, 1), 'end': round(s.end, 1), 'text': s.text.strip()}
                 for s in segs]
        full = ''.join(x['text'] for x in items)
        json.dump({'page': pg, 'part': p['part'], 'cid': p.get('cid'),
                   'duration': p['duration'], 'segments': items, 'full_text': full},
                  open(out, 'w'), ensure_ascii=False, indent=1)
        elapsed = time.time() - t0
        speed = p['duration'] / elapsed if elapsed > 0 else 0
        print(f'[w{shard}] t{pg:02d} {len(full)}字 {elapsed:.0f}s {speed:.1f}x | {p["part"][:18]}', flush=True)
    print(f'[worker {shard}] 完成', flush=True)


if __name__ == '__main__':
    main()
