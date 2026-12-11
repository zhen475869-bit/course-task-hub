"""按《论文格式规范》把 report.md 导出为可编辑的 report.docx。

规范要点：A4；左右边距 2.6cm、上下 3cm；页码右下角；
题目二号黑体居中加粗；作者四号楷体居中；正文五号宋体、首行缩进两字符、1.5 倍行距；
一至四级标题为四号/小四/五号/五号（前三者加粗、顶格）；图题五号居下、表题五号加粗居上；
参考文献条目小五宋体。英文与数字统一 Times New Roman。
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
REPORT_DOCX = ROOT / "report.docx"

SONG, HEI, KAI, CODE = "宋体", "黑体", "楷体", "Consolas"


def set_font(run, cn: str, size: float, bold: bool = False) -> None:
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor(0, 0, 0)
    run.font.name = "Times New Roman"
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.get_or_add_rFonts()
    rfonts.set(qn("w:eastAsia"), cn)
    rfonts.set(qn("w:ascii"), "Times New Roman")
    rfonts.set(qn("w:hAnsi"), "Times New Roman")


def para_format(p, *, align=None, first_indent=None, line15=True, before=0, after=0):
    pf = p.paragraph_format
    if align is not None:
        p.alignment = align
    if first_indent is not None:
        pf.first_line_indent = Pt(first_indent)
    if line15:
        pf.line_spacing_rule = WD_LINE_SPACING.ONE_POINT_FIVE
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)


LINK_RE = re.compile(r"\[(.+?)\]\((.+?)\)")


def clean(text: str) -> str:
    return LINK_RE.sub(r"\1", text)


def add_rich(p, text: str, cn: str, size: float, bold_default: bool = False) -> None:
    text = clean(text)
    for part in re.split(r"(\*\*.+?\*\*)", text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            run = p.add_run(part[2:-2])
            set_font(run, cn, size, True)
        else:
            run = p.add_run(part)
            set_font(run, cn, size, bold_default)


def add_page_number(section) -> None:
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


def three_line(table) -> None:
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge, sz, val in (
        ("top", "12", "single"),
        ("bottom", "12", "single"),
        ("insideH", "4", "single"),
        ("left", "0", "none"),
        ("right", "0", "none"),
        ("insideV", "0", "none"),
    ):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), val)
        el.set(qn("w:sz"), sz)
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "000000")
        borders.append(el)
    tbl_pr.append(borders)


def add_image(doc, path: Path) -> None:
    try:
        from PIL import Image as PILImage

        iw, ih = PILImage.open(path).size
        w_cm = 15.8
        h_cm = w_cm * ih / iw
        if h_cm > 17.0:
            h_cm = 17.0
            w_cm = h_cm * iw / ih
    except Exception:
        w_cm = 15.8
    doc.add_picture(str(path), width=Cm(w_cm))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER


def build() -> None:
    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.left_margin = section.right_margin = Cm(2.6)
    section.top_margin = section.bottom_margin = Cm(3)
    add_page_number(section)

    lines = REPORT_MD.read_text(encoding="utf-8").splitlines()
    in_references = False
    i = 0
    while i < len(lines):
        s = lines[i].strip()
        if not s or s == "---":
            i += 1
            continue

        if s.startswith("# "):
            p = doc.add_paragraph()
            add_rich(p, s[2:], HEI, 22, True)
            para_format(p, align=WD_ALIGN_PARAGRAPH.CENTER, line15=False, before=0, after=14)
        elif s.startswith("## "):
            heading = s[3:]
            in_references = heading.startswith("参考文献")
            p = doc.add_paragraph()
            add_rich(p, heading, SONG, 10.5 if in_references else 14, True)
            para_format(p, line15=False, before=8 if not in_references else 6, after=4)
        elif s.startswith("### "):
            p = doc.add_paragraph()
            add_rich(p, s[4:], SONG, 12, True)
            para_format(p, line15=False, before=5, after=3)
        elif s.startswith("#### "):
            p = doc.add_paragraph()
            add_rich(p, s[5:], SONG, 10.5, True)
            para_format(p, line15=False, before=3, after=2)
        elif s.startswith("##### "):
            p = doc.add_paragraph()
            add_rich(p, s[6:], SONG, 10.5, False)
            para_format(p, line15=False, before=2, after=1)
        elif s.startswith("!["):
            m = re.match(r"!\[(.*?)\]\((.+?)\)", s)
            if m:
                path = ROOT / m.group(2)
                if path.exists():
                    add_image(doc, path)
                if i + 1 < len(lines) and re.fullmatch(r"\*\*图\d+：.+\*\*", lines[i + 1].strip()):
                    cap = doc.add_paragraph()
                    add_rich(cap, lines[i + 1].strip(), SONG, 10.5, False)
                    para_format(cap, align=WD_ALIGN_PARAGRAPH.CENTER, line15=False, before=3, after=8)
                    i += 1
        elif re.fullmatch(r"\*\*表\d+：.+\*\*", s):
            cap = doc.add_paragraph()
            add_rich(cap, s, SONG, 10.5, True)
            para_format(cap, align=WD_ALIGN_PARAGRAPH.CENTER, line15=False, before=6, after=3)
        elif re.fullmatch(r"\*\*图\d+：.+\*\*", s):
            cap = doc.add_paragraph()
            add_rich(cap, s, SONG, 10.5, False)
            para_format(cap, align=WD_ALIGN_PARAGRAPH.CENTER, line15=False, before=3, after=8)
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
                table = doc.add_table(rows=len(rows), cols=n)
                table.alignment = WD_TABLE_ALIGNMENT.CENTER
                for r_idx, row in enumerate(rows):
                    for c_idx, val in enumerate(row):
                        cell = table.cell(r_idx, c_idx)
                        p = cell.paragraphs[0]
                        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                        add_rich(p, val, SONG, 9, r_idx == 0)
                        if r_idx == 0:
                            for run in p.runs:
                                run.font.bold = True
                three_line(table)
                doc.add_paragraph()
            continue
        elif s.startswith("```"):
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                p = doc.add_paragraph()
                run = p.add_run(lines[i])
                set_font(run, CODE, 9)
                para_format(p, line15=False, after=0)
                i += 1
        elif s.startswith("> "):
            p = doc.add_paragraph()
            add_rich(p, s[2:], SONG, 9, False)
            para_format(p, line15=False, before=2, after=4)
        elif re.fullmatch(r"\*\*单位、作者：.+\*\*", s):
            p = doc.add_paragraph()
            add_rich(p, s, KAI, 14, False)
            para_format(p, align=WD_ALIGN_PARAGRAPH.CENTER, line15=False, before=2, after=8)
        elif s.startswith("**摘要：**"):
            p = doc.add_paragraph()
            body = s[len("**摘要：**"):].strip()
            label = p.add_run("摘要：")
            set_font(label, HEI, 9, True)
            add_rich(p, "　" + body, SONG, 9, False)
            para_format(p, first_indent=18, line15=False, after=3)
        elif s.startswith("**关键词：**"):
            p = doc.add_paragraph()
            body = s[len("**关键词：**"):].strip()
            label = p.add_run("关键词：")
            set_font(label, HEI, 9, True)
            add_rich(p, "　" + body, KAI, 9, False)
            para_format(p, first_indent=18, line15=False, after=3)
        else:
            p = doc.add_paragraph()
            if in_references:
                add_rich(p, s, SONG, 9, False)
                para_format(p, first_indent=18, line15=False, after=2)
            else:
                add_rich(p, s, SONG, 10.5, False)
                para_format(p, first_indent=21)
        i += 1

    doc.save(str(REPORT_DOCX))
    print(f"[export_docx] 已生成 {REPORT_DOCX.name}")


if __name__ == "__main__":
    build()
