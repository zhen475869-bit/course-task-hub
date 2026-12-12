"""内核三：提醒分级。

紧急度 = 类型权重 × 时间紧迫度系数，输出红/黄/绿三级。
时间紧迫度：距现在越近系数越高（24h内=3，72h内=2，7天内=1，更远=0.5）。
特殊规则：体育理论考试在 22:00-07:00 系统维护，若截止落在该窗口内，
额外提示"避开维护时段"，并给出建议答题时段。
"""

from datetime import datetime, timedelta

import pandas as pd

from config import URGENCY_HIGH, URGENCY_MEDIUM, TYPE_WEIGHT, SPORTS_MAINTENANCE_WINDOW


def _time_factor(deadline: datetime, now: datetime) -> float:
    delta_h = (deadline - now).total_seconds() / 3600
    if delta_h < 0:
        return 0.3  # 已过期
    if delta_h <= 24:
        return 3.0
    if delta_h <= 72:
        return 2.0
    if delta_h <= 24 * 7:
        return 1.0
    return 0.5


def _in_maintenance(dt: datetime) -> bool:
    h = dt.hour
    start, end = SPORTS_MAINTENANCE_WINDOW
    return h >= start or h < end


def grade(df: pd.DataFrame, now: datetime | None = None) -> pd.DataFrame:
    """为每条任务计算紧急度与等级。"""
    if now is None:
        now = datetime.now()
    df = df.copy()
    df["deadline"] = pd.to_datetime(df["deadline"], errors="coerce")
    if df["deadline"].isna().any():
        raise ValueError("截止时间无法识别")
    if df.empty:
        return df.assign(type_weight=0.0, urgency=0.0, level="", special_tip="")
    df["type_weight"] = df["task_type"].map(TYPE_WEIGHT).fillna(1.0)
    df["urgency"] = df.apply(
        lambda r: float(r["type_weight"]) * _time_factor(r["deadline"], now), axis=1
    )
    df["level"] = df["urgency"].apply(
        lambda u: "高" if u >= URGENCY_HIGH else ("中" if u >= URGENCY_MEDIUM else "低")
    )

    # 体育维护时段避让提示
    def special(r):
        if "体育" in str(r["course_name"]) or "体育" in str(r["title"]):
            if (
                r.get("source") == "阳光体育小程序"
                and r["title"] == "体育必修课线上理论考试"
            ):
                latest = r["deadline"].replace(hour=22, minute=0) - timedelta(
                    minutes=40
                )
                if latest <= now <= r["deadline"]:
                    return "已到截止日21:20，22:00维护前可能无法完成40分钟答题，请立即核对原平台通知。"
                return f"每日22:00至次日07:00维护。答题40分钟，建议截止日早于{latest:%H:%M}开始，另留登录和交卷时间。"
            if _in_maintenance(r["deadline"]):
                return "⚠ 截止落在系统维护时段(22:00-07:00)，建议提前至白天答题"
        return ""

    df["special_tip"] = df.apply(special, axis=1)
    return df.sort_values("urgency", ascending=False).reset_index(drop=True)


def run(df: pd.DataFrame, now: datetime | None = None) -> pd.DataFrame:
    return grade(df, now)
