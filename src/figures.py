"""报告统计图。每个面板直接读取本轮计算的数据，不输入手填结果。"""

import json
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import pandas as pd
import numpy as np
from analyze import setup_chinese_font
from config import OUTPUTS, FIGURES, REAL_EXAMS_CSV, LOAD_THRESHOLD
from personal_view import PERSONAL_CSV
from insights import subsets, audit
from workload import all_daily_load, sensitivity_analysis

ink, blue, teal, orange, gray, grid = (
    "#162f4e",
    "#235e99",
    "#068273",
    "#c05322",
    "#536a80",
    "#dae4ec",
)


def canvas(title, subtitle, ratio=1.55):
    fig, axes = plt.subplots(
        2, 2, figsize=(11.5, 8.1), gridspec_kw={"width_ratios": [ratio, 1]}
    )
    fig.subplots_adjust(
        left=0.072, right=0.966, top=0.78, bottom=0.14, hspace=0.62, wspace=0.365
    )
    fig.text(0.04, 0.93, title, weight="bold", color=ink, size=21)
    fig.text(0.04, 0.884, subtitle, size=11, color=gray)
    fig.add_artist(plt.Line2D([0.04, 0.97], [0.854, 0.854], color=grid))
    for ax in axes.flat:
        ax.set_axisbelow(True)
        ax.grid(axis="y", color=grid, lw=0.75)
        ax.tick_params(pad=6, length=0, labelsize=10, colors=gray)
        for s in ax.spines.values():
            s.set_visible(False)
    return fig, axes.flat


def label(a, t):
    a.set_title(t, loc="left", color=ink, fontsize=12, pad=13, weight="bold")


def bars(a, x, y, c):
    obj = a.bar(x, y, width=0.6, color=c)
    a.bar_label(obj, padding=4, color=ink, fontsize=10)
    a.set_ylim(0, max(y) * 1.25)


def save(fig, stem, note):
    fig.text(0.04, 0.031, note, color=gray, size=10)
    fig.savefig(FIGURES / (stem + "_panels.png"), dpi=210, facecolor="white")
    plt.close(fig)


def exams():
    r = pd.read_csv(REAL_EXAMS_CSV)
    data = pd.crosstab(r.exam_date, r.start_time)
    dates = pd.date_range(data.index.min(), data.index.max()).strftime("%Y-%m-%d")
    data = data.reindex(dates, fill_value=0)
    days = dates.str[-2:].tolist()
    cnt = data.sum(axis=1)
    f, (a, b, c, d) = canvas(
        "期末考次集中在哪几天？",
        f"本科生院拟安排表    /    {len(r)} 场    ·    {r.college.nunique()} 个开课单位    ·    {r.course_code.nunique()} 个课程代码    /    2027 年 1 月",
    )
    label(a, "A   逐日开考场次（场）")
    bars(a, days, cnt, [orange if v == cnt.max() else blue for v in cnt])
    a.set_xlabel("日期（日）", color=gray)
    label(b, "B   各开考时刻累计场次（场）")
    b.bar_label(
        b.barh(data.columns, data.sum(), color=teal, height=0.52), padding=5, color=ink
    )
    b.invert_yaxis()
    b.set_xlim(0, 1.21 * data.sum().max())
    b.grid(False)
    label(c, "C   开考时刻与日期交叉分布（场）")
    c.grid(False)
    c.imshow(
        data.T,
        cmap=LinearSegmentedColormap.from_list("heat", ["#eef5f6", "#438aa0", ink]),
        aspect="auto",
    )
    c.set_xticks(range(len(days)), days)
    c.set_yticks(range(len(data.columns)), data.columns)
    for i, values in enumerate(data.T.values):
        for j, v in enumerate(values):
            c.text(
                j,
                i,
                str(v) if v else "·",
                color="white" if v >= 60 else ink,
                ha="center",
                va="center",
                fontsize=10,
            )
    label(d, "D   累计开考占比（%）")
    pct = cnt.cumsum() * 100 / len(r)
    d.plot(days, pct, marker="o", lw=2, ms=4, color=blue)
    d.fill_between(days, pct, color=blue, alpha=0.08)
    d.set_yticks(range(0, 101, 25))
    d.set_ylim(0, 108)
    save(
        f,
        "exam",
        "按考表记录计数，同课不同课序分别计入。日期横轴为 1 月，点号表示该时刻没有记录。场次不代表人数。",
    )


def cases():
    p = pd.read_csv(PERSONAL_CSV)
    results = audit(p)
    results.to_csv(OUTPUTS / "case_comparison.csv", index=False, encoding="utf-8-sig")
    f, (a, b, c, d) = canvas(
        "两条边界样例怎样改变了预警？",
        "个人样本对照    /    保持同一套判定规则    /    只改变输入记录",
    )
    label(a, "A   全期每日负荷（权重和）")
    data = pd.DataFrame(
        {k: all_daily_load(v).set_index("date").load for k, v in subsets(p).items()}
    )
    data.index = pd.to_datetime(data.index)
    data = data.reindex(pd.date_range(data.index.min(), data.index.max()), fill_value=0)
    for name, col in zip(data.columns[:2], [blue, orange]):
        a.plot(
            range(len(data)),
            data[name],
            label=name,
            color=col,
            marker="o",
            ms=3,
            lw=1.6,
        )
    a.axhline(LOAD_THRESHOLD, color=teal, ls="--", label="预警线")
    a.set_xticks(range(0, len(data), 7), data.index[::7].strftime("%m/%d"))
    a.legend(loc="upper left", frameon=False, fontsize=9)
    label(b, "B   冲突提示总数（条）")
    labels = ["基准", "去样例", "再去重"]
    bars(b, labels, results["冲突提示"], [blue, orange, teal])
    b.set_yticks(range(0, 9, 2))
    label(c, "C   改变阈值后的全期预警日数（天）")
    sa = sensitivity_analysis(p)
    bars(
        c,
        [f"{v:g}" for v in sa.threshold],
        sa.warning_days,
        [teal if v == LOAD_THRESHOLD else blue for v in sa.threshold],
    )
    c.set_yticks(range(int(sa.warning_days.max()) + 1))
    c.set_xlabel("阈值（严格大于才触发）", color=gray)
    label(d, "D   七日与全期峰值（权重和）")
    for i, r in results.iterrows():
        x, y = r["七日窗口峰值"], r["全期峰值"]
        d.plot([x, y], [i, i], color=gray)
        d.scatter(y, i, s=70, color=teal, zorder=4, label="全期" if not i else None)
        d.scatter(x, i, s=20, color=orange, zorder=5, label="七日" if not i else None)
        d.text(y + 0.06, i, f"{y:g}", va="center", fontsize=10)
    d.set_yticks([0, 1, 2], labels)
    d.set_xlim(0, 1.55)
    d.set_ylim(2.5, -0.5)
    d.legend(
        frameon=False,
        fontsize=9,
        ncol=2,
        loc="upper right",
        bbox_to_anchor=(1.04, -0.09),
    )
    save(
        f,
        "case",
        "去样例组移除两条边界测试，去重组再按课程、标题与截止时间合并重复项。七日窗口从任务最多的日期起算。",
    )


def sensitivity():
    r = pd.DataFrame(
        json.loads((OUTPUTS / "major_adaptation.json").read_text(encoding="utf-8"))[
            "robustness"
        ]
    )
    f, (a, b, c, d) = canvas(
        "相同规则在不同模拟课表下的表现",
        "六类模拟课程组合    /    每类使用五个固定随机种子    /    圆点为均值，横线为最小值至最大值",
        1.1,
    )
    f.subplots_adjust(left=0.14, wspace=0.435)
    for axis, key, title, col in [
        (a, "conflicts_per_10_tasks", "A   每十条任务的冲突提示（条）", blue),
        (b, "peak_load", "B   七日窗口峰值（权重和）", teal),
    ]:
        label(axis, title)
        x = r[key + "_mean"]
        y = np.arange(len(r))
        axis.errorbar(
            x,
            y,
            xerr=[x - r[key + "_min"], r[key + "_max"] - x],
            fmt="o",
            color=col,
            ecolor=col,
            capsize=4,
            ms=6,
        )
        axis.set_yticks(y, r.major_name)
        axis.invert_yaxis()
        axis.set_xlim(-0.02 * r[key + "_max"].max(), 1.07 * r[key + "_max"].max())
    b.axvline(LOAD_THRESHOLD, color=orange, ls="--", lw=1.3)
    q = json.loads((OUTPUTS / "validation_results.json").read_text(encoding="utf-8"))[
        "parameter_sensitivity"
    ]
    label(c, "C   改变最小间隔后的冲突数（条）")
    bars(
        c,
        [f"{int(v['hours'])} 小时" for v in q["gap_hours"]],
        [v["conflict_records"] for v in q["gap_hours"]],
        blue,
    )
    label(d, "D   改变同日上限后的冲突数（条）")
    bars(
        d,
        [f"{v['same_day_limit']} 场" for v in q["same_day_limit"]],
        [v["conflict_records"] for v in q["same_day_limit"]],
        teal,
    )
    save(
        f,
        "robustness",
        "上排为模拟课表，区间反映五次试验的实际波动，虚线为负荷阈值。下排使用个人基准，每次只改变一个参数。",
    )


if __name__ == "__main__":
    setup_chinese_font()
    FIGURES.mkdir(exist_ok=True, parents=True)
    exams()
    cases()
    sensitivity()
