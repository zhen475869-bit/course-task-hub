"""按任务发生时段计算冲突排序权重。"""
from __future__ import annotations

from datetime import date, datetime, time

import pandas as pd


TIME_WEIGHTS = [
    ("早八高峰", 7, 45, 9, 50, 1.3),
    ("午间转场", 11, 55, 12, 15, 1.2),
    ("晚间高峰", 19, 0, 21, 30, 1.2),
    ("夜间维护窗", 22, 0, 7, 0, 1.5),
]
EXAM_WEEK = ("2027-01-04", "2027-01-15")
EXAM_WEEK_WEIGHT = 1.4
BASE_WEIGHT = 1.0


def _as_datetime(value) -> datetime | None:
    if value is None or pd.isna(value):
        return None
    try:
        parsed = pd.Timestamp(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if pd.isna(parsed):
        return None
    return parsed.to_pydatetime()


def time_weight_of(dt) -> float:
    """返回日期时间命中的最高启发式权重；空值和非法值回退到 1.0。"""
    parsed = _as_datetime(dt)
    if parsed is None:
        return BASE_WEIGHT

    current = parsed.time()
    weight = BASE_WEIGHT
    for _, start_hour, start_minute, end_hour, end_minute, candidate in TIME_WEIGHTS:
        start = time(start_hour, start_minute)
        end = time(end_hour, end_minute)
        if start <= end:
            matched = start <= current <= end
        else:
            matched = current >= start or current <= end
        if matched:
            weight = max(weight, candidate)

    exam_start, exam_end = (date.fromisoformat(value) for value in EXAM_WEEK)
    if exam_start <= parsed.date() <= exam_end:
        weight = max(weight, EXAM_WEEK_WEIGHT)
    return float(weight)


def conflict_severity(task_a_dt, task_b_dt) -> float:
    """按冲突双方中更高的时段权重返回严重程度。"""
    return BASE_WEIGHT * max(time_weight_of(task_a_dt), time_weight_of(task_b_dt))
