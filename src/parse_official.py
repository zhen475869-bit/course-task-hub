"""解析本科生院官方期末考试时间 PDF，清洗为结构化真实考表。

PDF 每行结构（空格分隔）：
    开课单位 课程编号 课程名称 课序号 任课教师 考试时间
其中课程名称可能含空格与括号，任课教师可能含逗号、换行拆分。
解析策略：用正则从行尾锁定「日期 + 时间段」，从行首锁定「单位 + 课程编号」，
中间部分按「课序号」切分出课程名与教师。
"""
import re
import sys
from datetime import datetime

import pypdf
import pandas as pd

from config import OFFICIAL_PDF, REAL_EXAMS_CSV, DATA_PROCESSED

# 行尾：2027-01-11 10:30-12:30
RE_TIME = re.compile(r"(\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2})-(\d{2}:\d{2})\s*$")
# 行首：开课单位 + 课程编号（字母+数字）
RE_HEAD = re.compile(r"^(\S+?)\s+([A-Z]\d{6,8})\s+(.+)$")
# 行首的课序号：出现在课程名之后的独立数字
RE_SEQ = re.compile(r"\s+(\d{1,3})\s")
# 页脚
RE_FOOTER = re.compile(r"第\s*\d+\s*页\s*共\s*\d+\s*页")

# 已知开课单位（用于校验行首切分是否合理）
KNOWN_COLLEGES = {
    "马克思主义学院", "哲学院", "经济学院", "财政税务学院", "法学院",
    "刑事司法学院", "外国语学院", "新闻与文化传播学院", "工商管理学院",
    "会计学院", "公共管理学院", "信息工程学院", "统计与数学学院",
    "金融学院", "知识产权学院", "文澜学院", "体育部", "艺术学院",
    "马克思主义学院", "国际教育学院", "继续教育学院",
}


def _clean(text: str) -> str:
    """规范化空白与易混字符。"""
    text = text.replace("\u3000", " ").replace("\xa0", " ")
    return re.sub(r"\s+", " ", text).strip()


def parse_pdf(pdf_path=OFFICIAL_PDF) -> list[dict]:
    """解析 PDF，返回原始记录列表（尚未转为 Task）。"""
    if not pdf_path.exists():
        raise FileNotFoundError(f"未找到官方考表：{pdf_path.name}")
    reader = pypdf.PdfReader(str(pdf_path))
    records = []
    empty_pages = 0
    for page in reader.pages:
        text = page.extract_text()
        if not text:
            empty_pages += 1
            continue
        for raw_line in text.splitlines():
            line = _clean(raw_line)
            if not line or "开课单位" in line or "拟安排表" in line:
                continue
            if RE_FOOTER.search(line):
                continue
            m_time = RE_TIME.search(line)
            if not m_time:
                continue
            date, start, end = m_time.groups()
            head_part = line[: m_time.start()].strip()
            m_head = RE_HEAD.match(head_part)
            if not m_head:
                continue
            college, code, rest = m_head.groups()
            # 若单位不在已知集合且较短，可能是换行的教师名残留，跳过
            if college not in KNOWN_COLLEGES and len(college) <= 1:
                continue
            rest = rest.strip()
            # 找课序号：取最后一个独立的 1-3 位数字作为课序号。
            # 关键：在 padded 上查找，也必须用 padded 切片，否则教师名首字会被吃掉。
            padded = " " + rest
            seq_matches = list(RE_SEQ.finditer(padded))
            if not seq_matches:
                continue
            seq_match = seq_matches[-1]
            seq = seq_match.group(1)
            course_name = padded[: seq_match.start()].strip()
            teacher = padded[seq_match.end():].strip()
            if not course_name or not seq:
                continue
            records.append({
                "college": college,
                "course_code": code,
                "course_name": course_name,
                "seq": seq,
                "teacher": teacher,
                "exam_date": date,
                "start_time": start,
                "end_time": end,
            })
    print(f"[parse_official] 共解析 {len(reader.pages)} 页，{empty_pages} 页无可提取文本")
    return records


def to_frame(records: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(records)
    if df.empty:
        return df
    # 构造起止 datetime
    df["start_dt"] = pd.to_datetime(df["exam_date"] + " " + df["start_time"])
    df["end_dt"] = pd.to_datetime(df["exam_date"] + " " + df["end_time"])
    # 去重：同一课程编号+课序号+时间只保留一条
    df = df.drop_duplicates(subset=["course_code", "seq", "start_dt"])
    df = df.sort_values("start_dt").reset_index(drop=True)
    return df


def main():
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    if not OFFICIAL_PDF.exists():
        print(
            f"[parse_official] 未找到官方考表。请在 data/raw 放入文件：{OFFICIAL_PDF.name}",
            file=sys.stderr,
        )
        return 1
    try:
        records = parse_pdf()
    except (OSError, pypdf.errors.PdfReadError) as exc:
        print(f"[parse_official] 官方 PDF 读取失败：{exc}", file=sys.stderr)
        return 1
    df = to_frame(records)
    if df.empty:
        print("[parse_official] 未解析出考试记录，请检查 PDF 是否为可提取文本的官方考表。", file=sys.stderr)
        return 1
    df.to_csv(REAL_EXAMS_CSV, index=False, encoding="utf-8-sig")
    print(f"[parse_official] 解析记录数: {len(records)}  去重后: {len(df)}")
    print(f"[parse_official] 输出: {REAL_EXAMS_CSV.relative_to(OFFICIAL_PDF.parents[2])}")
    print(f"[parse_official] 开课单位数: {df['college'].nunique()}")
    print(f"[parse_official] 日期范围: {df['exam_date'].min()} ~ {df['exam_date'].max()}")
    print(df.head(8).to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
