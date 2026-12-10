"""生成“我的课程（示范）”课程清单与固定种子任务视图。

课程信息逐项取自 2026-2027 选课课程表，只保留课程、单位、代码、学分和学期，
不保存姓名、学号、成绩等个人信息。任务按 generate_mock.py 的分布规则生成。
"""
from __future__ import annotations

from datetime import datetime, timedelta
import sys

import numpy as np
import pandas as pd

from config import DATA_PROCESSED, TYPE_WEIGHT
from generate_mock import PLATFORM_BY_TYPE, TYPE_TITLE_TEMPLATES
from parse_course_catalog import OUTPUT_CSV, parse

COURSES_OUTPUT = DATA_PROCESSED / "personal_courses_demo.csv"
TASKS_OUTPUT = DATA_PROCESSED / "personal_tasks_demo.csv"
SEMESTER = "2026-2027 学年第一学期"
SEED = 20261208
SEM_START = datetime(2026, 12, 1, 8, 0)
SEM_END = datetime(2027, 1, 16, 23, 59)

# 名称以课程表为准；代码用于排除同名/近名课程与不同学分版本。
TARGETS = [
    ("数据结构", "B0900973"),
    ("算法分析与设计", "B0901122"),
    ("数据库系统", "B1302650"),
    ("Java程序设计", "B0900080"),
    ("大数据技术基础", "B1301263"),
    ("大数据分析语言Python", "B1302520"),
    ("西方经济学", "B1302230"),
    ("马克思主义基本原理概论", "B2400015"),
    ("习近平新时代中国特色社会主义思想概论", "B2400090"),
    ("形势与政策（3）", "B2490034"),
    ("税法（税）", "B0700083"),
    ("线性代数（工）", "B0901334"),
    ("高尔夫球", "B1580200"),
    ("体育专项（1）", "B1500030"),
]


def build_courses(catalog: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for expected_name, code in TARGETS:
        hit = catalog[
            catalog["course_code"].eq(code) & catalog["course_name"].eq(expected_name)
        ]
        if hit.empty:
            raise ValueError(f"课程表中未找到：{expected_name}（{code}）")
        row = hit.iloc[0]
        rows.append({
            "course_name": row["course_name"],
            "college": row["college"],
            "course_code": row["course_code"],
            "credit": float(row["credit"]),
            "semester": SEMESTER,
        })
    return pd.DataFrame(rows)


def _deadline(rng: np.random.Generator) -> datetime:
    span = int((SEM_END - SEM_START).total_seconds() // 3600)
    return SEM_START + timedelta(
        hours=int(rng.integers(0, span)) + float(rng.normal(0, 6))
    )


def build_tasks(courses: pd.DataFrame) -> pd.DataFrame:
    """复用全校模拟任务的类型计划、标题、平台、时间窗和权重规则。"""
    rng = np.random.default_rng(SEED)
    rows = []
    for course_index, course in courses.iterrows():
        # 保持个人视图紧凑：各课程抽取一类任务，整体覆盖作业/练习/视频。
        task_type = ("作业", "练习", "视频")[course_index % 3]
        count = int(rng.integers(2, 5)) if task_type == "作业" else int(rng.integers(1, 3))
        for number in range(1, count + 1):
            deadline = _deadline(rng)
            template = TYPE_TITLE_TEMPLATES[task_type][
                int(rng.integers(0, len(TYPE_TITLE_TEMPLATES[task_type])))
            ]
            source = PLATFORM_BY_TYPE[task_type][
                int(rng.integers(0, len(PLATFORM_BY_TYPE[task_type])))
            ]
            rows.append({
                "course_name": course["course_name"],
                "college": course["college"],
                "course_code": course["course_code"],
                "task_type": task_type,
                "title": template.format(n=number),
                "source": source,
                "start_time": "",
                "end_time": "",
                "deadline": deadline.strftime("%Y-%m-%d %H:%M"),
                "entry_url": "",
                "weight": round(TYPE_WEIGHT[task_type] / 10 * float(rng.uniform(0.8, 1.2)), 4),
                "status": "待办",
                "notes": "固定种子按课程任务分布规则生成",
            })

    # 每门课加入一个考试窗口；相邻两场刻意集中，用于真实呈现个人冲突规则。
    exam_base = datetime(2027, 1, 5, 8, 30)
    for course_index, course in courses.iterrows():
        start = exam_base + timedelta(days=course_index // 2, hours=(course_index % 2) * 2.5)
        end = start + timedelta(hours=2)
        rows.append({
            "course_name": course["course_name"],
            "college": course["college"],
            "course_code": course["course_code"],
            "task_type": "考试",
            "title": f"{course['course_name']}期末考试",
            "source": "课程任务示范",
            "start_time": start.strftime("%Y-%m-%d %H:%M"),
            "end_time": end.strftime("%Y-%m-%d %H:%M"),
            "deadline": start.strftime("%Y-%m-%d %H:%M"),
            "entry_url": "",
            "weight": round(TYPE_WEIGHT["考试"] / 10, 4),
            "status": "待办",
            "notes": "固定种子个人任务示范；不代表正式考试安排",
        })

    tasks = pd.DataFrame(rows)
    tasks.insert(0, "task_id", [f"D{i:03d}" for i in range(1, len(tasks) + 1)])
    return tasks


def main() -> int:
    try:
        catalog = pd.read_csv(OUTPUT_CSV) if OUTPUT_CSV.exists() else parse()
        courses = build_courses(catalog)
        tasks = build_tasks(courses)
    except (OSError, ValueError, pd.errors.ParserError) as exc:
        print(f"[personal_demo] 失败：{exc}", file=sys.stderr)
        return 1
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    courses.to_csv(COURSES_OUTPUT, index=False, encoding="utf-8-sig")
    tasks.to_csv(TASKS_OUTPUT, index=False, encoding="utf-8-sig")
    print(f"[personal_demo] 课程: {len(courses)}；任务: {len(tasks)}")
    print(f"[personal_demo] 输出: {COURSES_OUTPUT.name}, {TASKS_OUTPUT.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
