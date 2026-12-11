"""把 report.md 的阿拉伯编号（1 / 1.1 / 1.1.1 / 1.1.1.1）转成模板编号：
一、 / （一） / 1． / （1）。不改正文，只改标题前缀。
"""
import re
from pathlib import Path

MD = Path(__file__).resolve().parent.parent / "report.md"
CN = "一二三四五六七八九十"


def cn(n: int) -> str:
    if 1 <= n <= 10:
        return CN[n - 1]
    return str(n)


lines = MD.read_text(encoding="utf-8").splitlines()
out = []
in_code = False
numbered = False
n1 = n2 = n3 = n4 = 0

for line in lines:
    if line.strip().startswith("```"):
        in_code = not in_code
        out.append(line)
        continue
    if in_code:
        out.append(line)
        continue

    m1 = re.match(r"^## (\d+) (.+?)\s*$", line)
    if m1:
        n1 += 1
        n2 = n3 = n4 = 0
        numbered = True
        out.append(f"## {cn(n1)}、{m1.group(2)}")
        continue
    if line.startswith("## "):
        numbered = False
        out.append(line)
        continue

    if numbered:
        m4 = re.match(r"^##### \d+\.\d+\.\d+\.\d+ (.+?)\s*$", line)
        if m4:
            n4 += 1
            out.append(f"##### （{n4}）{m4.group(1)}")
            continue
        m3 = re.match(r"^#### \d+\.\d+\.\d+ (.+?)\s*$", line)
        if m3:
            n3 += 1
            n4 = 0
            out.append(f"#### {n3}．{m3.group(1)}")
            continue
        m2 = re.match(r"^### \d+\.\d+ (.+?)\s*$", line)
        if m2:
            n2 += 1
            n3 = n4 = 0
            out.append(f"### （{cn(n2)}）{m2.group(1)}")
            continue

    out.append(line)

MD.write_text("\n".join(out) + "\n", encoding="utf-8")
print(f"[编号转换] 完成：{n1} 个一级标题 -> 一、/（一）/1．/（1）")
