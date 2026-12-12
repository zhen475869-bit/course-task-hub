"""从本项目的 Markdown 报告排版 Word。可选安装 LibreOffice 导出 PDF。"""

import re, shutil, subprocess, tempfile
from pathlib import Path
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from config import ROOT

ink = "173450"
accent = "08776E"
text = "253D51"
gray = "4D6679"


def font(run, size, color=text, bold=False):
    run.font.name = "Calibri"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), "Noto Sans CJK SC")
    run.bold = bold
    run.font.size = Pt(size)
    run.font.color.rgb = RGBColor.from_string(color)
    return run


def border(p):
    rule = OxmlElement("w:pBdr")
    edge = OxmlElement("w:bottom")
    for k, v in dict(val="single", sz="10", color="16877F", space="6").items():
        edge.set(qn("w:" + k), v)
    rule.append(edge)
    p._p.get_or_add_pPr().append(rule)


def link(p, title, url):
    el = OxmlElement("w:hyperlink")
    el.set(qn("r:id"), p.part.relate_to(url, RT.HYPERLINK, is_external=True))
    run = font(p.add_run(title), 9, accent)
    run.underline = True
    el.append(run._r)
    p._p.append(el)


def make():
    d = Document()
    d.core_properties.title = "高校课程任务统一管理平台"
    d.core_properties.author = "刘梦真"
    sec = d.sections[0]
    sec.page_width = Cm(21)
    sec.page_height = Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.05)
    sec.top_margin = Cm(2.15)
    sec.bottom_margin = Cm(1.85)
    sec.header_distance = Cm(0.98)
    sec.footer_distance = Cm(0.85)
    head = sec.header.paragraphs[0]
    font(
        head.add_run(
            "中南财经政法大学       /       课程设计                                              大数据分析语言 Python      ·      2026 秋"
        ),
        9,
        gray,
        True,
    )
    border(head)
    f = sec.footer.paragraphs[0]
    f.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    font(f.add_run("高校课程任务统一管理平台      /      "), 9, gray)
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    f._p.append(field)

    def add(content, size=12, color=text, bold=False, space=0, after=8, height=21):
        p = d.add_paragraph()
        fmt = p.paragraph_format
        fmt.line_spacing = Pt(height)
        fmt.space_before = Pt(space)
        fmt.space_after = Pt(after)
        fmt.widow_control = True
        font(p.add_run(content), size, color, bold)
        return p

    for block in (ROOT / "report.md").read_text(encoding="utf-8").strip().split("\n\n"):
        if block.startswith("# "):
            add("课 程 设 计 报 告     /     校 园 教 学", 11, accent, True, 10, 10)
            add(block[2:], 28, ink, True, 0, 13, 42)
        elif block.startswith("## "):
            n, name = block[3:].split("　", 1)
            p = add("", space=0, after=14, height=32)
            p.paragraph_format.page_break_before = True
            font(p.add_run(n + "  /  "), 15, accent, True)
            font(p.add_run(name), 19, ink, True)
        elif block.startswith("### "):
            add(
                block[4:], 14, accent, True, 8, 5, 23
            ).paragraph_format.keep_with_next = True
        elif block.startswith("!["):
            caption, path = re.fullmatch(r"!\[(.+)\]\(([^)]+)\)", block).groups()
            p = d.add_paragraph()
            p.paragraph_format.keep_with_next = True
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.add_run().add_picture(str(ROOT / path), width=Cm(16.5))
            add(caption, 9, gray, after=8, height=14)
        elif block.startswith("["):
            p = add(block, 9.5, gray, after=4, height=15)
            if block.startswith("[1]"):
                link(
                    p,
                    "  考表通知",
                    "https://jwc.zuel.edu.cn/2026/1204/c18411a449397/page.htm",
                )
            if block.startswith("[2]"):
                link(
                    p,
                    "  体育部通知",
                    "https://tyb.zuel.edu.cn/2026/1207/c1890a449633/pagem.htm",
                )
        elif block.startswith(("中南财经政法大学　", "刘梦真　")):
            add(block, 10.5, gray, after=6)
        else:
            add(block)
    return d


def main():
    target = ROOT / "report.docx"
    if (ROOT / "~$report.docx").exists() or (ROOT / ".~lock.report.docx#").exists():
        raise SystemExit("请先关闭正在编辑的 report.docx。")
    with tempfile.TemporaryDirectory(dir=ROOT) as directory:
        temp = Path(directory) / target.name
        make().save(temp)
        try:
            temp.replace(target)
        except PermissionError:
            raise SystemExit("请关闭 Word 后再导出。")
    if shutil.which("soffice"):
        subprocess.run(
            [
                "soffice",
                "--headless",
                "--convert-to",
                "pdf",
                "--outdir",
                str(ROOT),
                str(target),
            ],
            check=True,
        )
    else:
        print("Word 已生成，可使用 Word 导出 PDF。")


if __name__ == "__main__":
    main()
