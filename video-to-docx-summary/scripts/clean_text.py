# -*- coding: utf-8 -*-
"""文本清洗：繁转简 + 专业术语纠正 + 营销话术过滤 + 口水话清理。

关键经验（来自实战）：
  - 繁简转换用 opencc(t2s)，ASR 常混入繁体字。
  - 术语纠正词表必须"长词优先"且避免危险短词：如把单字"力"→"用例"会误伤
    "能力/压力"，把"结构"→"接口"会误伤正常词。只纠正明确的多字同音误识。
  - 营销过滤只删"短语片段"，绝不删整句——整句删除会把技术内容一起删空
    （曾导致某集清洗后 0 字）。这是最容易踩的坑。
  - 不做激进口水话清理（会破坏可读性），仅压缩空白与重复标点。

词表来自工作目录的 clean_config.json（可选），结构：
  {"term_fix": [["误识","正确"],...], "drop_segments": ["正则",...]}
  若不存在则使用内置通用词表。

用法：python3 clean_text.py <工作目录>
输出：clean/cNN.txt（首行为标题，正文为清洗后文本）
"""
import os, json, glob, re, sys

try:
    import opencc
    cc = opencc.OpenCC('t2s')
except Exception:
    cc = None

# 内置通用词表（可按领域扩展）
DEFAULT_TERM_FIX = [
    ('playwright', 'Playwright'), ('prywhite', 'Playwright'),
    ('postman', 'Postman'), ('deepseek', 'DeepSeek'),
    ('copliot', 'Copilot'), ('cursor', 'Cursor'),
    ('agent', 'Agent'), ('skill', 'Skill'), ('mcp', 'MCP'),
    ('知识户', '知识库'), ('验正', '验证'), ('规纳', '归纳'),
    ('升成', '生成'), ('深成', '生成'), ('链接', '链接'),
]
DEFAULT_DROP_SEGMENTS = [
    r'一键三连.{0,15}', r'长按点赞.{0,15}', r'点个?关注.{0,15}',
    r'点赞收藏.{0,15}', r'如果视频对你有用.{0,40}',
    r'在直播间.{0,20}', r'公屏上.{0,15}',
    r'扫描.{0,10}二维码.{0,20}', r'一次付费.{0,30}',
    r'付费畅学.{0,30}', r'所有的?VIP.{0,20}',
    r'相信一定能够帮助到大家.{0,10}', r'都已经为大家整理好了.{0,10}',
    r'扣一.{0,8}', r'打在公屏上.{0,10}',
]


def load_config(base):
    cfg_path = os.path.join(base, 'clean_config.json')
    if os.path.exists(cfg_path):
        c = json.load(open(cfg_path))
        return (c.get('term_fix', DEFAULT_TERM_FIX),
                c.get('drop_segments', DEFAULT_DROP_SEGMENTS))
    return DEFAULT_TERM_FIX, DEFAULT_DROP_SEGMENTS


def process(text, term_fix, drop_segments):
    if cc:
        text = cc.convert(text)
    # 长词优先
    for a, b in sorted(term_fix, key=lambda x: -len(x[0])):
        if a != b:
            text = text.replace(a, b)
    for pat in drop_segments:
        text = re.sub(pat, '', text)
    text = re.sub(r'\s+', '', text)
    text = re.sub(r'[，,]{2,}', '，', text)
    text = re.sub(r'[。]{2,}', '。', text)
    return text


def main():
    if len(sys.argv) < 2:
        print('用法: python3 clean_text.py <工作目录>')
        sys.exit(1)
    base = os.path.abspath(sys.argv[1])
    tdir = os.path.join(base, 'transcripts'); cdir = os.path.join(base, 'clean')
    os.makedirs(cdir, exist_ok=True)
    term_fix, drop_segments = load_config(base)

    for f in sorted(glob.glob(os.path.join(tdir, 't*.json'))):
        d = json.load(open(f))
        cleaned = process(d['full_text'], term_fix, drop_segments)
        out = os.path.join(cdir, f'c{d["page"]:02d}.txt')
        with open(out, 'w') as fo:
            fo.write(f'P{d["page"]:02d} {d["part"]}\n{cleaned}\n')
        if len(cleaned) < 60:
            print(f'⚠️ c{d["page"]:02d} 清洗后仅 {len(cleaned)} 字，检查是否过度过滤')
    print('清洗完成，输出目录:', cdir)


if __name__ == '__main__':
    main()
