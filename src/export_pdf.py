"""按课程论文规范把 report.md 导出为 report.pdf。"""
from __future__ import annotations

import html
import os
import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from config import ROOT

REPORT_MD = ROOT / "report.md"
REPORT_PDF = ROOT / "report.pdf"


def _font_paths() -> dict[str, list[Path | None]]:
    font_dir = Path(os.environ.get("WINDIR", "")) / "Fonts"
    custom = Path(os.environ["CN_FONT_FILE"]) if os.getenv("CN_FONT_FILE") else None
    return {
        "song": [font_dir / "simsun.ttc", font_dir / "simsunb.ttf", custom],
        "hei": [font_dir / "simhei.ttf", font_dir / "msyhbd.ttc", font_dir / "msyh.ttc", custom],
        "kai": [font_dir / "simkai.ttf", font_dir / "STKAITI.TTF", font_dir / "simsun.ttc", custom],
        "fang": [font_dir / "simfang.ttf", font_dir / "STFANGSO.TTF", font_dir / "simsun.ttc", custom],
    }


def _register_one(alias: str, candidates: list[Path | None], fallback: str | None = None) -> str:
    for path in candidates:
        if path and path.exists():
            try:
                pdfmetrics.registerFont(TTFont(alias, str(path)))
                return alias
            except Exception:
                continue
    if fallback:
        return fallback
    raise RuntimeError(f"未找到可嵌入的中文字体：{alias}。可设置 CN_FONT_FILE 指向中文 TrueType 字体。")


def register_fonts() -> dict[str, str]:
    paths = _font_paths()
    song = _register_one("CNSong", paths["song"])
    hei = _register_one("CNHei", paths["hei"], song)
    kai = _register_one("CNKai", paths["kai"], song)
    # 让 <b> 在宋体文本中映射到黑体，近似「宋体加粗」，保证标题粗细可见。
    try:
        pdfmetrics.registerFontFamily(song, normal=song, bold=hei, italic=song, boldItalic=hei)
    except Exception:
        pass
    return {
        "song": song,
        "hei": hei,
        "kai": kai,
        "fang": _register_one("CNFang", paths["fang"], song),
    }


def make_styles(fonts: dict[str, str]) -> dict[str, ParagraphStyle]:
    # 严格按《论文格式规范》：题目二号黑体、作者四号楷体、正文五号宋体1.5倍行距、
    # 一至四级标题分别为四号/小四/五号/五号（前三者加粗、顶格），图题五号在下方、
    # 表题五号加粗在上方、参考文献条目小五宋体。
    common = dict(textColor=colors.HexColor("#000000"), wordWrap="CJK")
    return {
        "title": ParagraphStyle("title", fontName=fonts["hei"], fontSize=22, leading=32, alignment=TA_CENTER, spaceAfter=14, **common),
        "author": ParagraphStyle("author", fontName=fonts["kai"], fontSize=14, leading=22, alignment=TA_CENTER, spaceAfter=8, **common),
        "abstract": ParagraphStyle("abstract", fontName=fonts["song"], fontSize=9, leading=14, firstLineIndent=18, alignment=TA_JUSTIFY, spaceAfter=3, **common),
        "h1": ParagraphStyle("h1", fontName=fonts["song"], fontSize=14, leading=21, spaceBefore=8, spaceAfter=4, keepWithNext=True, **common),
        "h2": ParagraphStyle("h2", fontName=fonts["song"], fontSize=12, leading=18, spaceBefore=5, spaceAfter=3, keepWithNext=True, **common),
        "h3": ParagraphStyle("h3", fontName=fonts["song"], fontSize=10.5, leading=16, spaceBefore=3, spaceAfter=2, keepWithNext=True, **common),
        "h4": ParagraphStyle("h4", fontName=fonts["song"], fontSize=10.5, leading=16, spaceBefore=2, spaceAfter=1, keepWithNext=True, **common),
        "body": ParagraphStyle("body", fontName=fonts["song"], fontSize=10.5, leading=16, firstLineIndent=21, alignment=TA_JUSTIFY, spaceAfter=0, **common),
        "fig_caption": ParagraphStyle("fig_caption", fontName=fonts["song"], fontSize=10.5, leading=16, alignment=TA_CENTER, spaceBefore=3, spaceAfter=8, **common),
        "tab_caption": ParagraphStyle("tab_caption", fontName=fonts["song"], fontSize=10.5, leading=16, alignment=TA_CENTER, spaceBefore=6, spaceAfter=3, keepWithNext=True, **common),
        "reference": ParagraphStyle("reference", fontName=fonts["song"], fontSize=9, leading=14, firstLineIndent=18, alignment=TA_JUSTIFY, spaceAfter=2, **common),
        "quote": ParagraphStyle("quote", fontName=fonts["song"], fontSize=9, leading=14, leftIndent=18, rightIndent=10, textColor=colors.HexColor("#333333"), spaceAfter=4, wordWrap="CJK"),
        "code": ParagraphStyle("code", fontName=fonts["song"], fontSize=9, leading=13, leftIndent=12, rightIndent=8, backColor=colors.HexColor("#F2F4F6"), borderPadding=5, spaceAfter=5, wordWrap="CJK"),
    }


def inline(text: str) -> str:
    tokens: list[tuple[str, str]] = []

    def stash(value: str) -> str:
        key = f"@@TOKEN{len(tokens)}@@"
        tokens.append((key, value))
        return key

    text = re.sub(r"`(.+?)`", lambda m: stash(f"<font face='CNSong'>{html.escape(m.group(1))}</font>"), text)
    text = re.sub(r"\[(.+?)\]\((.+?)\)", lambda m: stash(html.escape(m.group(1))), text)
    text = html.escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    for key, value in tokens:
        text = text.replace(key, value)
    return text.replace("&lt;br&gt;", "<br/>")


def parse_table(lines: list[str], start: int, fonts: dict[str, str]) -> tuple[Table | None, int]:
    rows: list[list[str]] = []
    i = start
    while i < len(lines) and lines[i].strip().startswith("|"):
        cells = [cell.strip() for cell in lines[i].strip().strip("|").split("|")]
        if not all(re.fullmatch(r":?-{2,}:?", cell) for cell in cells):
            rows.append(cells)
        i += 1
    if not rows:
        return None, i
    count = max(map(len, rows))
    rows = [row + [""] * (count - len(row)) for row in rows]
    cell = ParagraphStyle("table-cell", fontName=fonts["song"], fontSize=10.5, leading=16, alignment=TA_CENTER, wordWrap="CJK")
    head = ParagraphStyle("table-head", parent=cell, fontName=fonts["hei"])
    data = [[Paragraph(inline(value), head if r == 0 else cell) for value in row] for r, row in enumerate(rows)]
    table = Table(data, colWidths=[15.8 * cm / count] * count, repeatRows=1, hAlign="CENTER")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EAF0F4")),
        ("GRID", (0, 0), (-1, -1), 0.45, colors.HexColor("#8A949E")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return table, i


def _scaled_image(path: Path) -> Image:
    image = Image(str(path))
    # 版心宽 21 - 2.6*2 = 15.8cm，高度上限避免挤出题注。
    ratio = min(15.8 * cm / image.drawWidth, 17.0 * cm / image.drawHeight)
    image.drawWidth *= ratio
    image.drawHeight *= ratio
    image.hAlign = "CENTER"
    return image


def build() -> None:
    fonts = register_fonts()
    styles = make_styles(fonts)
    lines = REPORT_MD.read_text(encoding="utf-8").splitlines()
    story: list = []
    in_references = False
    i = 0
    while i < len(lines):
        stripped = lines[i].strip()
        if not stripped or stripped == "---":
            i += 1
            continue
        if stripped.startswith("# "):
            story.append(Paragraph(inline(stripped[2:]), styles["title"]))
        elif stripped.startswith("## "):
            heading = stripped[3:]
            in_references = heading.startswith("参考文献")
            # 参考文献标题按规范为五号宋体加粗；其余一级标题为四号宋体加粗。
            style = styles["h3"] if in_references else styles["h1"]
            story.append(Paragraph(f"<b>{inline(heading)}</b>", style))
        elif stripped.startswith("### "):
            story.append(Paragraph(f"<b>{inline(stripped[4:])}</b>", styles["h2"]))
        elif stripped.startswith("#### "):
            story.append(Paragraph(f"<b>{inline(stripped[5:])}</b>", styles["h3"]))
        elif stripped.startswith("##### "):
            story.append(Paragraph(inline(stripped[6:]), styles["h4"]))
        elif stripped.startswith("!["):
            match = re.match(r"!\[(.*?)\]\((.+?)\)", stripped)
            if match:
                path = ROOT / match.group(2)
                if not path.exists():
                    raise FileNotFoundError(f"报告图片不存在：{match.group(2)}")
                image = _scaled_image(path)
                if i + 1 < len(lines) and re.fullmatch(r"\*\*图\d+：.+\*\*", lines[i + 1].strip()):
                    caption = Paragraph(inline(lines[i + 1].strip()), styles["fig_caption"])
                    story.append(KeepTogether([image, caption]))
                    i += 1
                else:
                    story.append(image)
        elif re.fullmatch(r"\*\*表\d+：.+\*\*", stripped):
            # 表题五号宋体加粗、居中、列于表上。
            story.append(Paragraph(f"<b>{inline(stripped)}</b>", styles["tab_caption"]))
        elif re.fullmatch(r"\*\*图\d+：.+\*\*", stripped):
            story.append(Paragraph(inline(stripped), styles["fig_caption"]))
        elif stripped.startswith("|"):
            table, i = parse_table(lines, i, fonts)
            if table:
                story.extend([table, Spacer(1, 6)])
            continue
        elif stripped.startswith("```"):
            code: list[str] = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            story.append(Paragraph("<br/>".join(html.escape(row).replace(" ", "&nbsp;") for row in code), styles["code"]))
        elif stripped.startswith("> "):
            story.append(Paragraph(inline(stripped[2:]), styles["quote"]))
        elif re.fullmatch(r"\*\*单位、作者：.+\*\*", stripped):
            story.append(Paragraph(inline(stripped), styles["author"]))
        elif stripped.startswith("**摘要：**"):
            body = stripped[len("**摘要：**"):].strip()
            story.append(Paragraph(f"<font face='{fonts['hei']}'><b>摘要：</b></font>　{inline(body)}", styles["abstract"]))
        elif stripped.startswith("**关键词：**"):
            body = stripped[len("**关键词：**"):].strip()
            story.append(Paragraph(f"<font face='{fonts['hei']}'><b>关键词：</b></font>　<font face='{fonts['kai']}'>{inline(body)}</font>", styles["abstract"]))
        else:
            story.append(Paragraph(inline(stripped), styles["reference"] if in_references else styles["body"]))
        i += 1

    # 页面：A4，左右边距 2.6cm、上下 3cm，页码右下角。
    doc = SimpleDocTemplate(str(REPORT_PDF), pagesize=A4, leftMargin=2.6 * cm, rightMargin=2.6 * cm,
                            topMargin=3.0 * cm, bottomMargin=3.0 * cm,
                            title="高校课程任务统一管理平台设计与实现报告", author="刘梦真")

    def footer(canvas, document):
        canvas.saveState()
        canvas.setFont(fonts["song"], 9)
        canvas.setFillColor(colors.HexColor("#000000"))
        canvas.drawRightString(A4[0] - 2.6 * cm, 1.5 * cm, str(document.page))
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print(f"[export_pdf] 已生成 {REPORT_PDF.name}；字体={fonts}")


if __name__ == "__main__":
    build()
