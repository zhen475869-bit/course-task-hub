"""按《信息科学概论》模板规范，直接生成完整 Word（含全部图片），输出到桌面。

模板规范：正文宋体 12pt、1.5 倍行距、首行缩进 2 字符（24pt）；
一级标题黑体 16pt 加粗居中；二级宋体 14pt 加粗；三级宋体 12pt 加粗；四级宋体 12pt；
图题/表题宋体 10.5pt 居中；表格三线表；中英文分别为宋体/黑体与 Times New Roman。
内容取自 report.md（原文不动），图片全部嵌入。
"""
from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent.parent
REPORT_MD = ROOT / "report.md"
OUT = Path(r"C:\Users\LMZ\Desktop\report.docx")

SONG, HEI, CODE = "宋体", "黑体", "Consolas"


def set_font(run, cn, size, bold=False):
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor(0, 0, 0)
    run.font.name = "Times New Roman"
    rpr = run._element.get_or_add_rPr()
    rf = rpr.get_or_add_rFonts()
    rf.set(qn("w:eastAsia"), cn)
    rf.set(qn("w:ascii"), "Times New Roman")
    rf.set(qn("w:hAnsi"), "Times New Roman")


def fmt(p, *, align=None, indent=None, before=0, after=0, line15=True):
    pf = p.paragraph_format
    if align is not None:
        p.alignment = align
    if indent is not None:
        pf.first_line_indent = Pt(indent)
    if line15:
        pf.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)


LINK_RE = re.compile(r"\[(.+?)\]\((.+?)\)")


def add_rich(p, text, cn, size, bold_default=False):
    text = LINK_RE.sub(r"\1", text)
    for part in re.split(r"(\*\*.+?\*\*)", text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            r = p.add_run(part[2:-2])
            set_font(r, cn, size, True)
        else:
            r = p.add_run(part)
            set_font(r, cn, size, bold_default)


def add_page_number(section):
    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = p.add_run()
    set_font(run, SONG, 9)
    for tag, attr, txt in (
        ("w:fldChar", "begin", None),
        ("w:instrText", None, "PAGE"),
        ("w:fldChar", "end", None),
    ):
        el = OxmlElement(tag)
        if tag == "w:fldChar":
            el.set(qn("w:fldCharType"), attr)
        else:
            el.set(qn("xml:space"), "preserve")
            el.text = txt
        run._r.append(el)


def three_line(table):
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge, sz, val in (
        ("top", "12", "single"), ("bottom", "12", "single"), ("insideH", "4", "single"),
        ("left", "0", "none"), ("right", "0", "none"), ("insideV", "0", "none"),
    ):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), val)
        el.set(qn("w:sz"), sz)
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "000000")
        borders.append(el)
    tbl_pr.append(borders)


def add_image(doc, path):
    try:
        from PIL import Image as PI
        iw, ih = PI.open(path).size
        w = 15.8
        h = w * ih / iw
        if h > 17.0:
            h = 17.0
            w = h * iw / ih
    except Exception:
        w = 15.8
    doc.add_picture(str(path), width=Cm(w))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER


def set_outline(p, level):
    """设置大纲级别，供 Word 目录（TOC 域）识别。"""
    ppr = p._p.get_or_add_pPr()
    ol = OxmlElement("w:outlineLvl")
    ol.set(qn("w:val"), str(level))
    ppr.append(ol)


def add_cover(doc):
    """通用封面页：课程作业标题 + 题目/姓名/学号等信息（未填项留下划线，供手填）。"""
    for _ in range(3):
        fmt(doc.add_paragraph(), line15=False)
    p = doc.add_paragraph()
    r = p.add_run("《大数据分析语言 Python》课程作业")
    set_font(r, SONG, 36, True)
    fmt(p, align=WD_ALIGN_PARAGRAPH.CENTER, line15=False)
    for _ in range(4):
        fmt(doc.add_paragraph(), line15=False)
    items = [
        ("题　　目：", "高校课程任务统一管理平台设计与实现报告"),
        ("姓　　名：", "刘梦真"),
        ("学　　号：", "202521180157"),
        ("班　　级：", "＿＿＿＿＿＿＿＿"),
        ("年　　级：", "＿＿＿＿＿＿＿＿"),
        ("专　　业：", "大数据管理与应用（与金融工程双学位实验班）"),
        ("学　　院：", "信息工程学院"),
        ("指导教师：", "＿＿＿＿＿＿＿＿"),
        ("完成时间：", "2026 年 12 月"),
    ]
    for label, val in items:
        p = doc.add_paragraph()
        r = p.add_run(label + "　" + val)
        set_font(r, SONG, 14, True)
        fmt(p, indent=56, before=0, after=6, line15=False)
    doc.add_page_break()


def add_toc(doc):
    """目录页：标题 + TOC 域（Word 中右键“更新域”生成带页码目录）。"""
    p = doc.add_paragraph()
    r = p.add_run("目　　录")
    set_font(r, SONG, 18, True)
    fmt(p, align=WD_ALIGN_PARAGRAPH.CENTER, before=15.6, after=15.6, line15=False)
    p2 = doc.add_paragraph()
    run = p2.add_run()
    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = 'TOC \\o "1-4" \\h \\z \\u'
    sep = OxmlElement("w:fldChar")
    sep.set(qn("w:fldCharType"), "separate")
    tip = OxmlElement("w:t")
    tip.text = "（请在 Word 中右键此处 → 更新域，自动生成目录与页码）"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    for el in (begin, instr, sep, tip, end):
        run._r.append(el)
    doc.add_page_break()


def build():
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = Cm(2.5)
    sec.right_margin = Cm(2.0)
    sec.top_margin = Cm(3.0)
    sec.bottom_margin = Cm(2.5)
    add_page_number(sec)

    add_cover(doc)
    add_toc(doc)

    lines = REPORT_MD.read_text(encoding="utf-8").splitlines()
    in_ref = False
    i = 0
    while i < len(lines):
        s = lines[i].strip()
        if not s or s == "---":
            i += 1
            continue

        if s.startswith("# "):
            p = doc.add_paragraph()
            add_rich(p, s[2:], HEI, 22, True)
            fmt(p, align=WD_ALIGN_PARAGRAPH.CENTER, before=0, after=14)
        elif s.startswith("## "):
            head = s[3:]
            in_ref = head.startswith("参考文献")
            p = doc.add_paragraph()
            if in_ref:
                # 模板「主要参考文献」为 18pt 加粗居中
                add_rich(p, head, SONG, 18, True)
            else:
                # 一级标题：黑体 16pt 加粗居中
                add_rich(p, head, HEI, 16, True)
            fmt(p, align=WD_ALIGN_PARAGRAPH.CENTER, before=15.6, after=15.6)
            set_outline(p, 0)
        elif s.startswith("### "):
            p = doc.add_paragraph()
            add_rich(p, s[4:], SONG, 14, True)
            fmt(p, indent=28, before=6, after=3)
            set_outline(p, 1)
        elif s.startswith("#### "):
            p = doc.add_paragraph()
            add_rich(p, s[5:], SONG, 12, True)
            fmt(p, indent=24, before=3, after=2)
            set_outline(p, 2)
        elif s.startswith("##### "):
            p = doc.add_paragraph()
            add_rich(p, s[6:], SONG, 12, False)
            fmt(p, indent=24, before=2, after=1)
            set_outline(p, 3)
        elif s.startswith("!["):
            m = re.match(r"!\[(.*?)\]\((.+?)\)", s)
            if m:
                path = ROOT / m.group(2)
                if path.exists():
                    add_image(doc, path)
                if i + 1 < len(lines) and re.fullmatch(r"\*\*图\d+：.+\*\*", lines[i + 1].strip()):
                    cap = doc.add_paragraph()
                    add_rich(cap, lines[i + 1].strip(), SONG, 12, True)
                    fmt(cap, align=WD_ALIGN_PARAGRAPH.CENTER, before=3, after=8)
                    i += 1
        elif re.fullmatch(r"\*\*表\d+：.+\*\*", s):
            cap = doc.add_paragraph()
            add_rich(cap, s, SONG, 12, True)
            fmt(cap, align=WD_ALIGN_PARAGRAPH.CENTER, before=6, after=3)
        elif re.fullmatch(r"\*\*图\d+：.+\*\*", s):
            cap = doc.add_paragraph()
            add_rich(cap, s, SONG, 12, True)
            fmt(cap, align=WD_ALIGN_PARAGRAPH.CENTER, before=3, after=8)
        elif s.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            if rows:
                n = max(map(len, rows))
                rows = [r + [""] * (n - len(r)) for r in rows]
                t = doc.add_table(rows=len(rows), cols=n)
                t.alignment = WD_TABLE_ALIGNMENT.CENTER
                for ri, row in enumerate(rows):
                    for ci, val in enumerate(row):
                        cell = t.cell(ri, ci)
                        cp = cell.paragraphs[0]
                        cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
                        add_rich(cp, val, SONG, 10.5, ri == 0)
                three_line(t)
                doc.add_paragraph()
            continue
        elif s.startswith("```"):
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                p = doc.add_paragraph()
                r = p.add_run(lines[i])
                set_font(r, CODE, 9)
                fmt(p, line15=False, after=0)
                i += 1
        elif s.startswith("> "):
            p = doc.add_paragraph()
            add_rich(p, s[2:], SONG, 10.5, False)
            fmt(p, indent=24, before=2, after=4)
        elif re.fullmatch(r"\*\*单位、作者：.+\*\*", s):
            p = doc.add_paragraph()
            add_rich(p, s, SONG, 14, True)
            fmt(p, align=WD_ALIGN_PARAGRAPH.CENTER, before=2, after=8)
        elif s.startswith("**摘要：**"):
            p = doc.add_paragraph()
            body = s[len("**摘要：**"):].strip()
            lab = p.add_run("摘要：")
            set_font(lab, HEI, 12, True)
            add_rich(p, "　" + body, SONG, 12, False)
            fmt(p, indent=24, before=0, after=3)
        elif s.startswith("**关键词：**"):
            p = doc.add_paragraph()
            body = s[len("**关键词：**"):].strip()
            lab = p.add_run("关键词：")
            set_font(lab, HEI, 12, True)
            add_rich(p, "　" + body, SONG, 12, False)
            fmt(p, indent=24, before=0, after=3)
        else:
            p = doc.add_paragraph()
            if in_ref:
                add_rich(p, s, SONG, 10.5, False)
                fmt(p, indent=24, before=0, after=2)
            else:
                add_rich(p, s, SONG, 12, False)
                fmt(p, indent=24)
        i += 1

    doc.save(str(OUT))
    n_img = sum(1 for r in doc.part.rels.values() if "image" in r.reltype)
    print(f"[docx模板版] 已生成 {OUT}，图片 {n_img} 张，段落 {len(doc.paragraphs)}，表格 {len(doc.tables)}")


if __name__ == "__main__":
    build()
