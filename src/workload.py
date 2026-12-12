"""内核二：负荷建模。

每日负荷为该日到期任务的权重之和，生成时已包含类型因素。
七日窗口内每个单日的负荷严格超过 LOAD_THRESHOLD 才预警。
"""

import pandas as pd

from config import LOAD_WINDOW_DAYS, LOAD_THRESHOLD, SENSITIVITY_THRESHOLDS, TYPE_WEIGHT


def all_daily_load(df: pd.DataFrame) -> pd.DataFrame:
    """汇总全部有任务日期，供敏感性分析使用。"""
    required = {"deadline", "weight"}
    missing = sorted(required - set(df.columns))
    if missing:
        raise ValueError(f"负荷建模缺少字段：{', '.join(missing)}")
    if df.empty:
        return pd.DataFrame(columns=["date", "load"])
    work = df.copy()
    work["deadline"] = pd.to_datetime(work["deadline"], errors="coerce")
    work["weight"] = pd.to_numeric(work["weight"], errors="coerce")
    if work[["deadline", "weight"]].isna().any().any():
        raise ValueError("负荷建模发现无法解析的截止时间或权重")
    work["date"] = work["deadline"].dt.date
    return (
        work.groupby("date", as_index=False)["weight"]
        .sum()
        .rename(columns={"weight": "load"})
    )


def daily_load(
    df: pd.DataFrame, start_date=None, days=LOAD_WINDOW_DAYS
) -> pd.DataFrame:
    """计算每日负荷序列。默认窗口从任务条数最多的一天起算，便于演示与观察。"""
    if df.empty:
        return pd.DataFrame(columns=["date", "load", "over_threshold"])
    df = df.copy()
    df["deadline"] = pd.to_datetime(df["deadline"])
    df["date"] = df["deadline"].dt.date
    load = all_daily_load(df)
    if start_date is None:
        # 取任务数量最多的日期作为窗口起点，保证图表展示最有信息的区间
        daily_count = df.groupby("date").size()
        if not daily_count.empty:
            start_date = daily_count.idxmax()
        else:
            start_date = df["deadline"].min().date()
    dates = pd.date_range(start=start_date, periods=days).date
    out = pd.DataFrame({"date": dates})
    out = out.merge(load, on="date", how="left").fillna({"load": 0.0})
    out["over_threshold"] = out["load"] > LOAD_THRESHOLD
    return out


def task_load_detail(df: pd.DataFrame) -> pd.DataFrame:
    """按任务类型统计负荷贡献，用于图表。"""
    df = df.copy()
    detail = df.groupby("task_type")["weight"].agg(["count", "sum"]).reset_index()
    detail.columns = ["task_type", "count", "total_weight"]
    detail["type_weight"] = detail["task_type"].map(TYPE_WEIGHT)
    return detail.sort_values("total_weight", ascending=False)


def peak_day(df: pd.DataFrame) -> dict:
    """返回负荷最高日及其负荷值。"""
    d = daily_load(df)
    if d.empty:
        return {"date": None, "load": 0.0}
    row = d.loc[d["load"].idxmax()]
    return {"date": str(row["date"]), "load": float(row["load"])}


def sensitivity_analysis(
    df: pd.DataFrame, thresholds: tuple[float, ...] = SENSITIVITY_THRESHOLDS
) -> pd.DataFrame:
    """比较不同红线下的预警日数，量化阈值选择对结果的影响。"""
    daily = all_daily_load(df)
    rows = []
    for threshold in thresholds:
        warning = daily[daily["load"] > threshold]
        rows.append(
            {
                "threshold": float(threshold),
                "warning_days": int(len(warning)),
                "warning_dates": "、".join(str(d) for d in warning["date"]) or "无",
                "max_load": float(daily["load"].max()) if not daily.empty else 0.0,
            }
        )
    return pd.DataFrame(rows)


def run(df: pd.DataFrame) -> dict:
    return {
        "daily": daily_load(df),
        "detail": task_load_detail(df),
        "peak": peak_day(df),
        "threshold": LOAD_THRESHOLD,
        "sensitivity": sensitivity_analysis(df),
    }
