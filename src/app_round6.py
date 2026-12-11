"""ROUND6 三角色课程任务平台界面。"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
import re
import sys

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
import conflict
import reminder
import workload
import wrongbook
from config import ALL_TASKS_CSV, DATA_PROCESSED, ROOT, TYPE_WEIGHT, WRONG_QUESTIONS_CSV
from personal_demo import COURSES_OUTPUT, TASKS_OUTPUT
from personal_view import PERSONAL_CSV
from parse_course_catalog import OUTPUT_CSV

DEFAULT_YEAR = "2026-2027 学年第一学期"
NOW = datetime(2026, 12, 10, 9, 0)
DISPLAY_COLUMNS = {
    "task_id": "任务编号", "course_name": "课程", "college": "开课单位",
    "course_code": "课程代码", "task_type": "任务类型", "title": "标题",
    "source": "来源", "start_time": "开始时间", "end_time": "结束时间",
    "deadline": "截止时间", "entry_url": "入口", "weight": "权重",
    "status": "状态", "notes": "备注", "knowledge_point": "知识点",
    "cause": "错因", "cause_explain": "归因说明",
    "recommended_practice": "推荐练习", "type": "冲突类型",
    "task_a": "任务甲", "task_b": "任务乙", "time_a": "时间甲",
    "time_b": "时间乙", "detail": "说明", "count": "数量",
    "id": "编号", "course": "课程", "subject": "学科",
    "description": "说明", "teacher": "教师", "level": "优先级",
}
ROLE_META = {
    "student": {"name": "学生端", "icon": "🎓", "color": "#087E8B", "soft": "#E8F5F5"},
    "teacher": {"name": "教师端", "icon": "🧑‍🏫", "color": "#357A4C", "soft": "#EDF7EF"},
    "admin": {"name": "管理员端", "icon": "🧭", "color": "#6253A3", "soft": "#F0EEFA"},
}
NAV = {
    "student": {
        "首页": "home", "任务日历": "calendar", "学科清单": "subjects",
        "今日待办": "todo", "我的课程": "my_courses", "成绩与复查": "grades",
        "错题本": "wrongbook", "分析": "analysis",
    },
    "teacher": {
        "首页": "home", "我的课程任务": "teacher_tasks", "发布任务": "publish",
        "批量导入": "import", "成绩录入": "grade_entry",
    },
    "admin": {
        "首页": "home", "年份配置": "years", "任务分派": "dispatch",
        "分派状态总览": "dispatch_status", "用户管理": "users",
    },
}
# 任务发布平台 → (显示名, 网页入口, 是否可跳转)
PLATFORM_ENTRY = {
    "学习通": ("超星学习通", "https://passport2.chaoxing.com/login", True),
    "知到": ("智慧树·知到", "https://passport.zhihuishu.com/login", True),
    "PTA": ("PTA 程序设计平台", "https://pintia.cn/auth/login", True),
    "慕课系统": ("中国大学 MOOC", "https://www.icourse163.org/", True),
    "雨课堂": ("雨课堂", "https://www.yuketang.cn/", True),
    "本科生院": ("本科生院教务系统", "https://jwc.zuel.edu.cn/", True),
    "阳光体育小程序": ("微信小程序「阳光体育」", "", False),
    "教师录入": ("任课教师发布", "", False),
}
# 演示账号：姓名 + 学号/工号即可登录，密码可留空（学校场景）
DEMO_ACCOUNTS = [
    {"name": "刘梦真", "id": "202521180157", "role": "student", "password": ""},
    {"name": "何老师", "id": "T2026001", "role": "teacher", "password": ""},
    {"name": "系统管理员", "id": "A2026001", "role": "admin", "password": ""},
]
ROLE_NAME_TO_KEY = {meta["name"]: key for key, meta in ROLE_META.items()}


def apply_theme(role: str | None = None) -> None:
    meta = ROLE_META.get(role, {"color": "#26547C", "soft": "#EEF4F8"})
    st.html(
        f"""
        <style>
        :root {{--brand:{meta['color']};--brand-soft:{meta['soft']};}}
        .eyebrow {{font-size:.78rem;font-weight:700;color:var(--brand);letter-spacing:.12em;text-transform:uppercase;}}
        .hero {{padding:1.7rem 1.9rem;border-radius:22px;background:linear-gradient(135deg,#FFFFFF 0%,var(--brand-soft) 100%);border:1px solid #DFE6EE;box-shadow:0 10px 30px rgba(29,45,68,.08);margin-bottom:1.2rem;}}
        .hero h1 {{font-size:2.05rem;margin:.25rem 0 .4rem;}}
        .hero p {{color:#5B6678;margin:0;line-height:1.65;}}
        .role-card {{min-height:190px;padding:1.45rem;border-radius:20px;background:#FFF;border:1px solid #E1E7EF;box-shadow:0 8px 24px rgba(31,50,73,.07);}}
        .role-icon {{font-size:2.15rem;line-height:1;}}
        .role-card h3 {{margin:.75rem 0 .35rem;}}
        .role-card p {{color:#657083;line-height:1.65;}}
        .module-card {{min-height:132px;padding:1.15rem 1.2rem;border-radius:16px;background:#FFF;border:1px solid #E2E7EE;box-shadow:0 5px 18px rgba(31,50,73,.05);margin-bottom:.55rem;}}
        .module-card .icon {{font-size:1.45rem;}}
        .module-card h4 {{margin:.45rem 0 .2rem;font-size:1.02rem;}}
        .module-card p {{color:#687487;font-size:.88rem;line-height:1.55;margin:0;}}
        .metric-strip {{padding:.9rem 1rem;border-radius:14px;background:#FFF;border:1px solid #E1E7EF;}}
        </style>
        """
    )


@st.cache_data(show_spinner=False)
def read_csv(path: Path) -> pd.DataFrame:
    try:
        return pd.read_csv(path) if path.exists() else pd.DataFrame()
    except (OSError, pd.errors.EmptyDataError, pd.errors.ParserError):
        return pd.DataFrame()


def display_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """只在展示层中文化列名；底层字段保持统一英文模式。"""
    return frame.rename(columns={name: DISPLAY_COLUMNS.get(name, name) for name in frame.columns})


def init_state() -> None:
    st.session_state.setdefault("logged_in", False)
    st.session_state.setdefault("account", None)
    st.session_state.setdefault("registered_accounts", [])
    st.session_state.setdefault("role", None)
    st.session_state.setdefault("page", "home")
    st.session_state.setdefault("year", DEFAULT_YEAR)
    st.session_state.setdefault("year_configs", [
        {"label": DEFAULT_YEAR, "data_ref": OUTPUT_CSV.name, "configured": True},
        {"label": "2026-2027 学年第二学期", "data_ref": "", "configured": False},
        {"label": "2025-2026 学年第一学期", "data_ref": "", "configured": False},
    ])
    st.session_state.setdefault("dispatches", [
        {
            "id": "F001", "course": "算法分析与设计", "subject": "信息技术",
            "task_type": "练习", "title": "算法综合训练", "deadline": "2026-12-28 23:59",
            "description": "由学科负责人统一下发，教师可调整说明后发布。",
            "teacher": "何老师", "status": "已分派",
        }
    ])
    st.session_state.setdefault("teacher_created", [])


def set_page(page: str) -> None:
    st.session_state["page"] = page
    # 同步侧边栏 radio 的选中项，避免卡片跳转后被旧导航状态拽回
    role = st.session_state.get("role")
    if role in NAV:
        for label, value in NAV[role].items():
            if value == page:
                st.session_state["nav_radio"] = label
                break


def do_login(account: dict) -> None:
    st.session_state["logged_in"] = True
    st.session_state["account"] = account
    st.session_state["role"] = account["role"]
    st.session_state["page"] = "home"
    st.session_state["nav_radio"] = "首页"
    st.rerun()


def find_account(name: str, sid: str, role: str, password: str) -> dict | None:
    for account in DEMO_ACCOUNTS + st.session_state["registered_accounts"]:
        if account["name"] == name and account["id"] == sid and account["role"] == role:
            if account.get("password") and account["password"] != password:
                return None
            return account
    return None


def hero(kicker: str, title: str, description: str) -> None:
    st.html(
        f'<div class="hero"><div class="eyebrow">{kicker}</div><h1>{title}</h1><p>{description}</p></div>',
    )


def module_grid(cards: list[tuple[str, str, str, str]], columns: int = 3) -> None:
    cols = st.columns(columns)
    for index, (icon, title, description, page) in enumerate(cards):
        with cols[index % columns]:
            st.html(
                f'<div class="module-card"><span class="icon">{icon}</span><h4>{title}</h4><p>{description}</p></div>',
            )
            st.button(
                f"进入{title}",
                key=f"card_{page}_{index}",
                type="primary",
                width="stretch",
                on_click=set_page,
                args=(page,),
            )


def render_task_entry(row) -> None:
    """在任务条目底部渲染唯一的平台入口按钮或文字说明。"""
    source = str(row.get("source", "") or "").strip()
    name, url, clickable = PLATFORM_ENTRY.get(source, ("其他来源", "", False))
    if clickable and url:
        task_id = str(row.get("task_id", getattr(row, "name", "")) or "")
        st.link_button(
            f"去 {name} 完成 →",
            url,
            key=f"task_entry_{task_id}_{source}",
            width="stretch",
        )
    else:
        hint = {
            "阳光体育小程序": "入口：微信小程序「阳光体育」，请在微信中搜索并进入完成。",
            "教师录入": "入口：以任课教师发布的通知与渠道为准，请留意课程群通知。",
        }.get(source, f"入口：{name}，请按任课教师或平台通知进入。")
        st.caption(hint)


def render_task_cards(tasks: pd.DataFrame, *, limit: int | None = None) -> None:
    """逐条展示任务，并让入口紧贴每张任务卡片的底部。"""
    shown = tasks.head(limit) if limit is not None else tasks
    for _, row in shown.iterrows():
        with st.container(border=True):
            st.markdown(f"**{row.get('title', '未命名任务')}**")
            deadline = pd.to_datetime(row.get("deadline"), errors="coerce")
            deadline_text = deadline.strftime("%Y-%m-%d %H:%M") if pd.notna(deadline) else "待通知"
            st.caption(
                f"课程：{row.get('course_name', '未注明')}　·　"
                f"类型：{row.get('task_type', '未注明')}　·　"
                f"截止：{deadline_text}　·　来源：{row.get('source', '未注明')}"
            )
            render_task_entry(row)


def login_page() -> None:
    apply_theme()
    st.space("large")
    hero("COURSE TASK HUB", "课程任务协同中心", "中南财经政法大学 · 课程设计演示系统（非官方）。请先注册或登录：姓名 + 学号即可，密码可留空。")
    _, center, _ = st.columns([1, 1.5, 1])
    with center:
        login_tab, register_tab = st.tabs(["登录", "注册"])
        with login_tab:
            with st.form("login_form"):
                name = st.text_input("姓名", placeholder="请输入姓名")
                sid = st.text_input("学号 / 工号", placeholder="请输入学号或工号")
                role_label = st.selectbox("身份", ["学生端", "教师端", "管理员端"])
                password = st.text_input("密码（可选）", type="password", placeholder="学校场景可留空")
                submitted = st.form_submit_button("登录", type="primary", width="stretch")
            if submitted:
                if not name.strip() or not sid.strip():
                    st.error("姓名和学号不能为空。")
                else:
                    account = find_account(name.strip(), sid.strip(), ROLE_NAME_TO_KEY[role_label], password)
                    if account:
                        do_login(account)
                    else:
                        st.error("姓名、学号或身份不匹配，请先注册，或使用下方演示账号。")
            st.caption("没有账号？切到「注册」；想快速体验，用下面的演示账号一键登录。")
            for account in DEMO_ACCOUNTS:
                meta = ROLE_META[account["role"]]
                if st.button(f"演示登录 · {meta['name']}（{account['name']}）", key=f"demo_{account['id']}", width="stretch"):
                    do_login(account)
        with register_tab:
            with st.form("register_form"):
                rname = st.text_input("姓名", key="reg_name", placeholder="请输入姓名")
                rid = st.text_input("学号 / 工号", key="reg_id", placeholder="请输入学号或工号")
                rrole_label = st.selectbox("身份", ["学生端", "教师端", "管理员端"], key="reg_role")
                rpassword = st.text_input("密码（可选，留空即可）", type="password", key="reg_pwd")
                reg_submitted = st.form_submit_button("注册", type="primary", width="stretch")
            if reg_submitted:
                if not rname.strip() or not rid.strip():
                    st.error("姓名和学号不能为空。")
                else:
                    role_key = ROLE_NAME_TO_KEY[rrole_label]
                    exists = any(a["id"] == rid.strip() for a in DEMO_ACCOUNTS + st.session_state["registered_accounts"])
                    if exists:
                        st.warning("该学号已注册，请直接登录。")
                    else:
                        st.session_state["registered_accounts"].append({
                            "name": rname.strip(), "id": rid.strip(), "role": role_key, "password": rpassword,
                        })
                        st.success("注册成功！请切到「登录」，用刚才的姓名和学号登录。")


def render_sidebar(role: str) -> str:
    meta = ROLE_META[role]
    account = st.session_state.get("account") or {}
    st.sidebar.markdown(f"## {meta['icon']} 课程任务协同中心")
    st.sidebar.caption(meta["name"])
    if account:
        st.sidebar.success(f"欢迎，{account.get('name', '')}（{account.get('id', '')}）")
    configs = st.session_state["year_configs"]
    labels = [item["label"] for item in configs]
    current = st.session_state.get("year", DEFAULT_YEAR)
    if current not in labels:
        current = labels[0]
    year = st.sidebar.selectbox("学年学期", labels, index=labels.index(current))
    st.session_state["year"] = year
    config = next(item for item in configs if item["label"] == year)
    if not config["configured"]:
        st.sidebar.info("该学期暂未配置，可在管理员端添加。")
    st.sidebar.divider()
    nav = NAV[role]
    requested = st.session_state.get("page", "home")
    if requested not in nav.values():
        requested = "home"
    labels_nav = list(nav)
    current_label = next(label for label, page in nav.items() if page == requested)
    choice = st.sidebar.radio("功能导航", labels_nav, index=labels_nav.index(current_label), key="nav_radio")
    page = nav[choice]
    st.session_state["page"] = page
    st.sidebar.divider()
    st.sidebar.caption(f"当前身份 · {meta['name']}")
    if st.sidebar.button("退出登录 / 切换账号", width="stretch"):
        st.session_state["logged_in"] = False
        st.session_state["account"] = None
        st.session_state["role"] = None
        st.session_state["page"] = "home"
        st.rerun()
    return page


def year_ready() -> bool:
    label = st.session_state["year"]
    config = next(item for item in st.session_state["year_configs"] if item["label"] == label)
    if not config["configured"]:
        st.info("这个学期尚未绑定课程清单。管理员完成配置后，角色视图会自动启用。")
        return False
    return True


def published_dispatches() -> pd.DataFrame:
    rows = []
    for item in st.session_state["dispatches"]:
        status = item["status"]
        try:
            if status == "已发布" and pd.Timestamp(item["deadline"]) < pd.Timestamp(NOW):
                status = "已截止"
        except (TypeError, ValueError):
            pass
        if status in {"已发布", "已截止"}:
            rows.append({
                "task_id": item["id"], "course_name": item["course"], "college": item["subject"],
                "course_code": "", "task_type": item["task_type"], "title": item["title"],
                "source": "统一分派", "start_time": "", "end_time": "",
                "deadline": item["deadline"], "entry_url": "", "weight": TYPE_WEIGHT.get(item["task_type"], 1.0) / 10,
                "status": status, "notes": item["description"],
            })
    return pd.DataFrame(rows)


def school_tasks() -> pd.DataFrame:
    base = read_csv(ALL_TASKS_CSV)
    extra = published_dispatches()
    return pd.concat([base, extra], ignore_index=True) if not extra.empty else base


def personal_tasks() -> pd.DataFrame:
    demo = read_csv(TASKS_OUTPUT)
    return demo if not demo.empty else read_csv(PERSONAL_CSV)


def student_home() -> None:
    hero("学生工作台", f"你好，欢迎查看 {st.session_state['year']}", "在全校任务底座与个人课程示范之间切换，快速确定今天真正需要处理的事项。")
    if not year_ready():
        return
    school_tab, personal_tab = st.tabs(
        ["全校任务视图", "我的课程（示范）"], key="student_views", on_change="rerun"
    )
    if school_tab.open:
        with school_tab:
            tasks = school_tasks()
            a, b, c = st.columns(3)
            a.metric("统一任务", f"{len(tasks):,} 条")
            b.metric("官方考表开课单位", "17 个", help="冻结口径：官方期末考表 930 场考试覆盖 17 个开课单位。")
            c.metric("任务覆盖单位", f"{tasks['college'].nunique() if not tasks.empty else 0} 个", help="含规则生成的模拟任务，不等同于官方考表口径。")
            deadlines = pd.to_datetime(tasks["deadline"], errors="coerce")
            soon = int(((deadlines >= NOW) & (deadlines <= NOW + pd.Timedelta(days=7))).sum())
            today = int((deadlines.dt.date == NOW.date()).sum())
            d, e, f = st.columns(3)
            d.metric("任务类型", f"{tasks['task_type'].nunique() if not tasks.empty else 0} 类")
            e.metric("临近截止（7 天内）", f"{soon} 条", help="截止时间在当前参考时刻起 7 天内的任务。")
            f.metric("今日到期", f"{today} 条", help="截止时间为今天的任务，优先处理。")
            upcoming = tasks.assign(
                _deadline=pd.to_datetime(tasks["deadline"], errors="coerce")
            )
            upcoming = upcoming[upcoming["_deadline"] >= NOW].sort_values("_deadline").drop(columns="_deadline")
            st.markdown("### 近期全校任务")
            if upcoming.empty:
                st.info("当前没有即将截止的全校任务。")
            else:
                st.caption(f"按截止时间展示最近 {min(7, len(upcoming))} 条任务，每条均附完成入口。")
                render_task_cards(upcoming, limit=7)
            st.markdown("### 功能入口")
            module_grid([
                ("🗓️", "任务日历", "按日期查看考试、作业和练习。", "calendar"),
                ("📚", "学科清单", "按开课单位与任务类型筛选。", "subjects"),
                ("✅", "今日待办", "按紧急程度安排处理顺序。", "todo"),
                ("🧾", "成绩与复查", "汇总成绩状态与复查入口。", "grades"),
                ("🧠", "错题本", "归类错因并关联练习建议。", "wrongbook"),
                ("📈", "分析", "查看个人冲突和负荷预警。", "analysis"),
            ])
    if personal_tab.open:
        with personal_tab:
            personal_overview()


def personal_overview() -> None:
    courses = read_csv(COURSES_OUTPUT)
    tasks = personal_tasks()
    if courses.empty or tasks.empty:
        st.warning("个人示范数据尚未生成，请运行 python src/personal_demo.py。")
        return
    st.markdown("### 我的课程（示范）")
    st.caption("信息工程学院 · 大数据管理与应用与金融工程双学位实验班；仅含课程字段，不含个人身份信息。")
    a, b, c = st.columns(3)
    a.metric("课程", f"{len(courses)} 门")
    b.metric("总学分", f"{courses['credit'].sum():g}")
    c.metric("开课单位", f"{courses['college'].nunique()} 个")
    grouped = courses.groupby("college")["course_name"].apply(lambda values: " · ".join(values)).reset_index()
    grouped.columns = ["开课单位", "课程"]
    st.dataframe(grouped, hide_index=True, width="stretch", alt="按开课单位分组的个人课程")
    st.markdown("### 今日待办与个人预警")
    graded = reminder.run(tasks, now=NOW)
    upcoming = graded[pd.to_datetime(graded["deadline"]) >= NOW].sort_values("deadline").head(5)
    left, right = st.columns([1.35, 1])
    with left:
        if upcoming.empty:
            st.success("当前没有待处理任务。")
        else:
            render_task_cards(upcoming)
    with right:
        try:
            conflicts = conflict.run(tasks)
            load = workload.run(tasks)
            st.metric("冲突提示", f"{len(conflicts)} 条")
            st.metric("示范任务峰值", f"{load['peak']['load']:.2f}", help=f"personal_tasks_demo.csv（36 条）结果；阈值 {load['threshold']}。冻结分析 personal_tasks.csv（20 条）的峰值为 1.2。")
        except (TypeError, ValueError) as exc:
            st.warning(f"个人任务暂时无法计算：{exc}")
    if st.button("查看完整个人课程", type="primary"):
        set_page("my_courses")


def page_calendar() -> None:
    hero("学生端 · 任务日历", "按日期查看任务", "选择一天，集中查看对应考试、作业、练习与视频任务。")
    tasks = school_tasks()
    if tasks.empty:
        st.info("当前没有可显示的任务。")
        return
    work = tasks.copy()
    work["deadline"] = pd.to_datetime(work["deadline"], errors="coerce")
    work = work.dropna(subset=["deadline"])
    default = work["deadline"].min().date()
    selected = st.date_input("选择日期", value=default)
    day = work[work["deadline"].dt.date == selected]
    st.metric("当日任务", len(day))
    if day.empty:
        st.info("所选日期暂无任务。")
    else:
        render_task_cards(day)


def page_subjects() -> None:
    hero("学生端 · 学科清单", "按学科聚合任务", "先选择开课单位，再按类型缩小范围。")
    tasks = school_tasks()
    if tasks.empty:
        st.info("当前没有可显示的任务。")
        return
    left, right = st.columns(2)
    college = left.selectbox("开课单位", ["全部"] + sorted(tasks["college"].dropna().unique().tolist()))
    task_type = right.selectbox("任务类型", ["全部"] + sorted(tasks["task_type"].dropna().unique().tolist()))
    keyword = st.text_input("搜索课程或任务标题", placeholder="输入关键词，如 数据结构 / 作业")
    view = tasks
    if college != "全部":
        view = view[view["college"] == college]
    if task_type != "全部":
        view = view[view["task_type"] == task_type]
    if keyword.strip():
        kw = keyword.strip()
        view = view[
            view["course_name"].astype(str).str.contains(kw, case=False, na=False)
            | view["title"].astype(str).str.contains(kw, case=False, na=False)
        ]
    st.caption(f"筛选结果共 {len(view)} 条")
    if view.empty:
        st.info("没有匹配的任务，换个关键词或放宽筛选条件试试。")
    else:
        st.caption(f"下方逐条展示前 {min(12, len(view))} 条，并在任务卡片底部标明入口。")
        render_task_cards(view, limit=12)


def page_todo() -> None:
    hero("学生端 · 今日待办", "先处理最紧迫的任务", "按任务类型与剩余时间计算优先级，空状态和过期任务均单独处理。")
    tasks = personal_tasks()
    if tasks.empty:
        st.info("当前没有个人任务。")
        return
    graded = reminder.run(tasks, now=NOW)
    for level, symbol in (("高", "🔴"), ("中", "🟠"), ("低", "🟢")):
        subset = graded[graded["level"] == level]
        with st.expander(f"{symbol} {level}优先级 · {len(subset)} 条", expanded=level == "高"):
            if subset.empty:
                st.caption("暂无任务")
            else:
                render_task_cards(subset)


def page_my_courses() -> None:
    hero("学生端 · 我的课程", "个人课程示范视图", "基于脱敏课程清单展示课程、学分、任务与个人预警。")
    personal_overview()


def page_grades() -> None:
    hero("学生端 · 成绩与复查", "统一查看成绩状态", "当前版本提供课程级入口，不存储学生成绩或其他身份信息。")
    courses = read_csv(COURSES_OUTPUT)
    if courses.empty:
        st.info("暂无课程清单。")
        return
    view = courses[["course_name", "college", "credit"]].copy()
    view["状态"] = "等待课程平台同步"
    st.dataframe(view.rename(columns={"course_name": "课程", "college": "开课单位", "credit": "学分"}), hide_index=True, width="stretch", alt="个人课程的成绩同步状态")


def page_wrongbook() -> None:
    hero("学生端 · 错题本", "把错误转化为练习线索", "按本地规则归类错因，并给出对应的练习建议。")
    if not WRONG_QUESTIONS_CSV.exists():
        st.info("暂无错题记录。")
        return
    result = wrongbook.run(pd.read_csv(WRONG_QUESTIONS_CSV))
    view = result["classified"]
    st.dataframe(display_frame(view[["knowledge_point", "cause", "cause_explain", "recommended_practice"]]), hide_index=True, width="stretch", alt="错因分类及对应练习建议")


def page_analysis() -> None:
    hero("学生端 · 分析", "个人冲突与负荷预警", "仅对个人任务集计算，避免把全校课程误判为单个学生的冲突。")
    tasks = personal_tasks()
    if tasks.empty:
        st.info("暂无个人任务。")
        return
    try:
        conflicts = conflict.run(tasks)
        result = workload.run(tasks)
    except (TypeError, ValueError) as exc:
        st.error(f"计算失败：{exc}")
        return
    a, b, c = st.columns(3)
    a.metric("冲突提示", len(conflicts))
    b.metric("示范任务峰值", f"{result['peak']['load']:.2f}", help="本页使用 personal_tasks_demo.csv（36 条）；冻结分析 personal_tasks.csv（20 条）峰值为 1.2。")
    c.metric("预警阈值", result["threshold"])
    st.markdown("### 冲突列表")
    if conflicts.empty:
        st.success("未发现冲突。")
    else:
        st.dataframe(display_frame(conflicts.astype(str)), hide_index=True, width="stretch", alt="个人任务冲突列表")
    st.markdown("### 七日负荷")
    daily = result["daily"].rename(columns={"date": "日期", "load": "负荷", "over_threshold": "超过阈值"})
    st.dataframe(daily, hide_index=True, width="stretch", alt="个人任务七日负荷与阈值状态")


def teacher_courses() -> list[str]:
    courses = read_csv(COURSES_OUTPUT)
    return courses["course_name"].head(6).tolist() if not courses.empty else ["算法分析与设计"]


def teacher_home() -> None:
    hero("教师工作台", f"统一管理 {st.session_state['year']} 的课程任务", "从一个清单查看、发布和导入任务；任务形式可以自定义，不强制套用模板。")
    assigned = sum(item["status"] == "已分派" for item in st.session_state["dispatches"])
    a, b, c = st.columns(3)
    a.metric("所授课程", len(teacher_courses()))
    b.metric("待确认分派", assigned)
    c.metric("自建任务", len(st.session_state["teacher_created"]))
    st.markdown("### 全部教师模块")
    module_grid([
        ("📋", "我的课程任务", "统一清单查看课程任务和上级分派。", "teacher_tasks"),
        ("➕", "发布任务", "预设类型与自定义类型均可。", "publish"),
        ("⬆️", "批量导入", "上传 CSV 并校验必要字段。", "import"),
        ("🧮", "成绩录入", "按课程进入成绩维护占位流程。", "grade_entry"),
    ], columns=4)
    st.markdown("### 待确认分派")
    assigned_rows = [item for item in st.session_state["dispatches"] if item["status"] == "已分派"]
    if not assigned_rows:
        st.success("当前没有待确认的分派。")
    else:
        st.dataframe(display_frame(pd.DataFrame(assigned_rows)), hide_index=True, width="stretch", alt="等待教师确认的上级分派任务")


def combined_teacher_tasks() -> pd.DataFrame:
    rows = []
    for item in st.session_state["dispatches"]:
        rows.append({"课程": item["course"], "类型": item["task_type"], "任务": item["title"], "截止时间": item["deadline"], "状态": item["status"], "来源": "统一分派"})
    for item in st.session_state["teacher_created"]:
        rows.append({"课程": item["course"], "类型": item["task_type"], "任务": item["title"], "截止时间": item["deadline"], "状态": item["status"], "来源": "教师创建"})
    return pd.DataFrame(rows)


def page_teacher_tasks() -> None:
    hero("教师端 · 我的课程任务", "统一任务清单", "在同一处查看上级分派与教师自建任务，并将分派内容确认或编辑后发布。")
    view = combined_teacher_tasks()
    if view.empty:
        st.info("任务清单为空，可前往“发布任务”新增。")
    else:
        st.dataframe(view, hide_index=True, width="stretch", alt="教师课程统一任务清单")
    pending = [item for item in st.session_state["dispatches"] if item["status"] == "已分派"]
    if pending:
        st.markdown("### 确认上级分派")
        selected_id = st.selectbox("选择分派任务", [item["id"] for item in pending], format_func=lambda value: next(f"{i['course']} · {i['title']}" for i in pending if i["id"] == value))
        item = next(item for item in pending if item["id"] == selected_id)
        with st.form("confirm_dispatch"):
            title = st.text_input("任务标题", value=item["title"])
            description = st.text_area("说明", value=item["description"])
            deadline = st.text_input("截止时间", value=item["deadline"])
            submit = st.form_submit_button("确认并发布", type="primary")
        if submit:
            try:
                pd.Timestamp(deadline)
            except (TypeError, ValueError):
                st.error("截止时间格式无效，请使用 YYYY-MM-DD HH:MM。")
            else:
                item.update({"title": title.strip(), "description": description.strip(), "deadline": deadline.strip(), "status": "已发布"})
                st.success("任务已发布，学生端现已可见。")
                st.rerun()


def publish_form() -> None:
    with st.form("publish_task", clear_on_submit=True):
        course = st.selectbox("课程", teacher_courses())
        type_choice = st.selectbox("任务类型", ["作业", "测试", "考试", "练习", "视频", "自定义"])
        custom_type = st.text_input("自定义类型名称", placeholder="例如：案例研讨、作品展示", disabled=type_choice != "自定义")
        title = st.text_input("任务标题")
        deadline = st.text_input("截止时间", placeholder="2026-12-31 23:59")
        description = st.text_area("任务说明")
        submitted = st.form_submit_button("发布任务", type="primary")
    if not submitted:
        return
    task_type = custom_type.strip() if type_choice == "自定义" else type_choice
    if not task_type or not title.strip():
        st.error("任务类型和标题不能为空。")
        return
    try:
        parsed = pd.Timestamp(deadline)
    except (TypeError, ValueError):
        st.error("截止时间格式无效，请使用 YYYY-MM-DD HH:MM。")
        return
    st.session_state["teacher_created"].append({
        "course": course, "task_type": task_type, "title": title.strip(),
        "deadline": parsed.strftime("%Y-%m-%d %H:%M"), "description": description.strip(), "status": "已发布",
    })
    st.success("任务已加入统一清单。")


def page_publish() -> None:
    hero("教师端 · 发布任务", "保留教学设计自由度", "可使用常见类型，也可自定义任务名称与形式。")
    publish_form()


def page_import() -> None:
    hero("教师端 · 批量导入", "批量加入课程任务", "上传 CSV 后先校验字段，确认无误再写入本次会话的统一清单。")
    st.caption("必要字段：course、task_type、title、deadline；可选字段：description。")
    upload = st.file_uploader("选择 CSV 文件", type=["csv"])
    if upload is None:
        st.info("尚未选择文件。")
        return
    try:
        frame = pd.read_csv(upload)
    except (UnicodeDecodeError, pd.errors.ParserError) as exc:
        st.error(f"文件无法解析：{exc}")
        return
    required = {"course", "task_type", "title", "deadline"}
    missing = sorted(required - set(frame.columns))
    if missing:
        st.error(f"缺少字段：{', '.join(missing)}")
        return
    invalid = pd.to_datetime(frame["deadline"], errors="coerce").isna()
    if invalid.any():
        st.error(f"有 {int(invalid.sum())} 行截止时间无效。")
        return
    st.dataframe(display_frame(frame.head(20)), hide_index=True, width="stretch", alt="待批量导入的课程任务预览")
    if st.button("确认导入", type="primary"):
        for _, row in frame.iterrows():
            st.session_state["teacher_created"].append({
                "course": str(row["course"]), "task_type": str(row["task_type"]),
                "title": str(row["title"]), "deadline": pd.Timestamp(row["deadline"]).strftime("%Y-%m-%d %H:%M"),
                "description": str(row.get("description", "")), "status": "已发布",
            })
        st.success(f"已导入 {len(frame)} 条任务。")


def page_grade_entry() -> None:
    hero("教师端 · 成绩录入", "按课程组织录入流程", "本轮保留流程入口，不创建真实学生成绩。")
    course = st.selectbox("选择课程", teacher_courses())
    st.info(f"已选择“{course}”。正式成绩字段和权限控制将在接入教务系统后启用。")


def admin_home() -> None:
    hero("管理员工作台", "配置年份，推动多层级任务流", "学科负责人统一分派，教师确认或编辑后发布，学生仅看到已发布任务。")
    dispatches = st.session_state["dispatches"]
    a, b, c = st.columns(3)
    a.metric("学年学期入口", len(st.session_state["year_configs"]))
    b.metric("累计分派", len(dispatches))
    c.metric("已发布", sum(item["status"] == "已发布" for item in dispatches))
    st.markdown("### 全部管理员模块")
    module_grid([
        ("🗂️", "年份配置", "新增或编辑学年学期及课程文件。", "years"),
        ("📨", "任务分派", "按学科、课程和教师统一下发。", "dispatch"),
        ("🔎", "分派状态总览", "追踪已分派、已发布与已截止。", "dispatch_status"),
        ("👥", "用户管理", "预留组织与角色维护入口。", "users"),
        ("🔁", "任务流说明", "分派 → 教师确认/编辑 → 学生可见。", "dispatch_status"),
    ])
    st.markdown("### 流程状态")
    status_counts = pd.Series([item["status"] for item in dispatches]).value_counts().rename_axis("状态").reset_index(name="数量")
    st.dataframe(status_counts, hide_index=True, width="stretch", alt="管理员任务分派状态数量")


def safe_data_reference(value: str) -> str | None:
    if not value.strip():
        return ""
    candidate = (ROOT / value.strip()).resolve()
    try:
        candidate.relative_to(ROOT.resolve())
    except ValueError:
        return None
    return str(candidate.relative_to(ROOT.resolve())).replace("\\", "/")


def page_years() -> None:
    hero("管理员端 · 年份配置", "维护学年学期入口", "可上传 CSV/XLSX 课程清单，或填写工程内相对路径；未配置年份会对其他角色显示空状态。")
    configs = st.session_state["year_configs"]
    st.dataframe(pd.DataFrame(configs).rename(columns={"label": "学年学期", "data_ref": "课程文件", "configured": "已配置"}), hide_index=True, width="stretch", alt="管理员维护的学年学期配置")
    add_tab, edit_tab = st.tabs(["新增学期", "编辑配置"])
    with add_tab:
        with st.form("add_year", clear_on_submit=True):
            school_year = st.text_input("学年", placeholder="2027-2028")
            term = st.selectbox("学期", ["第一学期", "第二学期"])
            data_ref = st.text_input("工程内相对路径（可留空）", placeholder="data/raw/course_catalog.xlsx")
            upload = st.file_uploader("或上传课程清单", type=["csv", "xlsx"], key="year_upload")
            submitted = st.form_submit_button("添加学期", type="primary")
        if submitted:
            label = f"{school_year.strip()} 学年{term}"
            if not re.fullmatch(r"\d{4}-\d{4}", school_year.strip()):
                st.error("学年格式应为 YYYY-YYYY。")
            elif any(item["label"] == label for item in configs):
                st.error("该学期已经存在。")
            else:
                reference = safe_data_reference(data_ref)
                if reference is None:
                    st.error("只能填写工程目录内的相对路径。")
                else:
                    if upload is not None:
                        suffix = Path(upload.name).suffix.lower()
                        filename = re.sub(r"[^0-9A-Za-z_-]", "_", school_year) + f"_{term}{suffix}"
                        target = DATA_PROCESSED / filename
                        target.write_bytes(upload.getvalue())
                        reference = str(target.relative_to(ROOT)).replace("\\", "/")
                    configs.append({"label": label, "data_ref": reference, "configured": bool(reference)})
                    st.success("学期入口已添加。")
                    st.rerun()
    with edit_tab:
        selected = st.selectbox("选择学期", [item["label"] for item in configs])
        item = next(item for item in configs if item["label"] == selected)
        new_reference = st.text_input("课程文件相对路径", value=item["data_ref"], key="edit_ref")
        if st.button("保存配置"):
            checked = safe_data_reference(new_reference)
            if checked is None:
                st.error("只能填写工程目录内的相对路径。")
            else:
                item.update({"data_ref": checked, "configured": bool(checked)})
                st.success("配置已更新。")
                st.rerun()


def page_dispatch() -> None:
    hero("管理员端 · 任务分派", "统一下发课程任务", "新建后状态为“已分派”；教师确认或编辑后转为“已发布”，随后学生端可见。")
    courses = read_csv(COURSES_OUTPUT)
    course_options = courses["course_name"].tolist() if not courses.empty else ["算法分析与设计"]
    with st.form("dispatch_task", clear_on_submit=True):
        subject = st.text_input("学科", value="信息技术")
        course = st.selectbox("课程", course_options)
        teacher = st.text_input("任课教师", placeholder="例如：何老师")
        task_type = st.selectbox("任务类型", ["作业", "测试", "考试", "练习", "视频", "自定义"])
        custom_type = st.text_input("自定义类型", disabled=task_type != "自定义")
        title = st.text_input("任务标题")
        deadline = st.text_input("截止时间", placeholder="2026-12-31 23:59")
        description = st.text_area("说明")
        submitted = st.form_submit_button("创建并分派", type="primary")
    if submitted:
        final_type = custom_type.strip() if task_type == "自定义" else task_type
        if not subject.strip() or not teacher.strip() or not final_type or not title.strip():
            st.error("学科、教师、任务类型和标题不能为空。")
            return
        try:
            parsed = pd.Timestamp(deadline)
        except (TypeError, ValueError):
            st.error("截止时间格式无效，请使用 YYYY-MM-DD HH:MM。")
            return
        next_id = f"F{len(st.session_state['dispatches']) + 1:03d}"
        st.session_state["dispatches"].append({
            "id": next_id, "course": course, "subject": subject.strip(), "task_type": final_type,
            "title": title.strip(), "deadline": parsed.strftime("%Y-%m-%d %H:%M"),
            "description": description.strip(), "teacher": teacher.strip(), "status": "已分派",
        })
        st.success(f"{next_id} 已分派给 {teacher.strip()}。")


def page_dispatch_status() -> None:
    hero("管理员端 · 分派状态总览", "跟踪任务流转", "状态机只允许从已分派进入已发布；超过截止时间后展示为已截止。")
    rows = []
    for item in st.session_state["dispatches"]:
        row = item.copy()
        if row["status"] == "已发布":
            try:
                if pd.Timestamp(row["deadline"]) < pd.Timestamp(NOW):
                    row["status"] = "已截止"
            except (TypeError, ValueError):
                pass
        rows.append(row)
    if not rows:
        st.info("暂无分派任务。")
        return
    frame = pd.DataFrame(rows)
    st.dataframe(frame.rename(columns={
        "id": "编号", "course": "课程", "subject": "学科", "task_type": "类型",
        "title": "任务", "deadline": "截止时间", "description": "说明",
        "teacher": "任课教师", "status": "状态",
    }), hide_index=True, width="stretch", alt="多层级任务分派状态总览")
    st.markdown("**流转规则：** 已分派 → 教师确认/编辑 → 已发布 → 到期后已截止")


def page_users() -> None:
    hero("管理员端 · 用户管理", "组织与角色入口", "本轮仅展示权限边界，不保存真实用户账号或身份信息。")
    st.info("预留：学院管理员、学科负责人、任课教师、学生四级组织关系。完整认证与教务系统对接不在本轮范围内。")


PAGE_FUNCS = {
    "calendar": page_calendar, "subjects": page_subjects, "todo": page_todo,
    "my_courses": page_my_courses, "grades": page_grades, "wrongbook": page_wrongbook,
    "analysis": page_analysis, "teacher_tasks": page_teacher_tasks, "publish": page_publish,
    "import": page_import, "grade_entry": page_grade_entry, "years": page_years,
    "dispatch": page_dispatch, "dispatch_status": page_dispatch_status, "users": page_users,
}


def main() -> None:
    st.set_page_config(page_title="课程任务协同中心", page_icon=":material/school:", layout="wide", initial_sidebar_state="expanded")
    init_state()
    if not st.session_state.get("logged_in"):
        login_page()
        return
    role = st.session_state["role"]
    if role not in ROLE_META:
        st.session_state["logged_in"] = False
        login_page()
        return
    apply_theme(role)
    page = render_sidebar(role)
    if page == "home":
        {"student": student_home, "teacher": teacher_home, "admin": admin_home}[role]()
    else:
        back_col, crumb_col = st.columns([1, 5])
        with back_col:
            st.button("← 返回首页", key="back_home", on_click=set_page, args=("home",))
        with crumb_col:
            label = next((name for name, value in NAV[role].items() if value == page), "")
            st.caption(f"当前位置：首页 / {label}")
        PAGE_FUNCS[page]()
