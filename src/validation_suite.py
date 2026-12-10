# -*- coding: utf-8 -*-
"""增强验证：参数敏感性、业务依据说明与四内核边界回归。

本脚本只在内存中临时改变阈值并立即恢复，不改 ``config.py``，输出严格 JSON。
任一边界用例失败时返回非零退出码，供 ``run_all.py`` 阻断回归。
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pandas as pd

from config import OUTPUTS
from personal_view import PERSONAL_CSV
from config import WRONG_QUESTIONS_CSV
import conflict
import reminder
import workload
import wrongbook

OUT = OUTPUTS / "validation_results.json"
REFERENCE_NOW = datetime(2026, 12, 8, 12, 0)


def _task(title: str, start: str | None, end: str | None, deadline: str,
          task_type: str = "考试", weight: float = 0.3,
          course: str = "测试课程") -> dict:
    return {
        "task_type": task_type, "title": title, "course_name": course,
        "start_time": start, "end_time": end, "deadline": deadline,
        "weight": weight,
    }


def _case(name: str, fn, expected, note: str) -> dict:
    try:
        actual = fn()
        passed = actual == expected
        return {"name": name, "passed": passed, "expected": expected,
                "actual": actual, "note": note}
    except Exception as exc:  # 失败也必须写入机器可读结果
        return {"name": name, "passed": False, "expected": expected,
                "actual": f"{type(exc).__name__}: {exc}", "note": note}


def _raises(fn, exception=ValueError) -> bool:
    try:
        fn()
    except exception:
        return True
    return False


def boundary_matrix() -> list[dict]:
    cols = ["task_type", "title", "course_name", "start_time", "end_time", "deadline", "weight"]
    empty = pd.DataFrame(columns=cols)
    single = pd.DataFrame([_task("单任务", "2027-01-06 08:00", "2027-01-06 10:00", "2027-01-06 08:00")])
    no_exam = pd.DataFrame([_task("作业", None, None, "2027-01-06 20:00", "作业", 0.2)])
    overlap = pd.DataFrame([
        _task("A", "2027-01-06 08:00", "2027-01-06 10:00", "2027-01-06 08:00"),
        _task("B", "2027-01-06 09:00", "2027-01-06 11:00", "2027-01-06 09:00"),
    ])
    gap4 = pd.DataFrame([
        _task("A", "2027-01-06 08:00", "2027-01-06 10:00", "2027-01-06 08:00"),
        _task("B", "2027-01-06 14:00", "2027-01-06 16:00", "2027-01-06 14:00"),
    ])
    gap35 = pd.DataFrame([
        _task("A", "2027-01-06 08:00", "2027-01-06 10:00", "2027-01-06 08:00"),
        _task("B", "2027-01-06 13:30", "2027-01-06 15:30", "2027-01-06 13:30"),
    ])
    three_same_day = pd.DataFrame([
        _task("A", "2027-01-06 08:00", "2027-01-06 09:00", "2027-01-06 08:00"),
        _task("B", "2027-01-06 14:00", "2027-01-06 15:00", "2027-01-06 14:00"),
        _task("C", "2027-01-06 20:00", "2027-01-06 21:00", "2027-01-06 20:00"),
    ])
    bad_deadline = single.copy()
    bad_deadline.loc[0, "deadline"] = "not-a-date"
    maintenance = pd.DataFrame([_task(
        "体育理论考试", None, None, "2026-12-09 23:00", "考试", 0.3, "大学体育")])
    unknown_cause = pd.DataFrame([{
        "question_id": "QX", "question": "测试", "course_name": "测试",
        "knowledge_point": "测试", "cause": "其他",
    }])
    empty_wrong = pd.DataFrame(columns=[
        "question_id", "question", "course_name", "knowledge_point", "cause"])

    return [
        _case("冲突-空输入", lambda: len(conflict.run(empty)), 0, "空表返回空结果"),
        _case("冲突-单任务", lambda: len(conflict.run(single)), 0, "单任务不能形成冲突对"),
        _case("冲突-无考试", lambda: len(conflict.run(no_exam)), 0, "非考试不进入考试冲突规则"),
        _case("冲突-时间重叠", lambda: len(conflict.run(overlap)), 1, "重叠时间窗命中一次"),
        _case("冲突-间隔等于4小时", lambda: len(conflict.run(gap4)), 0, "严格小于4小时才预警"),
        _case("冲突-间隔3.5小时", lambda: len(conflict.run(gap35)), 1, "低于边界命中"),
        _case("冲突-同日三场", lambda: len(conflict.run(three_same_day)), 1, "仅命中同日多场汇总"),
        _case("冲突-非法日期", lambda: _raises(lambda: conflict.run(bad_deadline)), True, "非法日期给出可控异常"),
        _case("冲突-缺字段", lambda: _raises(lambda: conflict.run(single.drop(columns=["title"]))), True, "缺字段给出可控异常"),
        _case("负荷-空输入", lambda: len(workload.all_daily_load(empty)), 0, "空表返回空序列"),
        _case("负荷-非法权重", lambda: _raises(lambda: workload.all_daily_load(
            pd.DataFrame([_task("A", None, None, "2027-01-01", "作业", "bad")]))), True, "非法权重被拒绝"),
        _case("提醒-体育维护窗口", lambda: bool(reminder.run(
            maintenance, now=REFERENCE_NOW).iloc[0]["special_tip"]), True, "22:00–07:00 追加提示"),
        _case("提醒-固定时刻可复现", lambda: reminder.run(single, now=REFERENCE_NOW).iloc[0]["level"], "低", "远期考试在固定参考时刻为低"),
        _case("错因-空输入", lambda: wrongbook.run(empty_wrong)["summary"]["total"], 0, "空错题集安全返回"),
        _case("错因-未知标签", lambda: wrongbook.run(unknown_cause)["classified"].iloc[0]["cause_explain"], "需人工复核", "未知错因不臆断"),
    ]


def parameter_sensitivity(personal: pd.DataFrame) -> dict:
    original_gap = conflict.MIN_GAP_HOURS
    original_limit = conflict.SAME_DAY_EXAM_LIMIT
    gap_rows = []
    limit_rows = []
    try:
        for value in (2.0, 4.0, 6.0, 8.0):
            conflict.MIN_GAP_HOURS = value
            gap_rows.append({"hours": value, "conflict_records": int(len(conflict.run(personal)))})
        conflict.MIN_GAP_HOURS = original_gap
        for value in (1, 2, 3):
            conflict.SAME_DAY_EXAM_LIMIT = value
            limit_rows.append({"same_day_limit": value, "conflict_records": int(len(conflict.run(personal)))})
    finally:
        conflict.MIN_GAP_HOURS = original_gap
        conflict.SAME_DAY_EXAM_LIMIT = original_limit

    daily = workload.all_daily_load(personal)
    load_rows = []
    for value in (0.3, 0.5, 0.8, 1.0, 1.2):
        load_rows.append({
            "threshold": value,
            "warning_days": int((daily["load"] > value).sum()),
            "max_load": float(daily["load"].max()) if not daily.empty else 0.0,
        })

    original_weights = dict(reminder.TYPE_WEIGHT)
    reminder_rows = []
    try:
        for scale in (0.75, 1.0, 1.25):
            reminder.TYPE_WEIGHT.clear()
            reminder.TYPE_WEIGHT.update({k: v * scale for k, v in original_weights.items()})
            levels = reminder.run(personal, now=REFERENCE_NOW)["level"].value_counts().to_dict()
            reminder_rows.append({"type_weight_scale": scale,
                                  "levels": {str(k): int(v) for k, v in levels.items()}})
    finally:
        reminder.TYPE_WEIGHT.clear()
        reminder.TYPE_WEIGHT.update(original_weights)

    return {
        "parameter_basis": [
            {"parameter": "TYPE_WEIGHT 3/2/1/0.5", "basis": "按考试、作业、练习、视频的后果严重度作序数风险分层", "claim_boundary": "启发式，不宣称由用户数据拟合"},
            {"parameter": "MIN_GAP_HOURS=4", "basis": "覆盖离场、交通、用餐与复习缓冲的保守业务窗口", "claim_boundary": "通过2/4/6/8小时敏感性展示影响"},
            {"parameter": "SAME_DAY_EXAM_LIMIT=2", "basis": "第三场开始触发集中考试提示，规则易解释", "claim_boundary": "比较1/2/3场上限"},
            {"parameter": "LOAD_THRESHOLD=0.5", "basis": "20条个人视图量级下偏保守展示线", "claim_boundary": "0.3–1.2阈值网格，不称最优"},
            {"parameter": "提醒时间系数3/2/1/0.5", "basis": "24h、72h、7天四级时间窗口", "claim_boundary": "类型权重整体缩放±25%检验等级变化"},
        ],
        "gap_hours": gap_rows,
        "same_day_limit": limit_rows,
        "load_threshold": load_rows,
        "reminder_weight_scale": reminder_rows,
    }


def main() -> int:
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    try:
        personal = pd.read_csv(PERSONAL_CSV)
        wrong = pd.read_csv(WRONG_QUESTIONS_CSV)
    except (OSError, pd.errors.ParserError, pd.errors.EmptyDataError) as exc:
        print(f"[validation] 输入读取失败：{exc}")
        return 1
    cases = boundary_matrix()
    # 用真实样例再跑一次错因内核，证明第四内核的正常路径也在回归范围。
    wb = wrongbook.run(wrong)
    result = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "personal_task_count": int(len(personal)),
        "boundary_matrix": cases,
        "boundary_summary": {
            "total": len(cases), "passed": sum(bool(x["passed"]) for x in cases),
            "failed": sum(not bool(x["passed"]) for x in cases),
        },
        "parameter_sensitivity": parameter_sensitivity(personal),
        "four_kernel_scope": {
            "conflict": "边界矩阵 + 多专业批量",
            "workload": "边界矩阵 + 多专业批量 + 阈值网格",
            "reminder": "边界矩阵 + 多专业批量 + 权重缩放",
            "wrongbook": f"独立错题域正常路径 {wb['summary']['total']} 题 + 空输入/未知标签",
        },
    }
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    summary = result["boundary_summary"]
    print(f"[validation] 边界矩阵 {summary['passed']}/{summary['total']} 通过")
    print(f"[validation] 结果 -> {OUT.name}")
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
