"""命令行主入口：一键跑通数据解析→模拟生成→合并→四内核分析→图表输出。

运行：python src/analyze.py
"""
import json
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from config import (
    ALL_TASKS_CSV, WRONG_QUESTIONS_CSV, ANALYSIS_JSON, FIGURES,
    CN_FONTS, DATA_PROCESSED, REAL_EXAMS_CSV,
)
from personal_view import PERSONAL_CSV
import conflict, workload, reminder, wrongbook

TASK_REQUIRED = {"task_type", "title", "course_name", "start_time", "deadline", "weight"}


def _read_csv_checked(path, label: str, required: set[str] | None = None) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"缺少{label}：{path.name}，请先运行 python src/run_all.py")
    try:
        df = pd.read_csv(path)
    except (OSError, pd.errors.EmptyDataError, pd.errors.ParserError) as exc:
        raise ValueError(f"{label}无法读取：{exc}") from exc
    if df.empty:
        raise ValueError(f"{label}为空，未检测到任务，请先运行 python src/run_all.py")
    missing = sorted((required or set()) - set(df.columns))
    if missing:
        raise ValueError(f"{label}缺少字段：{', '.join(missing)}")
    return df


def _json_records(df: pd.DataFrame) -> list[dict]:
    """把 DataFrame 转为严格 JSON 记录，缺失值统一写成 null。"""
    clean = df.astype(object).where(pd.notna(df), None)
    return clean.to_dict("records")


def setup_chinese_font():
    """设置中文字体，避免出现方块乱码。"""
    from matplotlib import font_manager
    available = {f.name for f in font_manager.fontManager.ttflist}
    for name in CN_FONTS:
        if name in available:
            plt.rcParams["font.sans-serif"] = [name]
            plt.rcParams["axes.unicode_minus"] = False
            return name
    # 无中文字体时退回默认，并在报告注明
    plt.rcParams["axes.unicode_minus"] = False
    return None


def plot_daily_load(daily: pd.DataFrame, out_path):
    fig, ax = plt.subplots(figsize=(10, 4.5))
    colors = ["#c0392b" if o else "#2c7fb8" for o in daily["over_threshold"]]
    ax.bar(range(len(daily)), daily["load"], color=colors, width=0.7)
    ax.set_xticks(range(len(daily)))
    ax.set_xticklabels([str(d)[5:] for d in daily["date"]], rotation=45, ha="right", fontsize=9)
    ax.set_ylabel("负荷值（权重和）", fontsize=11)
    ax.set_title("未来 7 日任务负荷分布（红色为超预警线）", fontsize=13)
    ax.axhline(workload.LOAD_THRESHOLD, color="#7f8c8d", linestyle="--", linewidth=1)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_path, dpi=130)
    plt.close(fig)


def plot_type_distribution(detail: pd.DataFrame, out_path):
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.bar(detail["task_type"], detail["count"], color="#2c7fb8", width=0.6)
    max_count = max(float(detail["count"].max()), 1.0)
    ax.set_ylim(0, max_count * 1.25)
    for i, v in enumerate(detail["count"]):
        ax.text(i, v + max_count * 0.04, str(int(v)), ha="center", fontsize=10)
    ax.set_ylabel("任务数", fontsize=11)
    ax.set_title("按任务类型统计", fontsize=13)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_path, dpi=130)
    plt.close(fig)


def plot_exam_calendar(out_path):
    """全校真实期末考试按日期分布，展示官方数据规模与时间集中度。"""
    real = pd.read_csv(REAL_EXAMS_CSV)
    real["exam_date"] = pd.to_datetime(real["exam_date"])
    counts = real.groupby("exam_date").size()
    fig, ax = plt.subplots(figsize=(11, 4.5))
    ax.bar(counts.index.strftime("%m-%d"), counts.values, color="#2c7fb8", width=0.65)
    for i, v in enumerate(counts.values):
        ax.text(i, v + 8, str(int(v)), ha="center", fontsize=9)
    ax.set_ylabel("考试场次", fontsize=11)
    ax.set_title("官方考表：全校期末考试按日分布（2027-01-06 至 01-15）", fontsize=13)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_path, dpi=130)
    plt.close(fig)


def plot_cause_distribution(summary: dict, out_path):
    dist = summary["cause_distribution"]
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.bar(list(dist.keys()), list(dist.values()), color="#c0392b", width=0.6)
    ax.set_ylabel("题数", fontsize=11)
    ax.set_title("错题错因分布", fontsize=13)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(out_path, dpi=130)
    plt.close(fig)


def _ensure_wrong_questions():
    """若错因样例文件不存在，生成一份可复现的样例。"""
    if WRONG_QUESTIONS_CSV.exists():
        return
    rows = []
    causes = ["概念不清", "计算失误", "审题偏差", "时间不足"]
    kps = ["动态规划", "贪心算法", "分治", "图论", "宏观经济学", "财政学"]
    idx = 1
    for cause in causes:
        for kp in kps[:3]:
            rows.append({
                "question_id": f"Q{idx:03d}",
                "question": f"{kp}相关练习题{idx}",
                "course_name": "算法设计与分析基础" if idx % 2 else "宏观经济学",
                "knowledge_point": kp,
                "cause": cause,
            })
            idx += 1
    pd.DataFrame(rows).to_csv(WRONG_QUESTIONS_CSV, index=False, encoding="utf-8-sig")


def main():
    FIGURES.mkdir(parents=True, exist_ok=True)
    font = setup_chinese_font()
    print(f"[analyze] 中文字体: {font or '未找到，图表中文可能显示异常'}")
    # 分析对象 = 个人任务视图（全校考表两两比较无业务意义，会产生组合爆炸）
    try:
        df = _read_csv_checked(PERSONAL_CSV, "个人任务 CSV", TASK_REQUIRED)
        all_df = _read_csv_checked(ALL_TASKS_CSV, "统一任务 CSV", TASK_REQUIRED)
    except (FileNotFoundError, ValueError) as exc:
        print(f"[analyze] {exc}")
        return 1
    print(f"[analyze] 载入个人任务 {len(df)} 条（全校任务 {len(all_df)} 条仅作数据展示）")

    # 内核一：冲突
    conflicts = conflict.run(df)
    print(f"[analyze] 冲突检测: {len(conflicts)} 条")

    # 内核二：负荷
    wl = workload.run(df)
    plot_daily_load(wl["daily"], FIGURES / "daily_load.png")
    plot_type_distribution(wl["detail"], FIGURES / "type_distribution.png")
    plot_exam_calendar(FIGURES / "exam_calendar.png")
    print(f"[analyze] 峰值负荷: {wl['peak']}")

    # 内核三：提醒（用固定参考时间保证可复现）
    ref_now = datetime(2026, 12, 8, 12, 0)
    graded = reminder.run(df, now=ref_now)
    level_counts = graded["level"].value_counts().to_dict()
    print(f"[analyze] 提醒分级: {level_counts}")

    # 内核四：错因
    _ensure_wrong_questions()
    try:
        wb_df = _read_csv_checked(
            WRONG_QUESTIONS_CSV,
            "错题 CSV",
            {"question_id", "question", "knowledge_point", "cause"},
        )
    except (FileNotFoundError, ValueError) as exc:
        print(f"[analyze] {exc}")
        return 1
    wb = wrongbook.run(wb_df)
    plot_cause_distribution(wb["summary"], FIGURES / "cause_distribution.png")
    print(f"[analyze] 错因归因: {wb['summary']['total']} 题, used_llm={wb['used_llm']}")

    # 汇总 JSON
    result = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "total_tasks": int(len(df)),
        "conflict_count": int(len(conflicts)),
        "conflicts": _json_records(conflicts),
        "peak_load": wl["peak"],
        "load_threshold": wl["threshold"],
        "load_sensitivity": _json_records(wl["sensitivity"]),
        "daily_load": _json_records(wl["daily"].assign(date=lambda d: pd.Series(d["date"]).astype(str))),
        "type_distribution": _json_records(wl["detail"]),
        "reminder_levels": level_counts,
        "wrongbook_summary": wb["summary"],
        "used_llm": wb["used_llm"],
        "chinese_font": font,
    }
    ANALYSIS_JSON.write_text(
        json.dumps(result, ensure_ascii=False, indent=2, default=str, allow_nan=False), encoding="utf-8"
    )
    print(f"[analyze] 结果已写入 {ANALYSIS_JSON.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
