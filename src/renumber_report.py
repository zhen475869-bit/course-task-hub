"""把 report.md 的标题编号从「一、/（一）/1./（1）」改成「1 / 1.1 / 1.1.1 / 1.1.1.1」。

只改标题行的文字前缀，保持 markdown 层级（##/###/####/#####）不变，
代码块内的 # 不动。参考文献、附录等不以中文序号开头的一级标题不参与编号。
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MD = ROOT / "report.md"

CN_NUM = "一二三四五六七八九十"
H1_RE = re.compile(rf"^##\s+([{CN_NUM}]+)、\s*(.+?)\s*$")
H2_RE = re.compile(rf"^###\s+（([{CN_NUM}]+)）\s*(.+?)\s*$")
H3_RE = re.compile(r"^####\s+(\d+)\.\s*(.+?)\s*$")
H4_RE = re.compile(r"^#####\s+（(\d+)）\s*(.+?)\s*$")


def main() -> None:
    lines = MD.read_text(encoding="utf-8").splitlines()
    out: list[str] = []
    in_code = False
    numbered = False  # 当前是否处于需要编号的章节
    n1 = n2 = n3 = n4 = 0
    for line in lines:
        if line.strip().startswith("```"):
            in_code = not in_code
            out.append(line)
            continue
        if in_code:
            out.append(line)
            continue

        m1 = H1_RE.match(line)
        if m1:
            n1 += 1
            n2 = n3 = n4 = 0
            numbered = True
            out.append(f"## {n1} {m1.group(2)}")
            continue
        if line.startswith("## "):
            # 参考文献 / 附录：不编号，后续子标题也不编号
            numbered = False
            out.append(line)
            continue

        if numbered:
            m2 = H2_RE.match(line)
            if m2:
                n2 += 1
                n3 = n4 = 0
                out.append(f"### {n1}.{n2} {m2.group(2)}")
                continue
            m3 = H3_RE.match(line)
            if m3:
                n3 += 1
                n4 = 0
                out.append(f"#### {n1}.{n2}.{n3} {m3.group(2)}")
                continue
            m4 = H4_RE.match(line)
            if m4:
                n4 += 1
                out.append(f"##### {n1}.{n2}.{n3}.{n4} {m4.group(2)}")
                continue

        out.append(line)

    MD.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"[renumber] 完成：{n1} 个一级标题已重编号")


if __name__ == "__main__":
    main()
