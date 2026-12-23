# -*- coding: utf-8 -*-
"""生成结构化 Word 文档：封面 + 分级大纲 + 要点 + 精选截图 + 附录。

硬性约定（来自用户反馈，必须遵守）：
  1. 不生成单独的目录页 —— 依靠 Word 内置多级标题提供大纲视图（导航窗格）。
  2. 不留空白页 —— 封面只放少量必要空段落，内容量控制在 1 页内；
     禁止用大量空段落撑高度（曾因 14 个空段落导致第 2 页空白）。
  3. 保留多级标题（Heading 1/2/3），用户可在 Word 中折叠展开查看大纲。

内容来源：工作目录的 content_data.py，需导出 BOOK 字典：
  BOOK = {
    "title": str, "subtitle": str, "source": str,
    "intro": {"headline": str, "points": [str,...]},
    "roadmap": [str,...],
    "parts": [ {"title": str, "intro": str,
                "chapters": [ {"title": str, "pages": [int,...],
                               "img": str|None, "points": [str,...]} ]} ],
  }
  APPENDIX = [{"page":int,"part":str,"duration":int},...]

用法：python3 build_docx.py <工作目录> <输出.docx>
依赖：python-docx, Pillow；配图位于 selected_png/pNN.png。
"""
import os, sys, importlib.util
from docx import Document
from docx.shared import Pt, Cm, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement


def set_cn_font(run, name='微软雅黑', size=None, bold=None, color=None):
    run.font.name = name
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn('w:rFonts'))
    if rFonts is None:
        rFonts = OxmlElement('w:rFonts'); rPr.append(rFonts)
    for k in ('eastAsia', 'ascii', 'hAnsi'):
        rFonts.set(qn('w:' + k), name)
    if size: run.font.size = Pt(size)
    if bold is not None: run.font.bold = bold
    if color: run.font.color.rgb = RGBColor(*color)


def add_page_number(paragraph):
    run = paragraph.add_run()
    for typ in ('begin',):
        fc = OxmlElement('w:fldChar'); fc.set(qn('w:fldCharType'), typ); run._r.append(fc)
    it = OxmlElement('w:instrText'); it.set(qn('xml:space'), 'preserve'); it.text = 'PAGE'; run._r.append(it)
    fc = OxmlElement('w:fldChar'); fc.set(qn('w:fldCharType'), 'end'); run._r.append(fc)
    set_cn_font(run, '微软雅黑', 9)


def shade_paragraph(paragraph, color='F2F6FB'):
    pPr = paragraph._p.get_or_add_pPr()
    shd = OxmlElement('w:shd'); shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:color'), 'auto'); shd.set(qn('w:fill'), color)
    pPr.append(shd)


def add_bottom_border(paragraph, color='C8D6E5', size='6'):
    pPr = paragraph._p.get_or_add_pPr()
    pbdr = OxmlElement('w:pBdr'); bottom = OxmlElement('w:bottom')
    bottom.set(qn('w:val'), 'single'); bottom.set(qn('w:sz'), size)
    bottom.set(qn('w:space'), '4'); bottom.set(qn('w:color'), color)
    pbdr.append(bottom); pPr.append(pbdr)


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def main():
    if len(sys.argv) < 3:
        print('用法: python3 build_docx.py <工作目录> <输出.docx>')
        sys.exit(1)
    base = os.path.abspath(sys.argv[1])
    out = os.path.abspath(sys.argv[2])
    cd = load_module(os.path.join(base, 'content_data.py'), 'content_data')
    BOOK, APPENDIX = cd.BOOK, cd.APPENDIX

    doc = Document()
    normal = doc.styles['Normal']
    normal.font.name = '微软雅黑'; normal.font.size = Pt(10.5)
    normal._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')
    normal.paragraph_format.line_spacing = 1.35
    normal.paragraph_format.space_after = Pt(6)

    for lvl, size, color in [(1, 18, (0x1F, 0x3A, 0x5F)),
                             (2, 14, (0x2C, 0x5F, 0x8A)),
                             (3, 12, (0x3A, 0x7D, 0xAE))]:
        st = doc.styles[f'Heading {lvl}']
        st.font.name = '微软雅黑'; st.font.size = Pt(size); st.font.bold = True
        st.font.color.rgb = RGBColor(*color)
        st._element.rPr.rFonts.set(qn('w:eastAsia'), '微软雅黑')
        st.paragraph_format.space_before = Pt(14 if lvl == 1 else 10)
        st.paragraph_format.space_after = Pt(8 if lvl == 1 else 5)
        st.paragraph_format.keep_with_next = True

    for sec in doc.sections:
        sec.top_margin = Cm(2.2); sec.bottom_margin = Cm(2.2)
        sec.left_margin = Cm(2.5); sec.right_margin = Cm(2.5)

    # 封面（空段落极少，避免溢出到下一页产生空白页）
    for _ in range(2): doc.add_paragraph()
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_cn_font(p.add_run('课程知识大纲'), '微软雅黑', 30, True, (0x1F, 0x3A, 0x5F))
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_cn_font(p.add_run(BOOK['title']), '微软雅黑', 20, True, (0x2C, 0x5F, 0x8A))
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_cn_font(p.add_run(BOOK['subtitle']), '微软雅黑', 12, False, (0x5A, 0x6B, 0x7B))
    for _ in range(2): doc.add_paragraph()
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_bottom_border(p, 'C8D6E5', '8')
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_cn_font(p.add_run(BOOK['source']), '微软雅黑', 10, False, (0x6A, 0x7A, 0x8A))
    doc.add_page_break()

    # 导读（无目录页）
    doc.add_heading('课程导读', level=1)
    p = doc.add_paragraph()
    set_cn_font(p.add_run(BOOK['intro']['headline']), '微软雅黑', 12, True, (0x2C, 0x5F, 0x8A))
    for pt in BOOK['intro']['points']:
        set_cn_font(doc.add_paragraph(style='List Bullet').add_run(pt), '微软雅黑', 10.5)
    p = doc.add_paragraph()
    set_cn_font(p.add_run('课程知识地图'), '微软雅黑', 12, True, (0x2C, 0x5F, 0x8A))
    for item in BOOK['roadmap']:
        set_cn_font(doc.add_paragraph(style='List Bullet').add_run(item), '微软雅黑', 10.5)

    # 正文板块
    for part in BOOK['parts']:
        doc.add_page_break()
        doc.add_heading(part['title'], level=1)
        ip = doc.add_paragraph(); shade_paragraph(ip, 'F2F6FB')
        ir = ip.add_run(part['intro']); set_cn_font(ir, '微软雅黑', 10.5, False, (0x3A, 0x4A, 0x5A))
        ip.paragraph_format.left_indent = Cm(0.3)
        ip.paragraph_format.right_indent = Cm(0.3)

        for ch in part['chapters']:
            doc.add_heading(ch['title'], level=2)
            pgs = ch['pages']
            rng = f"P{pgs[0]:02d}" if len(pgs) == 1 else f"P{pgs[0]:02d}–P{pgs[-1]:02d}（共{len(pgs)}集）"
            mp = doc.add_paragraph()
            set_cn_font(mp.add_run('对应课程：' + rng), '微软雅黑', 9, False, (0x8A, 0x95, 0xA0))

            img = ch.get('img')
            if img and os.path.exists(img):
                try:
                    doc.add_picture(img, width=Inches(5.6))
                    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
                    cap = doc.add_paragraph(); cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    set_cn_font(cap.add_run('图：课程原画截图（' + rng + '）'),
                                '微软雅黑', 8.5, False, (0x9A, 0xA5, 0xB0))
                except Exception as e:
                    print('配图跳过:', img, e)

            for i, pt in enumerate(ch['points'], 1):
                b = doc.add_paragraph()
                b.paragraph_format.left_indent = Cm(0.5)
                b.paragraph_format.first_line_indent = Cm(-0.5)
                set_cn_font(b.add_run(f'{i}. '), '微软雅黑', 10.5, True, (0x2C, 0x5F, 0x8A))
                set_cn_font(b.add_run(pt), '微软雅黑', 10.5)

    # 附录
    doc.add_page_break()
    doc.add_heading('附录　全部集数索引', level=1)
    ip = doc.add_paragraph()
    set_cn_font(ip.add_run('按原始顺序排列，含标题与时长，便于对照原视频定位。'),
                '微软雅黑', 10, False, (0x5A, 0x6A, 0x7A))
    table = doc.add_table(rows=1, cols=3); table.style = 'Light Grid Accent 1'
    hdr = table.rows[0].cells
    for c, txt in zip(hdr, ['集数', '标题', '时长']):
        c.text = ''
        set_cn_font(c.paragraphs[0].add_run(txt), '微软雅黑', 10, True, (0xFF, 0xFF, 0xFF))
        shd = OxmlElement('w:shd'); shd.set(qn('w:fill'), '2C5F8A')
        c._tc.get_or_add_tcPr().append(shd)
    for row in APPENDIX:
        cells = table.add_row().cells
        dur = row['duration']
        vals = [f"P{row['page']:02d}", row['part'],
                f"{dur//60}分{dur%60}秒" if dur else '-']
        for c, v in zip(cells, vals):
            c.text = ''
            set_cn_font(c.paragraphs[0].add_run(v), '微软雅黑', 9.5)

    for sec in doc.sections:
        footer = sec.footer
        p = footer.paragraphs[0] if footer.paragraphs else footer.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        add_page_number(p)

    doc.save(out)
    print('已生成:', out, round(os.path.getsize(out) / 1024), 'KB')


if __name__ == '__main__':
    main()
