"""内核一：冲突检测。

检测三类冲突：
1. 时间重叠：两任务时间窗相交（考试有 start_time 与 deadline）
2. 间隔过短：两任务结束与开始间隔 < MIN_GAP_HOURS
3. 同日多场：同一天考试数 > SAME_DAY_EXAM_LIMIT
"""
from datetime import timedelta

import pandas as pd

from config import MIN_GAP_HOURS, SAME_DAY_EXAM_LIMIT
from time_weight import conflict_severity


def _load(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    required = {"task_type", "title", "deadline", "start_time"}
    missing = sorted(required - set(df.columns))
    if missing:
        raise ValueError(f"冲突检测缺少字段：{', '.join(missing)}")
    df["deadline"] = pd.to_datetime(df["deadline"], errors="coerce")
    df["start_time"] = pd.to_datetime(df["start_time"], errors="coerce")
    if "end_time" in df.columns:
        df["end_time"] = pd.to_datetime(df["end_time"], errors="coerce")
    else:
        df["end_time"] = pd.NaT
    if df["deadline"].isna().any():
        raise ValueError("冲突检测发现无法解析的截止时间")
    # 对无开始时间的任务，用截止时间前推 2 小时作为占用窗
    df["effective_start"] = df["start_time"].fillna(df["deadline"] - timedelta(hours=2))
    # 考试优先使用真实结束时间；旧数据没有 end_time 时才回退 deadline。
    df["effective_end"] = df["end_time"].fillna(df["deadline"])
    return df


def detect_overlap_and_gap(df: pd.DataFrame) -> pd.DataFrame:
    """检测时间重叠与间隔过短。返回冲突对列表。"""
    df = _load(df)
    exam_df = df[df["task_type"] == "考试"].sort_values("effective_start").reset_index(drop=True)
    conflicts = []
    for i in range(len(exam_df)):
        for j in range(i + 1, len(exam_df)):
            a, b = exam_df.iloc[i], exam_df.iloc[j]
            gap_start = b["effective_start"] - a["effective_end"]
            if a["effective_start"] <= b["effective_end"] and b["effective_start"] <= a["effective_end"]:
                conflicts.append({
                    "type": "时间重叠",
                    "task_a": a["title"], "task_b": b["title"],
                    "time_a": a["deadline"].strftime("%m-%d %H:%M"),
                    "time_b": b["deadline"].strftime("%m-%d %H:%M"),
                    "detail": "两场考试/任务时间窗相交",
                })
            elif timedelta(0) < gap_start < timedelta(hours=MIN_GAP_HOURS):
                conflicts.append({
                    "type": "间隔过短",
                    "task_a": a["title"], "task_b": b["title"],
                    "time_a": a["deadline"].strftime("%m-%d %H:%M"),
                    "time_b": b["deadline"].strftime("%m-%d %H:%M"),
                    "detail": f"间隔不足 {MIN_GAP_HOURS} 小时（实际 {gap_start.total_seconds()/3600:.1f}h）",
                })
    return pd.DataFrame(conflicts)


def detect_same_day_exams(df: pd.DataFrame) -> pd.DataFrame:
    """检测同一天考试数量超限。"""
    df = _load(df)
    exams = df[df["task_type"] == "考试"].copy()
    exams["date"] = exams["deadline"].dt.date
    counts = exams.groupby("date").size().reset_index(name="count")
    over = counts[counts["count"] > SAME_DAY_EXAM_LIMIT]
    over["type"] = "同日多场"
    over["detail"] = over["count"].astype(str) + " 场考试集中于同一天"
    return over[["type", "date", "count", "detail"]]


def _append_severity(conflicts: pd.DataFrame, source: pd.DataFrame) -> pd.DataFrame:
    """只扩展展示维度，不参与任何基础冲突判定。"""
    result = conflicts.copy()
    loaded = _load(source)
    severities = []
    for _, row in result.iterrows():
        if row.get("type") == "同日多场":
            day = pd.to_datetime(row.get("task_a"), errors="coerce")
            candidates = loaded[
                (loaded["task_type"] == "考试")
                & (loaded["deadline"].dt.date == day.date() if pd.notna(day) else False)
            ]["deadline"].tolist()
            severity = max((conflict_severity(value, value) for value in candidates), default=1.0)
        else:
            task_a = loaded.loc[loaded["title"] == row.get("task_a"), "deadline"]
            task_b = loaded.loc[loaded["title"] == row.get("task_b"), "deadline"]
            severity = conflict_severity(
                task_a.iloc[0] if not task_a.empty else None,
                task_b.iloc[0] if not task_b.empty else None,
            )
        severities.append(float(severity))
    result["severity"] = severities
    result["severity_label"] = result["severity"].map(lambda value: "高" if value >= 1.4 else ("中" if value >= 1.2 else "低"))
    return result


def run(df: pd.DataFrame, weighted: bool = False) -> pd.DataFrame:
    """执行全部冲突检测，汇总结果。"""
    c1 = detect_overlap_and_gap(df)
    c2 = detect_same_day_exams(df)
    frames = []
    if not c1.empty:
        frames.append(c1)
    if not c2.empty:
        frames.append(c2.rename(columns={"date": "task_a"}))
    if frames:
        result = pd.concat(frames, ignore_index=True)
    else:
        result = pd.DataFrame(columns=["type", "task_a", "task_b", "time_a", "time_b", "detail"])
    return _append_severity(result, df) if weighted else result
