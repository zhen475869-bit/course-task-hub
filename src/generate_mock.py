"""按明确业务规则与随机噪声生成模拟任务数据。

数据策略说明（写入报告）：
- 真实主数据：本科生院官方 PDF 考表（考试类任务）。
- 模拟补充：作业/练习/视频三类任务在官方数据中不存在，按下列规则生成：
  1. 课程池取自真实考表去重后的课程，保证课程名与开课单位真实；
  2. 每门课按学期周次生成 2-4 个作业、1-2 次练习、若干视频任务；
  3. 截止时间在 2026-12-01 至 2027-01-16 间按均匀分布采样，叠加正态噪声；
  4. 权重按任务类型固定（考试3/作业2/练习1/视频0.5），再乘课程系数；
  5. 固定随机种子 20261208，保证完全可复现。
- 注入 4 门用户真实课程作为重点样例，并写入体育考试维护时段规则。
"""
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

from config import (
    REAL_EXAMS_CSV, MOCK_TASKS_CSV, DATA_PROCESSED,
    TYPE_WEIGHT, SPORTS_MAINTENANCE_WINDOW,
)

SEED = 20261208
SEM_START = datetime(2026, 12, 1, 8, 0)
SEM_END = datetime(2027, 1, 16, 23, 59)

# 用户真实课程的重点样例（来源：用户提供的平台截图）
REAL_COURSE_SAMPLES = [
    {
        "course_name": "公共体育（1）", "college": "体育部", "task_type": "考试",
        "title": "体育必修课线上理论考试", "source": "阳光体育小程序",
        "start": datetime(2026, 12, 13, 0, 0), "deadline": datetime(2026, 12, 19, 23, 59),
        "weight": 0.10,
        "notes": "12月13日起，具体开放时刻待确认。40分钟/3次机会取最高分；每日22:00-次日07:00系统维护，避开该时段答题",
    },
    {
        "course_name": "马克思主义基本原理", "college": "马克思主义学院", "task_type": "作业",
        "title": "平时作业（读后感）", "source": "学习通",
        "start": datetime(2026, 12, 5, 8, 0), "deadline": datetime(2026, 12, 28, 23, 59),
        "weight": 0.05, "notes": "学习通平台发布，时间及作业名为演示值",
    },
    {
        "course_name": "算法设计与分析基础", "college": "信息工程学院", "task_type": "练习",
        "title": "PTA 平时编程练习", "source": "PTA",
        "start": datetime(2026, 12, 1, 8, 0), "deadline": datetime(2027, 1, 10, 23, 59),
        "weight": 0.08, "notes": "时间为演示值，课堂口头发布，企业微信发教程与班级验证码，PTA网站做题",
    },
    {
        "course_name": "习近平新时代中国特色社会主义思想概论", "college": "马克思主义学院",
        "task_type": "视频", "title": "知到视频学习与作业", "source": "知到",
        "start": datetime(2026, 12, 1, 8, 0), "deadline": datetime(2027, 1, 8, 23, 59),
        "weight": 0.05, "notes": "时间为演示值，知到App看视频完成作业，含线上期末考试",
    },
]

# 冲突测试样例：故意构造时间重叠 / 间隔过短 / 同日多场，用于验证冲突检测内核。
# 这些是边界条件测试样例，不是伪造结果——内核的检测逻辑对真实数据同样适用。
CONFLICT_TEST_SAMPLES = [
    {
        "course_name": "测试课程A", "college": "信息工程学院", "task_type": "考试",
        "title": "冲突测试：时间重叠A", "source": "教师录入",
        "start": datetime(2027, 1, 11, 10, 0), "deadline": datetime(2027, 1, 11, 12, 0),
        "weight": 0.3, "notes": "边界测试样例：与马克思主义基本原理期末考试(10:30-12:30)时间重叠",
    },
    {
        "course_name": "测试课程B", "college": "信息工程学院", "task_type": "考试",
        "title": "冲突测试：间隔过短B", "source": "教师录入",
        "start": datetime(2027, 1, 11, 12, 45), "deadline": datetime(2027, 1, 11, 14, 45),
        "weight": 0.3, "notes": "边界测试样例：与上场考试间隔仅15分钟",
    },
]

TYPE_TITLE_TEMPLATES = {
    "作业": ["第{n}章课后作业", "课程论文第{n}次", "读书笔记第{n}篇"],
    "练习": ["第{n}章习题练习", "专题训练{n}", "编程作业第{n}次"],
    "视频": ["第{n}章视频学习", "慕课第{n}讲", "在线课程第{n}单元"],
}

PLATFORM_BY_TYPE = {
    "作业": ["学习通", "教师录入"],
    "练习": ["PTA", "学习通"],
    "视频": ["知到", "慕课系统"],
}


def _random_deadline(rng: np.random.Generator) -> datetime:
    """在学期窗口内按均匀分布采样，叠加正态噪声（单位：小时）。"""
    span = int((SEM_END - SEM_START).total_seconds() // 3600)
    hour_offset = int(rng.integers(0, span))
    noise = float(rng.normal(0, 6))  # 标准差 6 小时
    return SEM_START + timedelta(hours=hour_offset + noise)


def _make_mock_from_real_courses(rng: np.random.Generator, max_courses: int = 40) -> list[dict]:
    """从真实考表课程池中生成模拟任务。"""
    real = pd.read_csv(REAL_EXAMS_CSV)
    courses = (real[["course_name", "college", "course_code"]]
               .drop_duplicates()
               .head(max_courses))
    rows = []
    for _, c in courses.iterrows():
        # 每门课生成 2-4 个作业、1-2 次练习、1-2 个视频
        plan = {"作业": int(rng.integers(2, 5)),
                "练习": int(rng.integers(1, 3)),
                "视频": int(rng.integers(1, 3))}
        for ttype, count in plan.items():
            for i in range(count):
                deadline = _random_deadline(rng)
                template = TYPE_TITLE_TEMPLATES[ttype][int(rng.integers(0, len(TYPE_TITLE_TEMPLATES[ttype])))]
                title = template.format(n=i + 1)
                platform = PLATFORM_BY_TYPE[ttype][int(rng.integers(0, len(PLATFORM_BY_TYPE[ttype])))]
                # 权重 = 类型基准 / 10 × 课程系数（0.8-1.2）
                weight = round(TYPE_WEIGHT[ttype] / 10 * float(rng.uniform(0.8, 1.2)), 4)
                rows.append({
                    "course_name": c["course_name"],
                    "college": c["college"],
                    "course_code": c["course_code"],
                    "task_type": ttype,
                    "title": title,
                    "source": platform,
                    "deadline": deadline,
                    "weight": weight,
                    "notes": "程序按规则生成的模拟任务",
                })
    return rows


def to_task_rows(rows: list[dict]) -> pd.DataFrame:
    """统一为 all_tasks 的中间格式。"""
    out = []
    for idx, r in enumerate(rows, start=1):
        out.append({
            "task_id": f"T{idx:04d}",
            "course_name": r["course_name"],
            "college": r["college"],
            "course_code": r.get("course_code", ""),
            "task_type": r["task_type"],
            "title": r["title"],
            "source": r["source"],
            "start_time": r.get("start", ""),
            "end_time": r["deadline"].strftime("%Y-%m-%d %H:%M") if r["task_type"] == "考试" else "",
            "deadline": r["deadline"].strftime("%Y-%m-%d %H:%M"),
            "entry_url": r.get("entry_url", ""),
            "weight": r["weight"],
            "status": "待办",
            "notes": r.get("notes", ""),
        })
    return pd.DataFrame(out)


def main():
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)
    rows = _make_mock_from_real_courses(rng)
    # 注入用户真实课程样例
    rows.extend(REAL_COURSE_SAMPLES)
    # 注入冲突边界测试样例
    rows.extend(CONFLICT_TEST_SAMPLES)
    df = to_task_rows(rows)
    df.to_csv(MOCK_TASKS_CSV, index=False, encoding="utf-8-sig")
    print(f"[generate_mock] 模拟任务数: {len(df)}")
    print(f"[generate_mock] 类型分布:\n{df['task_type'].value_counts().to_string()}")
    print(f"[generate_mock] 输出: {MOCK_TASKS_CSV.name}")


if __name__ == "__main__":
    main()
