"""解析 2026-2027 学年选课课程表，生成可供年份入口使用的课程目录。

只读取新增的 XLSX 课程表，不读写官方考试表与统一任务表。
"""
from __future__ import annotations

import sys

import pandas as pd

from config import DATA_PROCESSED, DATA_RAW

SOURCE_XLSX = DATA_RAW / "2026-2027选课课程表.xlsx"
OUTPUT_CSV = DATA_PROCESSED / "course_catalog_2026_2027.csv"
EXPECTED_COLUMNS = {
    "课程编号": "course_code",
    "课程名称": "course_name",
    "开课单位": "college",
    "学分": "credit",
    "上课教师": "teacher",
}


def parse(source=SOURCE_XLSX) -> pd.DataFrame:
    """读取课程表并执行字段规范化、空值检查与精确去重。"""
    if not source.exists():
        raise FileNotFoundError(f"缺少课程表：{source.name}")
    try:
        raw = pd.read_excel(source, sheet_name=0, header=1, engine="openpyxl")
    except (OSError, ValueError, ImportError) as exc:
        raise ValueError(f"课程表无法读取：{exc}") from exc

    raw.columns = [str(column).strip() for column in raw.columns]
    missing = sorted(set(EXPECTED_COLUMNS) - set(raw.columns))
    if missing:
        raise ValueError(f"课程表缺少字段：{', '.join(missing)}")

    catalog = raw[list(EXPECTED_COLUMNS)].rename(columns=EXPECTED_COLUMNS).copy()
    for column in ("course_code", "course_name", "college", "teacher"):
        catalog[column] = catalog[column].fillna("").astype(str).str.strip()
    catalog["credit"] = pd.to_numeric(catalog["credit"], errors="coerce")
    catalog = catalog[
        catalog["course_code"].ne("")
        & catalog["course_name"].ne("")
        & catalog["college"].ne("")
        & catalog["credit"].notna()
    ]
    catalog = (
        catalog.drop_duplicates()
        .sort_values(["college", "course_name", "course_code", "teacher"])
        .reset_index(drop=True)
    )
    return catalog[["course_name", "college", "course_code", "credit", "teacher"]]


def main() -> int:
    try:
        catalog = parse()
    except (FileNotFoundError, ValueError) as exc:
        print(f"[parse_course_catalog] 失败：{exc}", file=sys.stderr)
        return 1
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    catalog.to_csv(OUTPUT_CSV, index=False, encoding="utf-8-sig")
    print(f"[parse_course_catalog] 课程记录: {len(catalog)}")
    print(f"[parse_course_catalog] 开课单位: {catalog['college'].nunique()}")
    print(f"[parse_course_catalog] 输出: {OUTPUT_CSV.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
