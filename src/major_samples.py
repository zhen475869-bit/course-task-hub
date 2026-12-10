# -*- coding: utf-8 -*-
"""多专业增强验证：覆盖优先抽样、多种子稳健性、归一化指标与单轴分面图。

真实锚点只从 ``real_exams.csv`` 动态读取；课程组合及学分等属性均按明确规则、
固定种子程序化生成。增强实验不改变个人任务视图和既有四内核参数。
"""
from __future__ import annotations

import json
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from config import (
    ALL_TASKS_CSV, CN_FONTS, DATA_PROCESSED, FIGURES, LOAD_THRESHOLD,
    OUTPUTS, REAL_EXAMS_CSV,
)
import conflict
import reminder
import workload

COURSE_CATALOG_CSV = DATA_PROCESSED / "course_catalog.csv"
MAJOR_SAMPLES_CSV = DATA_PROCESSED / "major_samples.csv"
MAJOR_ADAPT_JSON = OUTPUTS / "major_adaptation.json"
MAJOR_LOAD_FIG = FIGURES / "major_load_compare.png"

SEED = 20261209
ROBUSTNESS_SEEDS = tuple(range(SEED, SEED + 5))
COURSES_PER_MAJOR = (6, 9)
REFERENCE_NOW = datetime(2026, 12, 8, 12, 0)

MAJOR_DEFS = [
    ("法学类", ["法学院", "刑事司法学院", "知识产权学院", "国际法学院"]),
    ("金融财会类", ["金融学院", "会计学院", "财政税务学院", "经济贸易学院"]),
    ("经济管理类", ["经济学院", "工商管理学院", "公共管理学院"]),
    ("信息数理类", ["信息工程学院", "统计与数学学院"]),
    ("外语新闻类", ["外国语学院", "新闻与文化传播学院"]),
    ("思政哲学类", ["马克思主义学院", "哲学院"]),
]
GENERAL_EDU_COLLEGES = {"马克思主义学院", "外国语学院", "哲学院"}


def _setup_font():
    from matplotlib import font_manager
    available = {f.name for f in font_manager.fontManager.ttflist}
    for name in CN_FONTS:
        if name in available:
            plt.rcParams["font.sans-serif"] = [name]
            plt.rcParams["axes.unicode_minus"] = False
            return name
    plt.rcParams["axes.unicode_minus"] = False
    return None


def _read_checked(path, label: str) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"缺少{label}：{path.name}，请先运行 python src/run_all.py")
    try:
        df = pd.read_csv(path)
    except (OSError, pd.errors.EmptyDataError, pd.errors.ParserError) as exc:
        raise ValueError(f"{label}无法读取：{exc}") from exc
    if df.empty:
        raise ValueError(f"{label}为空")
    return df


def build_course_catalog(real: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    """用 211 门真实课程作锚，程序化生成四个演示属性。"""
    courses = (real[["course_code", "course_name", "college"]]
               .drop_duplicates(subset=["course_code", "course_name"])
               .reset_index(drop=True))
    credit_pool = np.array([1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0])
    rows = []
    for _, c in courses.iterrows():
        college = str(c["college"])
        if college in GENERAL_EDU_COLLEGES:
            nature = "通识"
            credit = float(rng.choice(credit_pool[:4]))
        else:
            nature = str(rng.choice(["专业核心", "专业选修", "实践"], p=[0.55, 0.30, 0.15]))
            pool = credit_pool[3:] if nature == "专业核心" else credit_pool
            credit = float(rng.choice(pool))
        rows.append({
            "course_code": c["course_code"], "course_name": c["course_name"],
            "college": college, "credit": credit,
            "total_hours": int(round(credit * 16)),
            "assessment": "考试" if rng.random() < 0.85 else "考查",
            "course_nature": nature,
        })
    return pd.DataFrame(rows)


def build_major_samples(catalog: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    """覆盖优先抽样：先从每个有课单位抽一门，再随机补足目标门数。"""
    rows = []
    for mid, (mname, colleges) in enumerate(MAJOR_DEFS, start=1):
        pool = catalog[catalog["college"].isin(colleges)]
        n_target = min(int(rng.integers(*COURSES_PER_MAJOR, endpoint=True)), len(pool))
        mandatory = []
        for college in colleges:
            candidates = pool[pool["college"] == college]
            if not candidates.empty:
                mandatory.append(candidates.sample(
                    n=1, random_state=int(rng.integers(0, 1_000_000))))
        picked = pd.concat(mandatory, ignore_index=False) if mandatory else pool.head(0)
        picked = picked.drop_duplicates(subset=["course_code", "course_name"])
        remaining = pool.drop(index=picked.index, errors="ignore")
        extra_n = max(0, n_target - len(picked))
        if extra_n:
            picked = pd.concat([picked, remaining.sample(
                n=min(extra_n, len(remaining)),
                random_state=int(rng.integers(0, 1_000_000)))])
        below = len(picked) < COURSES_PER_MAJOR[0]
        if below:
            print(f"[major_samples] M{mid:02d} {mname}课程池仅支持 {len(picked)} 门，"
                  f"低于目标下限 {COURSES_PER_MAJOR[0]}，不补造课程")
        for _, c in picked.iterrows():
            rows.append({
                "major_id": f"M{mid:02d}", "major_name": mname,
                "course_code": c["course_code"], "course_name": c["course_name"],
                "college": c["college"], "credit": c["credit"],
                "total_hours": c["total_hours"], "assessment": c["assessment"],
                "course_nature": c["course_nature"], "target_min": COURSES_PER_MAJOR[0],
                "below_target_min": bool(below),
            })
    return pd.DataFrame(rows)


def _major_task_view(major_courses: pd.DataFrame, real: pd.DataFrame,
                     all_tasks: pd.DataFrame) -> pd.DataFrame:
    rows = []
    non_exam = all_tasks[all_tasks["task_type"] != "考试"]
    for _, c in major_courses.iterrows():
        cname = str(c["course_name"])
        hit = real[real["course_name"] == cname]
        if not hit.empty:
            r = hit.iloc[0]
            rows.append({
                "course_name": cname, "college": c["college"], "task_type": "考试",
                "title": cname + "（期末考试）", "source": "本科生院",
                "start_time": r["start_dt"], "end_time": r["end_dt"],
                "deadline": r["start_dt"], "weight": 0.3,
            })
        extra = non_exam[non_exam["course_name"].astype(str).str.contains(
            cname, regex=False, na=False)].head(2)
        for _, e in extra.iterrows():
            rows.append({
                "course_name": cname, "college": c["college"],
                "task_type": e["task_type"], "title": e["title"], "source": e["source"],
                "start_time": e.get("start_time", ""), "end_time": e.get("end_time", ""),
                "deadline": e["deadline"], "weight": float(e.get("weight", 0.0)),
            })
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    for col in ("start_time", "end_time", "deadline"):
        df[col] = pd.to_datetime(df[col], format="mixed", errors="coerce")
    return df


def analyze_majors(samples: pd.DataFrame, real: pd.DataFrame,
                   all_tasks: pd.DataFrame, seed: int) -> dict:
    majors = []
    for mid, grp in samples.groupby("major_id", sort=True):
        view = _major_task_view(grp, real, all_tasks)
        conf = conflict.run(view) if not view.empty else pd.DataFrame()
        daily = workload.all_daily_load(view) if not view.empty else pd.DataFrame()
        graded = reminder.run(view, now=REFERENCE_NOW) if not view.empty else pd.DataFrame()
        peak = float(daily["load"].max()) if not daily.empty else 0.0
        n_tasks = int(len(view))
        levels = graded["level"].value_counts().to_dict() if not graded.empty else {}
        majors.append({
            "major_id": str(mid), "major_name": str(grp["major_name"].iloc[0]),
            "colleges": sorted(grp["college"].unique().tolist()),
            "n_courses": int(grp["course_code"].nunique()), "n_tasks": n_tasks,
            "target_min": COURSES_PER_MAJOR[0],
            "below_target_min": bool(grp["below_target_min"].any()),
            "n_conflicts": int(len(conf)),
            "conflicts_per_10_tasks": round(10 * len(conf) / n_tasks, 4) if n_tasks else 0.0,
            "peak_load": peak,
            "peak_date": str(daily.loc[daily["load"].idxmax(), "date"]) if not daily.empty else None,
            "warning_days": int((daily["load"] > LOAD_THRESHOLD).sum()) if not daily.empty else 0,
            "reminder_levels": {str(k): int(v) for k, v in levels.items()},
            "task_type_distribution": {
                str(k): int(v) for k, v in view["task_type"].value_counts().to_dict().items()
            } if not view.empty else {},
        })
    covered = set(samples["college"].dropna().astype(str))
    official = set(real["college"].dropna().astype(str))
    return {
        "seed": seed, "n_majors": len(majors),
        "college_coverage": {
            "covered": len(covered & official), "total": len(official),
            "all_covered": official.issubset(covered),
            "missing_colleges": sorted(official - covered),
        },
        "majors": majors,
    }


def _aggregate_runs(runs: list[dict]) -> list[dict]:
    rows = []
    ids = [m["major_id"] for m in runs[0]["majors"]]
    for mid in ids:
        ms = [next(m for m in run["majors"] if m["major_id"] == mid) for run in runs]
        rates = np.array([m["conflicts_per_10_tasks"] for m in ms], dtype=float)
        loads = np.array([m["peak_load"] for m in ms], dtype=float)
        tasks = np.array([m["n_tasks"] for m in ms], dtype=int)
        rows.append({
            "major_id": mid, "major_name": ms[0]["major_name"], "seeds": len(ms),
            "task_count_min": int(tasks.min()), "task_count_max": int(tasks.max()),
            "conflicts_per_10_tasks_mean": round(float(rates.mean()), 4),
            "conflicts_per_10_tasks_min": round(float(rates.min()), 4),
            "conflicts_per_10_tasks_max": round(float(rates.max()), 4),
            "peak_load_mean": round(float(loads.mean()), 4),
            "peak_load_min": round(float(loads.min()), 4),
            "peak_load_max": round(float(loads.max()), 4),
        })
    return rows


def build_result(primary: dict, runs: list[dict], real: pd.DataFrame) -> dict:
    majors = primary["majors"]
    result = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "seed": SEED, "robustness_seeds": list(ROBUSTNESS_SEEDS),
        "n_majors": len(majors), "college_coverage": primary["college_coverage"],
        "load_threshold": LOAD_THRESHOLD,
        "real_anchor": {
            "courses": int(real[["course_code", "course_name"]].drop_duplicates().shape[0]),
            "exams": int(len(real)), "colleges": int(real["college"].nunique()),
            "source": "本科生院官方期末考表PDF（23页）",
        },
        "majors": majors,
        "robustness": _aggregate_runs(runs),
        "summary": {
            "task_count_min": min(m["n_tasks"] for m in majors),
            "task_count_max": max(m["n_tasks"] for m in majors),
            "conflict_total": sum(m["n_conflicts"] for m in majors),
            "conflict_rate_min": min(m["conflicts_per_10_tasks"] for m in majors),
            "conflict_rate_max": max(m["conflicts_per_10_tasks"] for m in majors),
            "peak_load_min": round(min(m["peak_load"] for m in majors), 4),
            "peak_load_max": round(max(m["peak_load"] for m in majors), 4),
            "majors_with_warning": sum(m["warning_days"] > 0 for m in majors),
        },
        "note": "覆盖优先抽样保证每个有课单位至少入样一次；五个固定种子用于稳健性范围。"
                "多专业视图批量运行冲突、负荷和提醒三个任务域内核；错因内核因使用独立错题数据，"
                "在 validation_results.json 中单独回归，避免把选课样本错误套用于错因验证。",
    }
    return result


def plot_major_compare(result: dict, out_path) -> None:
    agg = result["robustness"]
    labels = [x["major_name"] for x in agg]
    x = np.arange(len(labels))
    load_mean = np.array([x_["peak_load_mean"] for x_ in agg])
    load_err = np.array([[x_["peak_load_mean"] - x_["peak_load_min"] for x_ in agg],
                         [x_["peak_load_max"] - x_["peak_load_mean"] for x_ in agg]])
    rate_mean = np.array([x_["conflicts_per_10_tasks_mean"] for x_ in agg])
    rate_err = np.array([[x_["conflicts_per_10_tasks_mean"] - x_["conflicts_per_10_tasks_min"] for x_ in agg],
                         [x_["conflicts_per_10_tasks_max"] - x_["conflicts_per_10_tasks_mean"] for x_ in agg]])
    fig, axes = plt.subplots(2, 1, figsize=(10, 8), sharex=True)
    axes[0].bar(x, load_mean, color="#2c7fb8", yerr=load_err, capsize=4)
    axes[0].axhline(result["load_threshold"], color="#7f8c8d", linestyle="--", linewidth=1)
    axes[0].set_ylabel("峰值负荷（权重和）")
    axes[0].set_title("五个固定种子的峰值负荷均值与范围")
    axes[1].bar(x, rate_mean, color="#c56a4a", yerr=rate_err, capsize=4)
    axes[1].set_ylabel("每 10 条任务的冲突记录数")
    axes[1].set_title("按任务量归一化的冲突率均值与范围")
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(labels)
    for i, item in enumerate(agg):
        axes[1].text(i, rate_mean[i] + rate_err[1, i] + 0.08,
                     f"n={item['task_count_min']}–{item['task_count_max']}",
                     ha="center", fontsize=8)
    for ax in axes:
        ax.grid(axis="y", alpha=0.25)
    fig.suptitle("多专业增强验证：归一化指标、样本量与多种子范围", fontsize=14)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    fig.savefig(out_path, dpi=140)
    plt.close(fig)


def main() -> int:
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    try:
        real = _read_checked(REAL_EXAMS_CSV, "官方考表 CSV")
        all_tasks = _read_checked(ALL_TASKS_CSV, "统一任务 CSV")
    except (FileNotFoundError, ValueError) as exc:
        print(f"[major_samples] {exc}")
        return 1

    runs = []
    primary_catalog = primary_samples = None
    for seed in ROBUSTNESS_SEEDS:
        rng = np.random.default_rng(seed)
        catalog = build_course_catalog(real, rng)
        samples = build_major_samples(catalog, rng)
        runs.append(analyze_majors(samples, real, all_tasks, seed))
        if seed == SEED:
            primary_catalog, primary_samples = catalog, samples
    assert primary_catalog is not None and primary_samples is not None
    primary_catalog.to_csv(COURSE_CATALOG_CSV, index=False, encoding="utf-8-sig")
    primary_samples.to_csv(MAJOR_SAMPLES_CSV, index=False, encoding="utf-8-sig")
    result = build_result(runs[0], runs, real)
    MAJOR_ADAPT_JSON.write_text(
        json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False, default=str),
        encoding="utf-8",
    )
    font = _setup_font()
    plot_major_compare(result, MAJOR_LOAD_FIG)
    cov = result["college_coverage"]
    print(f"[major_samples] 中文字体: {font or '未找到'}")
    print(f"[major_samples] 真实锚点: {result['real_anchor']}")
    print(f"[major_samples] 主样本: {len(primary_samples)} 条选课，覆盖 "
          f"{cov['covered']}/{cov['total']}，缺失={cov['missing_colleges']}")
    print(f"[major_samples] 稳健性: {len(ROBUSTNESS_SEEDS)} 个固定种子；结果 -> "
          f"{MAJOR_ADAPT_JSON.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
