"""保持基准数据不变，仅重算子样本。"""

import workload, conflict
import pandas as pd


def subsets(p):
    plain = p[~p.notes.fillna("").str.contains("边界测试样例")]
    return {
        "个人基准": p,
        "去除边界样例": plain,
        "再去除重复任务": plain.drop_duplicates(["course_name", "title", "deadline"]),
    }


def audit(p):
    rows = []
    for name, f in subsets(p).items():
        daily = workload.all_daily_load(f)
        rows.append(
            {
                "分析样本": name,
                "任务数": len(f),
                "冲突提示": len(conflict.run(f)),
                "七日窗口峰值": round(workload.peak_day(f)["load"], 4),
                "全期峰值": round(daily.load.max(), 4),
                "全期峰值日": str(daily.loc[daily.load.idxmax(), "date"]),
            }
        )
    return pd.DataFrame(rows)
