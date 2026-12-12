"""独立核对输入、结果、图表与固定口径。任一偏差令流水线失败。"""

import json, re
import pandas as pd
from config import ROOT, DATA_PROCESSED, OUTPUTS, LOAD_THRESHOLD
import insights, conflict, workload


def verify():
    def read(key):
        return pd.read_csv(DATA_PROCESSED / (key + ".csv"))

    real, all_tasks, p, demo = map(
        read, ["real_exams", "all_tasks", "personal_tasks", "personal_tasks_demo"]
    )
    c = conflict.run(p)
    ordered = conflict.run(p, weighted=True)
    pd.testing.assert_frame_equal(c, ordered.drop(columns="severity"))
    if (
        real.duplicated(["course_code", "seq", "start_dt"]).any()
        or (real.end_dt <= real.start_dt).any()
    ):
        raise ValueError("考表重复或起止顺序异常")
    if not all_tasks.task_id.is_unique or len(all_tasks.columns) != 14:
        raise ValueError("统一任务编号或列数异常")
    frozen = [
        len(real),
        real.college.nunique(),
        real.course_code.nunique(),
        len(all_tasks),
        len(p),
        len(demo),
        len(c),
        workload.peak_day(p)["load"],
        LOAD_THRESHOLD,
    ]
    if frozen != [930, 17, 211, 1167, 20, 36, 7, 1.2, 0.5]:
        raise ValueError(f"基准变化，请核对原始材料与规则。实测 {frozen}")
    result = json.loads((OUTPUTS / "analysis_results.json").read_text(encoding="utf8"))
    if [
        result["total_tasks"],
        result["conflict_count"],
        result["peak_load"]["load"],
        result["load_threshold"],
    ] != [len(p), *frozen[-3:]]:
        raise ValueError("结果文件与重算数据不一致")
    pd.testing.assert_frame_equal(
        insights.audit(p), pd.read_csv(OUTPUTS / "case_comparison.csv")
    )
    for name in ["report.md", "ai_log.md"]:
        for path in re.findall(
            r"!\[.*?\]\(([^)]+)\)", (ROOT / name).read_text(encoding="utf8")
        ):
            file = (ROOT / path).resolve()
            if not file.is_relative_to(ROOT) or not file.is_file():
                raise ValueError("图片缺失 " + path)
    print("基准与报告引用核对通过", frozen)


if __name__ == "__main__":
    verify()
