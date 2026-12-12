"""构建个人任务视图：从全校考表中抽取本人实际修读的课程任务。

为什么需要这一步：
- 官方考表是全校 930 场考试，若两两比较会产生组合爆炸（3 万+条"冲突"），
  这在现实中无意义——一个学生不可能同时修读所有课程。
- 冲突检测、负荷建模必须基于"个人任务集"才有业务含义。
- 个人任务集 = 用户真实课程（4 门，来自其提供的平台截图）
  + 从模拟任务中按课程抽取的个人课表子集（固定种子，可复现）。

匹配规则与已知偏差：用下方关键词在课程名中做包含匹配，命中后按固定种子抽样。
未在官方考表或前 40 门模拟课程池中出现的课程不会被强行补造，因此个人视图只是
可复现的近似样例，并不等同于学生真实课表。
"""
import numpy as np
import pandas as pd

from config import ALL_TASKS_CSV, DATA_PROCESSED, REAL_EXAMS_CSV
from generate_mock import REAL_COURSE_SAMPLES, CONFLICT_TEST_SAMPLES

PERSONAL_CSV = DATA_PROCESSED / "personal_tasks.csv"
SEED = 20261208

# 个人修读课程（真实 4 门 + 补充课程）。每项 = (显示名, 匹配关键词列表, 是否真实样例)
# 关键词用于从模拟数据中模糊匹配课程；真实样例课程直接纳入重点数据。
PERSONAL_COURSES = [
    ("公共体育（1）", ["体育"], True),
    ("马克思主义基本原理", ["马克思主义基本原理"], True),
    ("算法设计与分析基础", ["算法"], True),
    ("习近平新时代中国特色社会主义思想概论", ["习近平新时代"], True),
    ("大学英语", ["大学英语"], False),
    ("微观经济学", ["微观经济学"], False),
    ("政治经济学", ["政治经济学"], False),
    ("财政学", ["财政学"], False),
    ("逻辑学", ["逻辑学"], False),
    ("发展经济学", ["发展经济学"], False),
]


def build() -> pd.DataFrame:
    rng = np.random.default_rng(SEED)
    real = pd.read_csv(REAL_EXAMS_CSV)
    mock = pd.read_csv(ALL_TASKS_CSV)
    mock = mock[mock["task_type"] != "考试"]  # 模拟任务只取非考试类

    frames = []

    def add(row, note):
        frames.append({
            "task_id": f"P{len(frames)+1:03d}",
            "course_name": row["course_name"], "college": row["college"],
            "course_code": row.get("course_code", ""), "task_type": row["task_type"],
            "title": row["title"], "source": row["source"],
            "start_time": row["start_time"], "end_time": row.get("end_time", ""),
            "deadline": row["deadline"],
            "entry_url": row.get("entry_url", ""), "weight": row["weight"],
            "status": row.get("status", "待办"), "notes": note,
        })

    # 1) 真实样例课程：官方考表真实考试 + 用户截图的重点任务（两类都纳入）
    for name, keywords, is_real in PERSONAL_COURSES:
        if not is_real:
            continue
        # 官方考表里的该课程考试（真实数据）
        hit = real[real["course_name"].str.contains(keywords[0], regex=False, na=False)]
        if not hit.empty:
            row = hit.iloc[0]
            add({
                "course_name": row["course_name"], "college": row["college"],
                "course_code": row["course_code"], "task_type": "考试",
                "title": str(row["course_name"]) + "（期末考试）", "source": "本科生院",
                "start_time": row["start_dt"], "end_time": row["end_dt"],
                "deadline": row["start_dt"],
                "entry_url": "", "weight": 0.3, "status": "待办",
            }, "拟安排表关键词匹配，仅示范，个人课序待复核")
        # 用户截图的重点样例任务（如体育线上理论考试、马原作业、PTA练习、知到视频）
        for sample in REAL_COURSE_SAMPLES:
            if name in sample["course_name"] or sample["course_name"] in name:
                add({
                    "course_name": sample["course_name"], "college": sample["college"],
                    "course_code": "", "task_type": sample["task_type"],
                    "title": sample["title"], "source": sample["source"],
                    "start_time": sample["start"].strftime("%Y-%m-%d %H:%M"),
                    "end_time": sample["deadline"].strftime("%Y-%m-%d %H:%M") if sample["task_type"] == "考试" else "",
                    "deadline": sample["deadline"].strftime("%Y-%m-%d %H:%M"),
                    "entry_url": "", "weight": sample["weight"], "status": "待办",
                }, sample["notes"])

    # 1b) 冲突边界测试样例（纳入个人视图，用于演示冲突检测）
    for sample in CONFLICT_TEST_SAMPLES:
        add({
            "course_name": sample["course_name"], "college": sample["college"],
            "course_code": "", "task_type": sample["task_type"],
            "title": sample["title"], "source": sample["source"],
            "start_time": sample["start"].strftime("%Y-%m-%d %H:%M"),
            "end_time": sample["deadline"].strftime("%Y-%m-%d %H:%M"),
            "deadline": sample["deadline"].strftime("%Y-%m-%d %H:%M"),
            "entry_url": "", "weight": sample["weight"], "status": "待办",
        }, sample["notes"])

    # 2) 个人课表模拟任务：每门课（含补充课程）取 2-4 条，保证覆盖充分
    for name, keywords, _ in PERSONAL_COURSES:
        mask = pd.Series(False, index=mock.index)
        for kw in keywords:
            mask |= mock["course_name"].str.contains(kw, regex=False, na=False)
        sub = mock[mask]
        if sub.empty:
            continue
        n = min(int(rng.integers(2, 5)), len(sub))
        picked = sub.sample(n=n, random_state=int(rng.integers(0, 100000)))
        for _, r in picked.iterrows():
            add(r.to_dict(), "个人课表模拟任务")

    df = pd.DataFrame(frames)
    for col in ("start_time", "end_time", "deadline"):
        parsed = pd.to_datetime(df[col], format="mixed", errors="coerce")
        df[col] = parsed.dt.strftime("%Y-%m-%d %H:%M").fillna("")
    return df


def main():
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    df = build()
    df.to_csv(PERSONAL_CSV, index=False, encoding="utf-8-sig")
    print(f"[personal_view] 个人任务数: {len(df)}")
    print(df.groupby("task_type").size().to_string())
    print(f"[personal_view] 输出: {PERSONAL_CSV.name}")


if __name__ == "__main__":
    main()
