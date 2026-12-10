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
    return {
        "song": song,
        "hei": _register_one("CNHei", paths["hei"], song),
        "kai": _register_one("CNKai", paths["kai"], song),
        "fang": _register_one("CNFang", paths["fang"], song),
    }


def make_styles(fonts: dict[str, str]) -> dict[str, ParagraphStyle]:
    common = dict(textColor=colors.HexColor("#111111"), wordWrap="CJK")
    return {
        "title": ParagraphStyle("title", fontName=fonts["hei"], fontSize=18, leading=26, alignment=TA_CENTER, spaceAfter=12, **common),
        "author": ParagraphStyle("author", fontName=fonts["song"], fontSize=10.5, leading=18, alignment=TA_CENTER, spaceAfter=9, **common),
        # 正文仍为宋体小四、23 磅行距；通过收紧标题段前后距和扩大有效版心提高密度，
        # 避免用缩小正文字号换页数。
        "h1": ParagraphStyle("h1", fontName=fonts["hei"], fontSize=16, leading=23, firstLineIndent=32, spaceBefore=5, spaceAfter=2, keepWithNext=True, **common),
        "h2": ParagraphStyle("h2", fontName=fonts["song"], fontSize=15, leading=23, firstLineIndent=30, spaceBefore=3, spaceAfter=1, keepWithNext=True, **common),
        "h3": ParagraphStyle("h3", fontName=fonts["kai"], fontSize=14, leading=23, firstLineIndent=28, spaceBefore=2, spaceAfter=1, keepWithNext=True, **common),
        "h4": ParagraphStyle("h4", fontName=fonts["fang"], fontSize=12, leading=23, firstLineIndent=24, spaceBefore=0, spaceAfter=0, keepWithNext=True, **common),
        "body": ParagraphStyle("body", fontName=fonts["song"], fontSize=12, leading=23, firstLineIndent=24, alignment=TA_JUSTIFY, spaceAfter=0, **common),
        "abstract_content": ParagraphStyle("abstract_content", fontName=fonts["kai"], fontSize=10.5, leading=20, firstLineIndent=21, alignment=TA_JUSTIFY, spaceAfter=4, **common),
        "caption": ParagraphStyle("caption", fontName=fonts["song"], fontSize=10.5, leading=18, alignment=TA_CENTER, spaceBefore=4, spaceAfter=8, keepWithNext=True, **common),
        "reference": ParagraphStyle("reference", fontName=fonts["kai"], fontSize=10.5, leading=20, firstLineIndent=21, alignment=TA_JUSTIFY, spaceAfter=2, **common),
        "quote": ParagraphStyle("quote", fontName=fonts["fang"], fontSize=10.5, leading=20, leftIndent=20, rightIndent=12, textColor=colors.HexColor("#444444"), spaceAfter=5, wordWrap="CJK"),
        "code": ParagraphStyle("code", fontName=fonts["song"], fontSize=9, leading=14, leftIndent=12, rightIndent=8, backColor=colors.HexColor("#F4F6F8"), borderPadding=6, spaceAfter=6, wordWrap="CJK"),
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
    table = Table(data, colWidths=[16.5 * cm / count] * count, repeatRows=1, hAlign="CENTER")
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
    # 图片占满新版心；界面截图保持足够显示宽度，同时用高度上限避免挤出题注。
    ratio = min(17.0 * cm / image.drawWidth, 18.5 * cm / image.drawHeight)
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
            story.append(Paragraph(inline(heading), styles["h1"]))
        elif stripped.startswith("### "):
            story.append(Paragraph(inline(stripped[4:]), styles["h2"]))
        elif stripped.startswith("#### "):
            story.append(Paragraph(inline(stripped[5:]), styles["h3"]))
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
                    caption = Paragraph(inline(lines[i + 1].strip()), styles["caption"])
                    story.append(KeepTogether([image, caption]))
                    i += 1
                else:
                    story.append(image)
        elif re.fullmatch(r"\*\*(?:图|表)\d+：.+\*\*", stripped):
            story.append(Paragraph(inline(stripped), styles["caption"]))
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
        elif stripped.startswith("**摘要：**") or stripped.startswith("**关键词：**"):
            match = re.match(r"\*\*(摘要：|关键词：)\*\*(.*)", stripped)
            story.append(Paragraph(f"<font face='{fonts['fang']}' size='12'><b>{match.group(1)}</b></font>　<font face='{fonts['kai']}' size='10.5'>{inline(match.group(2))}</font>", styles["abstract_content"]))
        else:
            story.append(Paragraph(inline(stripped), styles["reference"] if in_references else styles["body"]))
        i += 1

    doc = SimpleDocTemplate(str(REPORT_PDF), pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm,
                            topMargin=1.5 * cm, bottomMargin=1.5 * cm,
                            title="高校课程任务统一管理平台设计与实现报告", author="刘梦真")

    def footer(canvas, document):
        canvas.saveState()
        canvas.setFont(fonts["song"], 9)
        canvas.setFillColor(colors.HexColor("#666666"))
        canvas.drawCentredString(A4[0] / 2, 1.0 * cm, f"第 {document.page} 页")
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print(f"[export_pdf] 已生成 {REPORT_PDF.name}；字体={fonts}")


if __name__ == "__main__":
    build()
