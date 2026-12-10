"""把真实考表 + 模拟任务合并为统一任务表 all_tasks.csv。

真实考表每一行（一个课序号的考试）转为一条 Task：
- task_type = 考试
- source = 本科生院
- deadline = 考试开始时间
- weight = 考试基准权重 3/10 = 0.3
- entry_url 指向本科生院考试通知页
"""
import pandas as pd
import sys

from config import (
    REAL_EXAMS_CSV, MOCK_TASKS_CSV, ALL_TASKS_CSV,
    TYPE_WEIGHT, DATA_PROCESSED,
)

OFFICIAL_URL = "https://jwc.zuel.edu.cn/2026/1204/c18411a449397/page.htm"
REAL_REQUIRED = {
    "course_name", "college", "course_code", "seq", "teacher", "start_dt", "end_dt"
}
TASK_REQUIRED = {
    "task_id", "course_name", "college", "course_code", "task_type", "title",
    "source", "start_time", "end_time", "deadline", "entry_url", "weight", "status", "notes",
}


def _read_required(path, required: set[str], label: str) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"缺少{label}：{path.name}")
    try:
        df = pd.read_csv(path)
    except (OSError, pd.errors.EmptyDataError, pd.errors.ParserError) as exc:
        raise ValueError(f"{label}无法读取：{exc}") from exc
    if df.empty:
        raise ValueError(f"{label}为空：{path.name}")
    missing = sorted(required - set(df.columns))
    if missing:
        raise ValueError(f"{label}缺少字段：{', '.join(missing)}")
    return df


def real_exams_to_tasks() -> pd.DataFrame:
    real = _read_required(REAL_EXAMS_CSV, REAL_REQUIRED, "真实考试 CSV")
    real["start_dt"] = pd.to_datetime(real["start_dt"])
    real["end_dt"] = pd.to_datetime(real["end_dt"])
    out = pd.DataFrame({
        "task_id": [f"R{i:04d}" for i in range(1, len(real) + 1)],
        "course_name": real["course_name"],
        "college": real["college"],
        "course_code": real["course_code"],
        "task_type": "考试",
        "title": real["course_name"].astype(str) + "（期末考试）",
        "source": "本科生院",
        "start_time": real["start_dt"].dt.strftime("%Y-%m-%d %H:%M"),
        "end_time": real["end_dt"].dt.strftime("%Y-%m-%d %H:%M"),
        "deadline": real["start_dt"].dt.strftime("%Y-%m-%d %H:%M"),
        "entry_url": OFFICIAL_URL,
        "weight": round(TYPE_WEIGHT["考试"] / 10, 4),
        "status": "待办",
        "notes": "任课教师：" + real["teacher"].astype(str) + "；课序号：" + real["seq"].astype(str),
    })
    return out


def main():
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    try:
        real_df = real_exams_to_tasks()
        mock_df = _read_required(MOCK_TASKS_CSV, TASK_REQUIRED, "模拟任务 CSV")
    except (FileNotFoundError, ValueError) as exc:
        print(f"[merge_tasks] 无法合并：{exc}", file=sys.stderr)
        return 1
    # 统一列顺序
    cols = ["task_id", "course_name", "college", "course_code", "task_type", "title",
            "source", "start_time", "end_time", "deadline", "entry_url", "weight", "status", "notes"]
    all_df = pd.concat([real_df[cols], mock_df[cols]], ignore_index=True)
    # 统一时间格式：真实数据为 %Y-%m-%d %H:%M，模拟数据带秒，需规范化避免混合格式解析失败
    for col in ("start_time", "end_time", "deadline"):
        parsed = pd.to_datetime(all_df[col], format="mixed", errors="coerce")
        all_df[col] = parsed.dt.strftime("%Y-%m-%d %H:%M").fillna("")
    # 修正 task_id 全局唯一
    all_df["task_id"] = [f"A{i:04d}" for i in range(1, len(all_df) + 1)]
    all_df.to_csv(ALL_TASKS_CSV, index=False, encoding="utf-8-sig")
    print(f"[merge_tasks] 真实考试任务: {len(real_df)}")
    print(f"[merge_tasks] 模拟任务: {len(mock_df)}")
    print(f"[merge_tasks] 合并总数: {len(all_df)} -> {ALL_TASKS_CSV.name}")
    print(all_df["task_type"].value_counts().to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
