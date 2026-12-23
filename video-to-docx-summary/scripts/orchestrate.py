# -*- coding: utf-8 -*-
"""流水线编排：按阶段串起 下载→转写→清洗→抽帧。可指定从某阶段继续。

设计原因：全流程耗时较长（十几小时音频约需几十分钟），分阶段便于断点续传与
人工介入（内容大纲提炼阶段必须由 AI 阅读清洗文本完成，不能纯脚本）。

每个脚本本身都支持断点续传，重复运行安全。

用法：
  python3 orchestrate.py <工作目录> [start_stage]
  start_stage: meta|download|transcribe|clean|frames  （默认 download）

阶段：
  1. meta      解析链接（需单独带链接参数，见 fetch_meta.py）
  2. download  下载媒体 + 提音频
  3. transcribe 并行转写（自动按 CPU 核数起 worker，等待全部完成）
  4. clean     文本清洗
  5. frames    抽帧 + 筛选 + 转 PNG
  之后：AI 阅读 clean/ 文本，编写 content_data.py，再运行 build_docx.py。
"""
import os, sys, subprocess, multiprocessing, time

SCRIPTS = os.path.dirname(os.path.abspath(__file__))


def run(cmd, timeout=None):
    print('\n>>>', ' '.join(cmd), flush=True)
    subprocess.run(cmd, check=True, timeout=timeout)


def main():
    if len(sys.argv) < 2:
        print('用法: python3 orchestrate.py <工作目录> [start_stage]')
        sys.exit(1)
    base = os.path.abspath(sys.argv[1])
    start = sys.argv[2] if len(sys.argv) > 2 else 'download'
    stages = ['download', 'transcribe', 'clean', 'frames']
    py = sys.executable
    start_idx = stages.index(start) if start in stages else 0

    if start_idx <= 0:
        run([py, os.path.join(SCRIPTS, 'download_media.py'), base])
    if start_idx <= 1:
        nw = max(1, min(8, (multiprocessing.cpu_count() or 2) - 1))
        print(f'启动 {nw} 个转写 worker...', flush=True)
        procs = []
        for i in range(nw):
            procs.append(subprocess.Popen(
                [py, '-u', os.path.join(SCRIPTS, 'transcribe.py'), base, str(i), str(nw)]))
        for p in procs:
            p.wait()
        print('全部转写 worker 完成', flush=True)
    if start_idx <= 2:
        run([py, os.path.join(SCRIPTS, 'clean_text.py'), base])
    if start_idx <= 3:
        run([py, os.path.join(SCRIPTS, 'extract_frames.py'), base])

    print('\n=== 流水线阶段完成 ===')
    print('下一步：阅读 clean/ 下清洗文本，编写 content_data.py（参考 assets/content_data.template.py），')
    print('然后运行：python3 build_docx.py <工作目录> <输出.docx>')
    print('最后可用 verify_docx.py 渲染检查空白页。')


if __name__ == '__main__':
    main()
