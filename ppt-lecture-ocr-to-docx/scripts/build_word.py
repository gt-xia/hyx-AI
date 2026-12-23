# -*- coding: utf-8 -*-
"""把 data/pXX.json 汇总成带 Word 导航大纲的文档（自包含，无外部依赖）。

大纲层级（折叠后主干为各分 P，便于导航窗格按讲跳转）：
  标题1 = 每个分P视频（P01..Pnn）+ 课程总览
  标题2 = 该视频下的「一、PPT 内容」与「二、讲解文稿」
  标题3 = PPT 内容按每 8 页一段 / 讲解文稿按每 5 分钟一段

用法: python build_word.py <WORK> [起始P 结束P] [输出.docx]
"""
import os, sys, json, re
import docx
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
import pipeline as P

BLUE, DARK, GREY, FONT = "1B4F9C", "1F2937", "5B6778", "PingFang SC"

# OOXML schema 中 w:pPr 子元素的合法顺序，避免 Word 报文件损坏
_SEQ = (
    "w:pStyle", "w:keepNext", "w:keepLines", "w:pageBreakBefore", "w:framePr",
    "w:widowControl", "w:numPr", "w:suppressLineNumbers", "w:pBdr", "w:shd",
    "w:tabs", "w:suppressAutoHyphens", "w:kinsoku", "w:wordWrap",
    "w:overflowPunct", "w:topLinePunct", "w:autoSpaceDE", "w:autoSpaceDN",
    "w:bidi", "w:adjustRightInd", "w:snapToGrid", "w:spacing", "w:ind",
    "w:contextualSpacing", "w:mirrorIndents", "w:suppressOverlap", "w:jc",
    "w:textDirection", "w:textAlignment", "w:textboxTightWrap", "w:outlineLvl",
    "w:divId", "w:cnfStyle", "w:rPr", "w:sectPr", "w:pPrChange",
)


def _insert_ordered(pPr, el):
    tag = "w:" + el.tag.split("}")[-1]
    if tag not in _SEQ:
        pPr.append(el)
        return
    pPr.insert_element_before(el, *_SEQ[_SEQ.index(tag) + 1:])


def set_base_style(doc):
    st = doc.styles["Normal"]
    st.font.name = FONT
    st.font.size = Pt(10.5)
    st._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    st.paragraph_format.line_spacing = 1.5
    st.paragraph_format.space_after = Pt(6)


def add_hyperlink(paragraph, url, text, color="1155CC", size=8.5):
    part = paragraph.part
    r_id = part.relate_to(url, docx.opc.constants.RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
    hl = OxmlElement("w:hyperlink"); hl.set(qn("r:id"), r_id)
    run = OxmlElement("w:r"); rPr = OxmlElement("w:rPr")
    c = OxmlElement("w:color"); c.set(qn("w:val"), color); rPr.append(c)
    u = OxmlElement("w:u"); u.set(qn("w:val"), "single"); rPr.append(u)
    sz = OxmlElement("w:sz"); sz.set(qn("w:val"), str(int(size * 2))); rPr.append(sz)
    run.append(rPr)
    t = OxmlElement("w:t"); t.text = text
    t.set(qn("xml:space"), "preserve")
    run.append(t); hl.append(run); paragraph._p.append(hl)


def add_hr(doc):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(6)
    pPr = p._p.get_or_add_pPr()
    bdr = OxmlElement("w:pBdr")
    bot = OxmlElement("w:bottom")
    for k, v in [("w:val", "single"), ("w:sz", "6"), ("w:space", "1"), ("w:color", "D8E0EF")]:
        bot.set(qn(k), v)
    bdr.append(bot)
    _insert_ordered(pPr, bdr)
    return p


def set_font(run, size=10.5, bold=False, color=DARK, name=FONT):
    run.font.size = Pt(size); run.bold = bold; run.font.name = name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), name)
    run.font.color.rgb = RGBColor.from_string(color)


def heading(doc, text, level, space_before=10, space_after=5):
    sizes = {1: 16, 2: 13, 3: 11}
    colors = {1: BLUE, 2: BLUE, 3: DARK}
    p = doc.add_heading(level=level)
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.keep_with_next = True
    set_font(p.add_run(text), sizes[level], bold=True, color=colors[level])
    return p


def para(doc, text, size=10, color=DARK, indent=0, space_after=4, shading=None, bold=False):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.4
    if indent:
        p.paragraph_format.left_indent = Cm(indent)
    set_font(p.add_run(text), size, bold=bold, color=color)
    if shading:
        pPr = p._p.get_or_add_pPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), shading)
        _insert_ordered(pPr, shd)
    return p


def sec_of(t_str):
    m, s = map(int, t_str.split(":"))
    return m * 60 + s


def chunk_by_time(items, minutes=5):
    if not items:
        return []
    span = minutes * 60
    chunks, cur, start = [], [], None
    for t_str, txt in items:
        t = sec_of(t_str)
        if start is None:
            start = (t // span) * span
        if t - start >= span and cur:
            chunks.append((start, cur)); start = (t // span) * span; cur = []
        cur.append((t_str, txt))
    if cur:
        chunks.append((start, cur))
    return chunks


def build(work, pages_range=None, out_path=None):
    P.init(work)
    C = P.C
    watermark_re = re.compile(getattr(C, "WATERMARK_RE_PATTERN", r"(?!x)x"), re.I)
    footer_re = re.compile(getattr(C, "FOOTER_RE_PATTERN", r"(?!x)x"))

    def clean_sub(s):
        return footer_re.sub("", s.strip()).strip(" ，,。、：:-—")

    def clean_slide_text(text):
        lines = []
        for ln in text.splitlines():
            ln = watermark_re.sub("", ln).strip()
            ln = re.sub(r"^[〇○●•·▪▸➤\-\s]+", "", ln).strip()
            if len(ln) >= 2:
                lines.append(ln)
        return "\n".join(lines)

    def join_subtitles(items):
        out = []
        for _, s in items:
            s = clean_sub(s)
            if len(s) < 2:
                continue
            if not out:
                out.append(s)
            elif out[-1].endswith(("。", "！", "？", "：", "；", ",", ".", "!", "?")):
                out.append(s)
            else:
                out[-1] += "，" + s
        return "".join(out)

    pages = P.load_pages(work)
    if pages_range:
        a, b = pages_range
        pages = [pg for pg in pages if a <= pg["p"] <= b]

    doc = docx.Document()
    set_base_style(doc)
    for s in doc.sections:
        s.top_margin = Cm(2.0); s.bottom_margin = Cm(2.0)
        s.left_margin = Cm(2.2); s.right_margin = Cm(2.2)

    # 封面（控制在 1 页内，不留空白页）
    t = doc.add_paragraph(); t.paragraph_format.space_after = Pt(4)
    set_font(t.add_run(getattr(C, "COURSE_TITLE", "课程文稿与 PPT 内容整理")), 20, True, DARK)
    m = doc.add_paragraph(); m.paragraph_format.space_after = Pt(10)
    set_font(m.add_run("UP 主：%s  ｜  %s" %
                       (getattr(C, "UPLOADER", ""), getattr(C, "COURSE_SUBTITLE", ""))),
             9, color=GREY)
    add_hr(doc)
    para(doc, "阅读说明：本系列为讲义式课程，PPT 逐页文字涵盖每讲的完整知识点与讲解逻辑，是全篇主体；"
              "「PPT 内容」按幻灯片出现顺序整理并附时间戳。「讲解文稿」为口播逐字稿（由画面烧录字幕识别，"
              "按 5 分钟时段分段），收录已完成转录的讲次。内容均从视频画面本地识别，专业名词与个别字词可能有"
              "识别误差，细节以原视频为准。请在 Word 左侧打开「导航窗格」，按大纲快速跳转预览。",
         size=9, color=GREY, space_after=10)

    # 总览表
    heading(doc, "课程总览", 1, space_before=6, space_after=6)
    tb = doc.add_table(rows=1, cols=3)
    tb.style = "Table Grid"; tb.alignment = WD_TABLE_ALIGNMENT.CENTER
    widths = [Cm(1.4), Cm(12.2), Cm(1.8)]
    for j, h in enumerate(["分P", "标题", "时长"]):
        c = tb.cell(0, j); c.width = widths[j]; c.text = ""
        set_font(c.paragraphs[0].add_run(h), 9, True, "FFFFFF")
        c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), BLUE)
        _insert_ordered(c._tc.get_or_add_tcPr(), shd)
    for pg in pages:
        row = tb.add_row()
        for j, v in enumerate(["P%02d" % pg["p"], pg["part"], P.mmss(pg["duration"])]):
            c = row.cells[j]; c.width = widths[j]; c.text = ""
            set_font(c.paragraphs[0].add_run(v), 8.5)
            if j in (0, 2):
                c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.add_page_break()

    missing = []
    for pg in pages:
        p = pg["p"]
        fp = os.path.join(P.DD, "p%02d.json" % p)
        if not os.path.exists(fp):
            missing.append(p); continue
        d = json.load(open(fp, encoding="utf-8"))
        part = pg["part"].strip("【】")
        heading(doc, "P%02d｜%s" % (p, part), 1, space_before=16, space_after=3)
        meta = doc.add_paragraph(); meta.paragraph_format.space_after = Pt(8)
        set_font(meta.add_run("时长 %s  ｜  原视频 " % P.mmss(pg["duration"])), 8.5, color=GREY)
        add_hyperlink(meta, "https://www.bilibili.com/video/%s?p=%d" % (C.BVID, p),
                      "%s?p=%d" % (C.BVID, p))

        slides = d.get("slides") or []
        if slides:
            heading(doc, "一、PPT 内容", 2, space_before=8, space_after=4)
            for gi in range(0, len(slides), 8):
                chunk = slides[gi:gi + 8]
                heading(doc, "第 %d–%d 页 · %s – %s" %
                        (gi + 1, gi + len(chunk), P.mmss(chunk[0]["t"]), P.mmss(chunk[-1]["t"])),
                        3, space_before=6, space_after=2)
                for i, sl in enumerate(chunk, gi + 1):
                    txt = clean_slide_text(sl["text"])
                    if not txt:
                        continue
                    para(doc, "【第 %d 页 · %s】" % (i, sl["t"]), size=8.5,
                         color=BLUE, space_after=1, bold=True)
                    para(doc, txt, size=9.5, indent=0.25, space_after=5, shading="F7F9FC")

        tr = d.get("transcript") or []
        if tr:
            heading(doc, "二、讲解文稿", 2, space_before=10, space_after=4)
            for start, items in chunk_by_time(tr, minutes=5):
                heading(doc, "%s – %s" % (P.mmss(start), P.mmss(sec_of(items[-1][0]))),
                        3, space_before=6, space_after=2)
                body = join_subtitles(items)
                if body:
                    para(doc, body, size=9.5, space_after=5)

    out = out_path or os.path.join(os.path.dirname(work.rstrip("/")),
                                   getattr(C, "OUT_NAME", "课程文稿与PPT内容.docx"))
    doc.save(out)
    print("saved:", out, os.path.getsize(out), "bytes; missing:", missing, flush=True)
    return out


if __name__ == "__main__":
    work = sys.argv[1]
    rng = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) >= 4 else None
    out = sys.argv[4] if len(sys.argv) >= 5 else None
    build(work, rng, out)
