# -*- coding: utf-8 -*-
"""渲染 Word 为 PDF 并逐页检查，检测空白页/无配图等质量问题。

关键经验（来自实战）：空白页用肉眼/结构分析都不好发现，最可靠是渲染成 PDF
后逐页统计文字量。某页文字量 < 阈值即判定为空白页。
LibreOffice 安装：apt-get update -qq && apt-get install -y libreoffice-writer -qq
PyMuPDF 安装：pip3 install pymupdf

用法：python3 verify_docx.py <docx路径>
"""
import os, sys, subprocess, glob, shutil


def main():
    if len(sys.argv) < 2:
        print('用法: python3 verify_docx.py <docx路径>')
        sys.exit(1)
    docx = os.path.abspath(sys.argv[1])
    outdir = os.path.join(os.path.dirname(docx), '_verify_pdf')
    if os.path.exists(outdir):
        shutil.rmtree(outdir)
    os.makedirs(outdir, exist_ok=True)
    subprocess.run(['soffice', '--headless', '--convert-to', 'pdf',
                    '--outdir', outdir, docx], capture_output=True, timeout=240)
    pdfs = glob.glob(os.path.join(outdir, '*.pdf'))
    if not pdfs:
        print('PDF 渲染失败：确认已安装 libreoffice-writer')
        sys.exit(1)
    import pymupdf
    doc = pymupdf.open(pdfs[0])
    print(f'总页数: {len(doc)}')
    blank = []
    for i in range(len(doc)):
        txt = doc[i].get_text().strip()
        imgs = len(doc[i].get_images())
        if len(txt) < 20 and imgs == 0:
            blank.append(i + 1)
        print(f'  第{i+1}页: 文字{len(txt)}字 图片{imgs}张 | {txt[:40]!r}')
    if blank:
        print(f'⚠️ 检测到空白页: 第 {blank} 页')
    else:
        print('✅ 无空白页')


if __name__ == '__main__':
    main()
