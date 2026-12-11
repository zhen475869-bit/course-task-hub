"""按《信息科学概论》模板规范，把 report.docx 转成 inline-style 的完整 HTML。

规则（来自模板 + 用户要求）：
- 中文宋体 SimSun、标题黑体 SimHei，英文/数字 Times New Roman；
- 正文 12pt、行距 150%、首行缩进 2 字符（text-indent:24pt; mso-char-indent-count:2.0）；
- 一级标题 16pt 黑体加粗居中；二级 14pt 宋体加粗；三级 12pt 宋体加粗；四级 12pt 宋体；
- 图题/表题 10.5pt 宋体居中；表格三线表；
- 所有段落显式设置 margin；空行用空段落；图片 base64 内联保证单文件；
- 不改原文内容，只套排版。
"""
from __future__ import annotations

import base64
import os
import re
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.table import Table

LITE = os.environ.get("HTML_LITE") == "1"
DOCX = Path(r"C:\Users\LMZ\Desktop\大二期末\大数据Python期末作业\学号待替换_姓名待替换_课程任务统一管理平台\report.docx")
OUT = (
    Path(r"C:\Users\LMZ\Desktop\report_formatted.html")
    if LITE
    else Path(r"C:\Users\LMZ\WorkBuddy\2026-12-08-21-36-13\course_task_hub\report_formatted.html")
)

CN = "Times New Roman, SimSun, 宋体, serif"
CN_HEI = "Times New Roman, SimHei, 黑体, sans-serif"

doc = Document(str(DOCX))

H1234 = re.compile(r"^(\d+)(?:\.(\d+))?(?:\.(\d+))?(?:\.(\d+))?\s+\S")


def para_runs(p_el):
    """返回 [(text, bold)]，跳过图片 run。"""
    out = []
    for r in p_el.findall(qn("w:r")):
        txt = "".join(t.text or "" for t in r.findall(qn("w:t")))
        if not txt:
            continue
        rpr = r.find(qn("w:rPr"))
        bold = False
        if rpr is not None:
            b = rpr.find(qn("w:b"))
            if b is not None and b.get(qn("w:val")) not in ("0", "false"):
                bold = True
        out.append((txt, bold))
    return out


def para_size(p_el):
    sizes = []
    for r in p_el.findall(qn("w:r")):
        rpr = r.find(qn("w:rPr"))
        if rpr is not None:
            sz = rpr.find(qn("w:sz"))
            if sz is not None:
                try:
                    sizes.append(int(sz.get(qn("w:val"))) / 2)
                except Exception:
                    pass
    return max(sizes) if sizes else 10.5


def images_of(p_el):
    imgs = []
    for blip in p_el.findall(".//" + qn("a:blip")):
        rid = blip.get(qn("r:embed"))
        if not rid:
            continue
        try:
            part = doc.part.related_parts[rid]
            ext = part.partname.ext.lstrip(".").lower()
            if ext == "jpg":
                ext = "jpeg"
            b64 = base64.b64encode(part.blob).decode("ascii")
            imgs.append(f"data:image/{ext};base64,{b64}")
        except Exception:
            pass
    return imgs


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def runs_html(runs, base_font=CN, base_size=12, base_bold=False):
    if not runs:
        return ""
    parts = []
    for txt, bold in runs:
        st = f"font-family:{base_font};font-size:{base_size}pt;"
        if bold or base_bold:
            st += "font-weight:bold;"
        parts.append(f'<span style="{st}">{esc(txt)}</span>')
    return "".join(parts)


BODY = "margin:0;line-height:150%;text-align:justify;text-indent:24pt;mso-char-indent-count:2.0;"
H1 = "margin:15.6pt 0 15.6pt 0;line-height:150%;text-align:center;"
H2 = "margin:6pt 0 3pt 0;line-height:150%;text-indent:28pt;"
H3 = "margin:3pt 0 2pt 0;line-height:150%;text-indent:24pt;"
H4 = "margin:2pt 0 1pt 0;line-height:150%;text-indent:24pt;"
CAP = "margin:6pt 0 6pt 0;line-height:150%;text-align:center;"
TITLE = "margin:0 0 14pt 0;line-height:150%;text-align:center;"
AUTHOR = "margin:0 0 8pt 0;line-height:150%;text-align:center;"
BLANK = "margin:0;line-height:150%;"

html_parts = []
body = doc.element.body
in_ref = False

for child in body.iterchildren():
    if child.tag == qn("w:p"):
        has_img = child.find(".//" + qn("a:blip")) is not None
        if has_img:
            if LITE:
                # 精简模式：不内联图片，直接跳过图片段落，仅保留其后的图题文字
                continue
            for src in images_of(child):
                html_parts.append(
                    f'<p style="margin:6pt 0;line-height:150%;text-align:center;">'
                    f'<img src="{src}" style="max-width:100%;width:15.8cm;" /></p>'
                )
            continue
        runs = para_runs(child)
        text = "".join(t for t, _ in runs).strip()
        if not text:
            html_parts.append(f'<p style="{BLANK}">&nbsp;</p>')
            continue
        size = para_size(child)
        bold_any = any(b for _, b in runs)

        if text.startswith("单位、作者"):
            html_parts.append(f'<p style="{AUTHOR}">{runs_html(runs, CN, 14, True)}</p>')
            continue
        if text.startswith("摘要：") or text.startswith("关键词："):
            html_parts.append(f'<p style="{BODY}">{runs_html(runs, CN, 12)}</p>')
            continue
        if text.startswith("参考文献"):
            in_ref = True
            html_parts.append(f'<p style="{H1}"><span style="font-family:{CN_HEI};font-size:16pt;font-weight:bold;">{esc(text)}</span></p>')
            continue
        if re.match(r"^图\d+：", text) or re.match(r"^表\d+：", text):
            html_parts.append(f'<p style="{CAP}">{runs_html(runs, CN, 10.5)}</p>')
            continue

        m = H1234.match(text)
        if size >= 20:
            html_parts.append(f'<p style="{TITLE}"><span style="font-family:{CN_HEI};font-size:22pt;font-weight:bold;">{esc(text)}</span></p>')
            continue
        if size >= 13.5 and bold_any:
            html_parts.append(f'<p style="{H1}"><span style="font-family:{CN_HEI};font-size:16pt;font-weight:bold;">{esc(text)}</span></p>')
            continue
        if size >= 11.5 and bold_any:
            html_parts.append(f'<p style="{H2}">{runs_html(runs, CN, 14, True)}</p>')
            continue
        if bold_any and m and m.group(4) is None and m.group(3):
            html_parts.append(f'<p style="{H3}">{runs_html(runs, CN, 12, True)}</p>')
            continue
        if (not bold_any) and m and m.group(4):
            html_parts.append(f'<p style="{H4}">{runs_html(runs, CN, 12, False)}</p>')
            continue
        if bold_any and m and m.group(2) is None:
            html_parts.append(f'<p style="{H3}">{runs_html(runs, CN, 12, True)}</p>')
            continue

        style = "margin:0 0 0 0;line-height:150%;text-align:justify;"
        if in_ref:
            style += "text-indent:24pt;mso-char-indent-count:2.0;"
        else:
            style += "text-indent:24pt;mso-char-indent-count:2.0;"
        html_parts.append(f'<p style="{style}">{runs_html(runs, CN, 12)}</p>')

    elif child.tag == qn("w:tbl"):
        tbl = Table(child, doc)
        rows_html = []
        for ri, row in enumerate(tbl.rows):
            cells = []
            for cell in row.cells:
                ct = cell.text.strip()
                if ri == 0:
                    cells.append(
                        f'<td style="border-top:1.5pt solid #000;border-bottom:0.75pt solid #000;'
                        f'padding:3pt 5pt;font-family:{CN};font-size:10.5pt;font-weight:bold;text-align:center;">{esc(ct)}</td>'
                    )
                else:
                    cells.append(
                        f'<td style="border-bottom:0.5pt solid #000;padding:3pt 5pt;'
                        f'font-family:{CN};font-size:10.5pt;text-align:center;">{esc(ct)}</td>'
                    )
            rows_html.append("<tr>" + "".join(cells) + "</tr>")
        html_parts.append(
            '<table style="border-collapse:collapse;width:100%;margin:6pt 0;line-height:150%;">'
            + "".join(rows_html) + "</table>"
        )
        html_parts.append(f'<p style="{BLANK}">&nbsp;</p>')

html = (
    '<!DOCTYPE html>\n<html lang="zh-CN">\n<head>\n<meta charset="utf-8" />\n'
    '<meta name="viewport" content="width=device-width, initial-scale=1" />\n'
    '<title>高校课程任务统一管理平台设计与实现报告</title>\n</head>\n'
    '<body style="margin:0;padding:2.6cm 2.6cm;background:#ffffff;">\n'
    '<div style="max-width:15.8cm;margin:0 auto;font-family:'
    + CN
    + ';font-size:12pt;line-height:150%;color:#000;">\n'
    + "\n".join(html_parts)
    + "\n</div>\n</body>\n</html>\n"
)

OUT.write_text(html, encoding="utf-8")
print(f"[export_html] 已生成 {OUT.name}，HTML 段落数约 {len(html_parts)}，文件大小 {len(html)/1024:.0f} KB")
