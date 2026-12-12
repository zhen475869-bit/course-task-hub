"""ROUND6 三角色课程任务平台界面。"""
from __future__ import annotations

from datetime import datetime
import hashlib
from pathlib import Path
import re
import sys

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent))
import conflict
import class_view
import notify
import reminder
import signup
import workload
import wrongbook
from class_view import DEFAULT_CLASS_NAME, load_class_registry
from config import ALL_TASKS_CSV, DATA_PROCESSED, REAL_EXAMS_CSV, ROOT, TYPE_WEIGHT, WRONG_QUESTIONS_CSV
from exporter import build_excel_download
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
    "urgency": "紧急度", "special_tip": "特别提示", "type_weight": "类型权重",
    "severity": "严重程度", "severity_label": "严重程度等级",
}
ROLE_META = {
    "student": {"name": "学生端", "icon": "🎓", "color": "#087E8B", "soft": "#E8F5F5"},
    "teacher": {"name": "教师端", "icon": "🧑‍🏫", "color": "#357A4C", "soft": "#EDF7EF"},
    "admin": {"name": "管理员端", "icon": "🧭", "color": "#6253A3", "soft": "#F0EEFA"},
}
NAV = {
    "student": {
        "首页": "home", "任务日历": "calendar", "班级任务筛选": "subjects",
        "今日待办": "todo", "我的课程": "my_courses", "成绩与复查": "grades",
        "错题本": "wrongbook", "分析": "analysis", "通知中心": "notifications",
    },
    "teacher": {
        "首页": "home", "我的课程任务": "teacher_tasks", "发布任务": "publish",
        "批量导入": "import", "成绩录入": "grade_entry", "通知中心": "notifications",
    },
    "admin": {
        "首页": "home", "全校任务总览": "school_overview", "班级管理": "class_manage",
        "年份配置": "years", "任务分派": "dispatch",
        "分派状态总览": "dispatch_status", "用户管理": "users",
        "通知中心": "notifications", "通知设置": "notify_settings",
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
    {"name": "刘梦真", "id": "202521180157", "role": "student", "password": "", "class_name": DEFAULT_CLASS_NAME},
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
    st.session_state.setdefault("notifications", notify.load_notifications())
    st.session_state.setdefault("notif_config", notify.load_smtp_config())
    st.session_state.setdefault("signups", signup.load_signups())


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


def current_class_name() -> str:
    """班级跟随当前账号，不在全局 session 中重复维护。"""
    account = st.session_state.get("account") or {}
    class_name = str(account.get("class_name", "")).strip()
    if class_name:
        return class_name
    return DEFAULT_CLASS_NAME if account.get("role") == "student" else "暂未分班"


def current_teacher_name() -> str:
    account = st.session_state.get("account") or {}
    return str(account.get("name", "")).strip()


def push_notification(atype: str, title: str, content: str, role: str, dedupe_key: str) -> dict:
    """发送站内通知；SMTP 配置存在时才尝试真实邮件，并记录真实结果。"""
    cfg = notify.load_smtp_config()
    if cfg is None:
        email_result = {"attempted": False, "success": False, "message": "未配置SMTP，邮件未发送"}
    else:
        recipient = str(cfg.get(f"{role}_email", "")).strip()
        success, message = notify.send_email(recipient, title, content)
        email_result = {"attempted": True, "success": success, "message": message}
    return notify.add_notification(
        atype, title, content, role=role, dedupe_key=dedupe_key,
        extra={"email": email_result},
    )


def add_deadline_notifications(tasks: pd.DataFrame) -> None:
    """为 24 小时内到期任务生成一次通知。"""
    if tasks.empty or "deadline" not in tasks:
        return
    for index, row in tasks.iterrows():
        deadline = pd.to_datetime(row.get("deadline"), errors="coerce")
        if pd.isna(deadline) or not (NOW <= deadline <= NOW + pd.Timedelta(hours=24)):
            continue
        task_id = str(row.get("task_id", "") or f"row-{index}")
        push_notification(
            "临近截止", f"任务即将截止：{row.get('title', '未命名任务')}",
            f"{row.get('course_name', '未注明课程')} 将于 {deadline.strftime('%Y-%m-%d %H:%M')} 截止。",
            "student", f"deadline:{task_id}:{deadline.isoformat()}",
        )


def task_identity(row, index) -> str:
    raw_id = str(row.get("task_id", "") or "").strip()
    if raw_id:
        return raw_id
    raw = "|".join(str(row.get(field, "")) for field in ("course_name", "title", "deadline"))
    return "task-" + hashlib.sha256(f"{index}|{raw}".encode("utf-8")).hexdigest()[:16]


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
                class_options = list(load_class_registry()) + ["暂未分班"]
                rclass_name = st.selectbox(
                    "班级",
                    class_options,
                    key="reg_class",
                    disabled=rrole_label != "学生端",
                    help="学生任务按班级课程隔离；教师和管理员无需选择班级。",
                )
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
                        account = {
                            "name": rname.strip(), "id": rid.strip(), "role": role_key, "password": rpassword,
                        }
                        if role_key == "student":
                            account["class_name"] = rclass_name
                        st.session_state["registered_accounts"].append(account)
                        st.success("注册成功！请切到「登录」，用刚才的姓名和学号登录。")


def render_sidebar(role: str) -> str:
    meta = ROLE_META[role]
    account = st.session_state.get("account") or {}
    st.sidebar.markdown(f"## {meta['icon']} 课程任务协同中心")
    st.sidebar.caption(meta["name"])
    if account:
        st.sidebar.success(f"欢迎，{account.get('name', '')}（{account.get('id', '')}）")
    unread = notify.unread_count(None if role == "admin" else role)
    st.sidebar.button(
        f"🔔 通知中心 ({unread})", key="sidebar_notifications", width="stretch",
        on_click=set_page, args=("notifications",),
    )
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
    class_name = current_class_name()
    hero("学生工作台", f"你好，欢迎查看 {st.session_state['year']}", "任务视图按登录账号所属班级隔离，只展示本班课程与个人任务。")
    if not year_ready():
        return
    all_tasks = read_csv(ALL_TASKS_CSV)
    stats = class_view.class_match_stats(all_tasks, class_name)
    tasks = class_view.class_tasks_view(class_name)
    add_deadline_notifications(tasks)
    st.markdown(f"### 我的班级任务 · {class_name}")
    a, b, c, d = st.columns(4)
    a.metric("班级课程", f"{stats['total_courses']} 门")
    b.metric("命中课程", f"{stats['matched_courses']} / {stats['total_courses']} 门")
    c.metric("命中公开任务", f"{stats['matched_tasks']} 条")
    d.metric("班级视图任务", f"{len(tasks)} 条", help="公开任务与个人任务合并去重后的数量。")
    if stats["unmatched_courses"]:
        st.info("以下课程暂无全校公开任务安排，以任课教师通知为准：" + "、".join(stats["unmatched_courses"]))
    if tasks.empty:
        st.info("当前班级暂无可显示任务。")
    else:
        upcoming = tasks.assign(_deadline=pd.to_datetime(tasks["deadline"], errors="coerce"))
        upcoming = upcoming[upcoming["_deadline"] >= NOW].sort_values("_deadline").drop(columns="_deadline")
        st.markdown("### 近期班级任务")
        render_task_cards(upcoming, limit=7) if not upcoming.empty else st.info("当前没有即将截止的班级任务。")

    st.markdown("### 个人预警（冻结分析口径）")
    frozen_personal = read_csv(PERSONAL_CSV)
    try:
        frozen_conflicts = conflict.run(frozen_personal)
        frozen_load = workload.run(frozen_personal)
        x, y, z = st.columns(3)
        x.metric("冲突提示", f"{len(frozen_conflicts)} 条")
        y.metric("峰值负荷", f"{frozen_load['peak']['load']:.1f}")
        z.metric("预警阈值", f"{frozen_load['threshold']:.1f}")
    except (TypeError, ValueError):
        st.caption("个人冻结分析暂不可用。")
    st.markdown("### 功能入口")
    module_grid([
        ("🗓️", "任务日历", "按日期查看本班考试、作业和练习。", "calendar"),
        ("📚", "班级任务筛选", "按课程、来源、紧急度与日期筛选。", "subjects"),
        ("✅", "今日待办", "按紧急程度安排处理顺序。", "todo"),
        ("🧾", "成绩与复查", "汇总成绩状态与复查入口。", "grades"),
        ("🧠", "错题本", "归类错因并关联练习建议。", "wrongbook"),
        ("📈", "分析", "查看个人冲突和负荷预警。", "analysis"),
    ])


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
    st.dataframe(grouped, hide_index=True, width="stretch")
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
    tasks = class_view.class_tasks_view(current_class_name())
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
    hero("学生端 · 班级任务筛选", "多维筛选本班任务", "按课程、类型、来源、紧急程度和截止日期集中筛选，并导出当前结果。")
    tasks = class_view.class_tasks_view(current_class_name())
    if tasks.empty:
        st.info("当前没有可显示的任务。")
        return
    valid = tasks.copy()
    valid["deadline"] = pd.to_datetime(valid["deadline"], errors="coerce")
    valid = valid.dropna(subset=["deadline"])
    if valid.empty:
        st.info("当前任务缺少可用的截止日期，暂时无法筛选。")
        return
    graded = reminder.run(valid, now=NOW)
    standard_types = {"考试", "作业", "练习", "视频"}
    graded["_type_group"] = graded["task_type"].where(graded["task_type"].isin(standard_types), "自定义")
    graded["_source_group"] = graded["source"].replace({"慕课系统": "慕课"})
    left, middle, right = st.columns(3)
    courses = left.multiselect("课程", sorted(graded["course_name"].dropna().unique()), key="class_filter_courses")
    task_types = middle.multiselect("任务类型", ["考试", "作业", "练习", "视频", "自定义"], key="class_filter_types")
    sources = right.multiselect(
        "来源",
        ["本科生院", "学习通", "PTA", "知到", "慕课", "阳光体育小程序", "教师录入"],
        key="class_filter_sources",
    )
    low, high = graded["deadline"].min().date(), graded["deadline"].max().date()
    urgency_col, date_col = st.columns([1, 2])
    levels = urgency_col.multiselect("紧急程度", ["高", "中", "低"], key="class_filter_levels")
    date_range = date_col.date_input("截止日期区间", value=(low, high), min_value=low, max_value=high, key="class_filter_dates")
    view = graded
    if courses:
        view = view[view["course_name"].isin(courses)]
    if task_types:
        view = view[view["_type_group"].isin(task_types)]
    if sources:
        view = view[view["_source_group"].isin(sources)]
    if levels:
        view = view[view["level"].isin(levels)]
    if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
        view = view[view["deadline"].dt.date.between(date_range[0], date_range[1])]
    view = view.drop(columns=["_type_group", "_source_group"], errors="ignore")
    st.caption(f"筛选结果共 {len(view)} 条")
    if view.empty:
        st.info("没有匹配的班级任务，请放宽筛选条件。")
    else:
        data, filename, mime = build_excel_download(view, "我的班级任务_筛选结果.xlsx", DISPLAY_COLUMNS)
        st.download_button("导出当前筛选结果", data=data, file_name=filename, mime=mime, type="primary")
        st.dataframe(display_frame(view), hide_index=True, width="stretch")
        st.markdown("### 任务参与确认")
        account = st.session_state.get("account") or {}
        confirmed = {
            (str(item.get("task_id")), str(item.get("student_id")))
            for item in signup.all_signups() if item.get("status") == "已确认"
        }
        for index, row in view.iterrows():
            task_id = task_identity(row, index)
            is_confirmed = (task_id, str(account.get("id", ""))) in confirmed
            with st.container(border=True):
                st.markdown(f"**{row.get('title', '未命名任务')}**")
                st.caption(f"课程：{row.get('course_name', '未注明')}　·　{'✅ 已确认参与' if is_confirmed else '尚未确认参与'}")
                if st.button(
                    "取消确认" if is_confirmed else "确认参与",
                    key=f"signup_{hashlib.sha256(task_id.encode('utf-8')).hexdigest()[:16]}",
                    type="secondary" if is_confirmed else "primary",
                ):
                    result = signup.toggle_signup(
                        task_id, row.get("title", "未命名任务"), row.get("course_name", "未注明"),
                        account.get("name", ""), account.get("id", ""),
                    )
                    st.success("已确认参与。" if result["status"] == "已确认" else "已取消确认。")
                    st.rerun()


def page_todo() -> None:
    hero("学生端 · 今日待办", "先处理最紧迫的任务", "按任务类型与剩余时间计算优先级，空状态和过期任务均单独处理。")
    tasks = personal_tasks()
    if tasks.empty:
        st.info("当前没有个人任务。")
        return
    graded = reminder.run(tasks, now=NOW)
    add_deadline_notifications(graded)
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
    st.dataframe(view.rename(columns={"course_name": "课程", "college": "开课单位", "credit": "学分"}), hide_index=True, width="stretch")


def page_wrongbook() -> None:
    hero("学生端 · 错题本", "把错误转化为练习线索", "按本地规则归类错因，并给出对应的练习建议。")
    if not WRONG_QUESTIONS_CSV.exists():
        st.info("暂无错题记录。")
        return
    result = wrongbook.run(pd.read_csv(WRONG_QUESTIONS_CSV))
    view = result["classified"]
    st.dataframe(display_frame(view[["knowledge_point", "cause", "cause_explain", "recommended_practice"]]), hide_index=True, width="stretch")


def page_analysis() -> None:
    hero("学生端 · 分析", "个人冲突与负荷预警", "仅对个人任务集计算，避免把全校课程误判为单个学生的冲突。")
    tasks = personal_tasks()
    if tasks.empty:
        st.info("暂无个人任务。")
        return
    try:
        conflicts = conflict.run(tasks, weighted=True)
        result = workload.run(tasks)
    except (TypeError, ValueError) as exc:
        st.error(f"计算失败：{exc}")
        return
    a, b, c = st.columns(3)
    a.metric("冲突提示", len(conflicts))
    b.metric("示范任务峰值", f"{result['peak']['load']:.2f}", help="本页使用 personal_tasks_demo.csv（36 条）；冻结分析 personal_tasks.csv（20 条）峰值为 1.2。")
    c.metric("预警阈值", result["threshold"])
    st.markdown("### 冲突列表")
    st.caption("严重程度按时段加权计算（早八/午间/晚间/夜间维护窗/考试周），为启发式规则，仅用于排序提醒，不改变冲突判定。")
    if conflicts.empty:
        st.success("未发现冲突。")
    else:
        for index, row in conflicts.iterrows():
            pair = f"{row.get('task_a', '')}|{row.get('task_b', '')}|{row.get('type', '')}"
            push_notification(
                "冲突预警", f"发现{row.get('type', '任务冲突')}",
                f"{row.get('task_a', '')} 与 {row.get('task_b', '')}；严重程度：{row.get('severity_label', '低')}（{row.get('severity', 1.0):.1f}）。",
                "student", "conflict:" + hashlib.sha256(pair.encode("utf-8")).hexdigest()[:20],
            )
        ordered = conflicts.sort_values("severity", ascending=False)
        st.dataframe(display_frame(ordered.astype(str)), hide_index=True, width="stretch")
    st.markdown("### 七日负荷")
    daily = result["daily"].rename(columns={"date": "日期", "load": "负荷", "over_threshold": "超过阈值"})
    st.dataframe(daily, hide_index=True, width="stretch")


def teacher_courses() -> list[str]:
    tasks = combined_teacher_tasks()
    if not tasks.empty:
        courses = tasks["课程"].dropna().astype(str).str.strip()
        result = [course for course in courses.drop_duplicates().tolist() if course]
        if result:
            return result
    return ["算法分析与设计"]


def teacher_home() -> None:
    hero("教师工作台", f"统一管理 {st.session_state['year']} 的课程任务", "从一个清单查看、发布和导入任务；任务形式可以自定义，不强制套用模板。")
    teacher = current_teacher_name()
    assigned = sum(
        item["status"] == "已分派" and item.get("teacher") == teacher
        for item in st.session_state["dispatches"]
    )
    own_created = sum(item.get("teacher") == teacher for item in st.session_state["teacher_created"])
    a, b, c = st.columns(3)
    a.metric("所授课程", len(teacher_courses()))
    b.metric("待确认分派", assigned)
    c.metric("自建任务", own_created)
    st.markdown("### 全部教师模块")
    module_grid([
        ("📋", "我的课程任务", "统一清单查看课程任务和上级分派。", "teacher_tasks"),
        ("➕", "发布任务", "预设类型与自定义类型均可。", "publish"),
        ("⬆️", "批量导入", "上传 CSV 并校验必要字段。", "import"),
        ("🧮", "成绩录入", "按课程进入成绩维护占位流程。", "grade_entry"),
    ], columns=4)
    st.markdown("### 待确认分派")
    assigned_rows = [
        item for item in st.session_state["dispatches"]
        if item["status"] == "已分派" and item.get("teacher") == teacher
    ]
    if not assigned_rows:
        st.success("当前没有待确认的分派。")
    else:
        st.dataframe(display_frame(pd.DataFrame(assigned_rows)), hide_index=True, width="stretch")


def combined_teacher_tasks() -> pd.DataFrame:
    rows = []
    teacher = current_teacher_name()
    for item in st.session_state["dispatches"]:
        if item.get("teacher") == teacher:
            rows.append({"课程": item["course"], "类型": item["task_type"], "任务": item["title"], "截止时间": item["deadline"], "状态": item["status"], "来源": "统一分派", "教师": teacher})
    for item in st.session_state["teacher_created"]:
        if item.get("teacher") == teacher:
            rows.append({"课程": item["course"], "类型": item["task_type"], "任务": item["title"], "截止时间": item["deadline"], "状态": item["status"], "来源": "教师创建", "教师": teacher})
    return pd.DataFrame(rows)


def page_teacher_tasks() -> None:
    hero("教师端 · 我的课程任务", "统一任务清单", "在同一处查看上级分派与教师自建任务，并将分派内容确认或编辑后发布。")
    view = combined_teacher_tasks()
    if view.empty:
        st.info("任务清单为空，可前往“发布任务”新增。")
    else:
        data, filename, mime = build_excel_download(view, "本人课程任务报表.xlsx")
        st.download_button("导出本人课程任务报表", data=data, file_name=filename, mime=mime, type="primary")
        st.dataframe(view, hide_index=True, width="stretch")
    pending = [
        item for item in st.session_state["dispatches"]
        if item["status"] == "已分派" and item.get("teacher") == current_teacher_name()
    ]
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
                push_notification(
                    "任务发布", f"新任务：{item['title']}",
                    f"{item['course']} 已发布任务，截止时间 {item['deadline']}。",
                    "student", f"published:dispatch:{item['id']}",
                )
                st.success("任务已发布，学生端现已可见。")
                st.rerun()
    st.markdown("### 报名确认名单")
    confirmed = [item for item in signup.all_signups() if item.get("status") == "已确认"]
    own_courses = set(view["课程"].dropna().astype(str)) if not view.empty else set(teacher_courses())
    confirmed = [item for item in confirmed if item.get("course") in own_courses]
    if not confirmed:
        st.info("本人课程暂未收到学生参与确认。")
    else:
        frame = pd.DataFrame(confirmed)[["course", "task_title", "student_name", "student_id", "time"]]
        st.dataframe(frame.rename(columns={
            "course": "课程", "task_title": "任务", "student_name": "学生",
            "student_id": "学号", "time": "确认时间",
        }), hide_index=True, width="stretch")
    st.caption("演示账号仅含一名学生，实际部署随账号库扩充；名单人数只取自真实确认记录。")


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
    new_task = {
        "course": course, "task_type": task_type, "title": title.strip(),
        "deadline": parsed.strftime("%Y-%m-%d %H:%M"), "description": description.strip(), "status": "已发布",
        "teacher": current_teacher_name(),
    }
    st.session_state["teacher_created"].append(new_task)
    task_key = hashlib.sha256(f"{course}|{title.strip()}|{new_task['deadline']}".encode("utf-8")).hexdigest()[:20]
    push_notification(
        "任务发布", f"新任务：{title.strip()}",
        f"{course} 已发布任务，截止时间 {new_task['deadline']}。",
        "student", f"published:teacher:{task_key}",
    )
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
    st.dataframe(display_frame(frame.head(20)), hide_index=True, width="stretch")
    if st.button("确认导入", type="primary"):
        for _, row in frame.iterrows():
            new_task = {
                "course": str(row["course"]), "task_type": str(row["task_type"]),
                "title": str(row["title"]), "deadline": pd.Timestamp(row["deadline"]).strftime("%Y-%m-%d %H:%M"),
                "description": str(row.get("description", "")), "status": "已发布",
                "teacher": current_teacher_name(),
            }
            st.session_state["teacher_created"].append(new_task)
            task_key = hashlib.sha256(f"{new_task['course']}|{new_task['title']}|{new_task['deadline']}".encode("utf-8")).hexdigest()[:20]
            push_notification(
                "任务发布", f"新任务：{new_task['title']}",
                f"{new_task['course']} 已发布任务，截止时间 {new_task['deadline']}。",
                "student", f"published:import:{task_key}",
            )
        st.success(f"已导入 {len(frame)} 条任务。")


def page_grade_entry() -> None:
    hero("教师端 · 成绩录入", "按课程组织录入流程", "本轮保留流程入口，不创建真实学生成绩。")
    course = st.selectbox("选择课程", teacher_courses())
    st.info(f"已选择“{course}”。正式成绩字段和权限控制将在接入教务系统后启用。")


def page_notifications() -> None:
    role = st.session_state["role"]
    hero("消息中心", "通知中心", "通知按角色隔离；管理员可查看全部通知，学生与教师只查看本角色消息。")
    all_items = list(st.session_state.get("notifications", []))
    visible = all_items if role == "admin" else [item for item in all_items if item.get("role") == role]
    visible.sort(key=lambda item: item.get("time", ""), reverse=True)
    if st.button("全部标为已读", disabled=not any(not item.get("read", False) for item in visible)):
        visible_ids = {item.get("id") for item in visible}
        for item in all_items:
            if item.get("id") in visible_ids:
                item["read"] = True
        notify.save_notifications(all_items)
        st.rerun()
    if not visible:
        st.info("当前没有通知。")
    for item in visible:
        icon = notify.NOTIFICATION_TYPES.get(item.get("type"), "🔔")
        with st.container(border=True):
            status = "未读" if not item.get("read", False) else "已读"
            st.markdown(f"{icon} **{item.get('title', '未命名通知')}**　`{status}`")
            st.write(item.get("content", ""))
            st.caption(f"{item.get('type', '通知')} · {item.get('time', '')}")
            email = item.get("extra", {}).get("email", {})
            if email:
                st.caption(f"邮件：{email.get('message', '无发送记录')}")
    if role in {"student", "teacher"}:
        if notify.load_smtp_config() is None:
            st.warning("未配置邮件推送，当前仅站内通知")
        else:
            st.success("邮件推送已开启；每次发送结果以对应通知中的真实记录为准。")


def page_notify_settings() -> None:
    hero("管理员端 · 通知设置", "SMTP 邮件推送", "SMTP 配置仅保存到本地 JSON，不上传、不进入 Git；云端无配置时自动保持仅站内通知。")
    current = notify.load_smtp_config() or {}
    if current:
        st.success("SMTP 已配置（授权码不回显）。")
    else:
        st.warning("SMTP 未配置，当前所有角色仅使用站内通知。")
    with st.form("smtp_settings"):
        server = st.text_input("SMTP 服务器", value=str(current.get("smtp_server", "")))
        port = st.number_input("SMTP 端口", min_value=1, max_value=65535, value=int(current.get("smtp_port", 587)))
        username = st.text_input("账号", value=str(current.get("username", "")))
        password = st.text_input("授权码", type="password", help="留空表示沿用已保存授权码。")
        use_tls = st.checkbox("使用 TLS", value=bool(current.get("use_tls", True)))
        from_addr = st.text_input("发件人", value=str(current.get("from_addr", "")))
        student_email = st.text_input("学生通知接收邮箱（演示）", value=str(current.get("student_email", "")))
        teacher_email = st.text_input("教师通知接收邮箱（演示）", value=str(current.get("teacher_email", "")))
        saved = st.form_submit_button("保存配置", type="primary")
    if saved:
        if not server.strip() or not from_addr.strip():
            st.error("SMTP 服务器和发件人不能为空。")
        elif not password and not current.get("password"):
            st.error("首次配置必须填写授权码。")
        else:
            cfg = {
                "smtp_server": server.strip(), "smtp_port": int(port), "username": username.strip(),
                "password": password or current.get("password", ""), "use_tls": use_tls,
                "from_addr": from_addr.strip(), "student_email": student_email.strip(),
                "teacher_email": teacher_email.strip(),
            }
            notify.save_smtp_config(cfg)
            st.session_state["notif_config"] = cfg
            st.success("SMTP 配置已保存到本地，授权码未在界面回显。")
            st.rerun()
    test_to = st.text_input("测试邮件收件人", key="smtp_test_to")
    if st.button("发送测试邮件", disabled=not test_to.strip()):
        success, message = notify.send_test_email(test_to)
        if success:
            st.success(message)
        else:
            st.error(f"测试邮件未发送：{message}")


def admin_home() -> None:
    hero("管理员工作台", "配置年份，推动多层级任务流", "学科负责人统一分派，教师确认或编辑后发布，学生仅看到已发布任务。")
    dispatches = st.session_state["dispatches"]
    a, b, c = st.columns(3)
    a.metric("学年学期入口", len(st.session_state["year_configs"]))
    b.metric("累计分派", len(dispatches))
    c.metric("已发布", sum(item["status"] == "已发布" for item in dispatches))
    st.markdown("### 全部管理员模块")
    module_grid([
        ("🏫", "全校任务总览", "查看全校任务指标并导出报表。", "school_overview"),
        ("🏷️", "班级管理", "维护班级与真实选课清单。", "class_manage"),
        ("🗂️", "年份配置", "新增或编辑学年学期及课程文件。", "years"),
        ("📨", "任务分派", "按学科、课程和教师统一下发。", "dispatch"),
        ("🔎", "分派状态总览", "追踪已分派、已发布与已截止。", "dispatch_status"),
        ("👥", "用户管理", "预留组织与角色维护入口。", "users"),
        ("🔁", "任务流说明", "分派 → 教师确认/编辑 → 学生可见。", "dispatch_status"),
    ])
    st.markdown("### 流程状态")
    status_counts = pd.Series([item["status"] for item in dispatches]).value_counts().rename_axis("状态").reset_index(name="数量")
    st.dataframe(status_counts, hide_index=True, width="stretch")


def page_school_overview() -> None:
    hero("管理员端 · 全校任务总览", "全校任务与官方考表口径", "全校数据仅对管理员开放，可查看近期任务并导出任务和冲突报表。")
    tasks = read_csv(ALL_TASKS_CSV)
    exams = read_csv(REAL_EXAMS_CSV)
    actual_units = exams["college"].nunique() if "college" in exams else 0
    actual_courses = exams["course_code"].nunique() if "course_code" in exams else 0
    deadlines = pd.to_datetime(tasks.get("deadline", pd.Series(dtype="object")), errors="coerce")
    soon = int(((deadlines >= NOW) & (deadlines <= NOW + pd.Timedelta(days=7))).sum())
    today = int((deadlines.dt.date == NOW.date()).sum()) if not deadlines.empty else 0
    a, b, c = st.columns(3)
    a.metric("统一任务", "1,167 条", help=f"冻结口径为 1,167 条；当前文件读取 {len(tasks):,} 条。")
    b.metric("官方考表开课单位", "17 个", help=f"冻结口径为 17 个；当前按开课单位去重得到 {actual_units} 个。")
    c.metric("官方课程", "211 门", help=f"冻结口径按课程代码去重；当前计算得到 {actual_courses} 门。")
    d, e, f = st.columns(3)
    d.metric("任务类型", f"{tasks['task_type'].nunique() if 'task_type' in tasks else 0} 类")
    e.metric("临近截止（7 天内）", f"{soon} 条")
    f.metric("今日到期", f"{today} 条")

    if st.button("导出全校任务 Excel", type="primary", help="报告含全校任务与冲突列表两个工作表；首次生成需要执行全量冲突检测。"):
        with st.spinner("正在生成全校任务与冲突报告…"):
            try:
                conflicts = conflict.run(tasks) if not tasks.empty else pd.DataFrame()
            except (TypeError, ValueError) as exc:
                st.error(f"冲突报告生成失败：{exc}")
            else:
                st.session_state["school_export"] = build_excel_download(
                    {"全校任务": tasks, "冲突列表": conflicts},
                    "全校任务与冲突报告.xlsx",
                    DISPLAY_COLUMNS,
                )
    if "school_export" in st.session_state:
        data, filename, mime = st.session_state["school_export"]
        st.download_button("下载全校任务 Excel", data=data, file_name=filename, mime=mime)
    upcoming = tasks.assign(_deadline=deadlines)
    upcoming = upcoming[upcoming["_deadline"] >= NOW].sort_values("_deadline").drop(columns="_deadline")
    st.markdown("### 近期全校任务")
    if upcoming.empty:
        st.info("当前没有即将截止的全校任务。")
    else:
        render_task_cards(upcoming, limit=7)


def page_class_manage() -> None:
    hero("管理员端 · 班级管理", "维护班级与课程注册表", "默认班级使用真实选课清单；新增班级会保存独立 CSV，不修改原始示范课程文件。")
    registry = load_class_registry()
    st.markdown("### 已注册班级")
    if not registry:
        st.info("当前没有班级记录。")
    for class_name, courses in registry.items():
        with st.expander(f"{class_name} · {len(courses)} 门课程", expanded=class_name == DEFAULT_CLASS_NAME):
            st.dataframe(display_frame(courses), hide_index=True, width="stretch")

    st.markdown("### 新增或更新班级")
    with st.form("class_upload_form"):
        class_name = st.text_input("班级名", placeholder="例如：信息工程学院·2026级数据科学实验班")
        upload = st.file_uploader("上传选课 CSV", type=["csv"], help="必要字段：course_name、college、course_code、credit")
        submitted = st.form_submit_button("保存班级", type="primary")
    if not submitted:
        return
    if upload is None:
        st.error("请先上传选课 CSV。")
        return
    try:
        courses = pd.read_csv(upload)
        target = class_view.register_class(class_name, courses)
    except (UnicodeDecodeError, pd.errors.ParserError, ValueError, OSError) as exc:
        st.error(f"班级保存失败：{exc}")
        return
    st.success(f"班级已保存，共 {len(courses)} 门课程；文件：{target.relative_to(ROOT).as_posix()}")
    st.rerun()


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
    st.dataframe(pd.DataFrame(configs).rename(columns={"label": "学年学期", "data_ref": "课程文件", "configured": "已配置"}), hide_index=True, width="stretch")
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
        push_notification(
            "分派待确认", f"待确认分派：{title.strip()}",
            f"{course} 有一项新分派，截止时间 {parsed.strftime('%Y-%m-%d %H:%M')}。",
            "teacher", f"dispatch:{next_id}",
        )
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
    }), hide_index=True, width="stretch")
    st.markdown("**流转规则：** 已分派 → 教师确认/编辑 → 已发布 → 到期后已截止")


def page_users() -> None:
    hero("管理员端 · 用户管理", "组织与角色入口", "本轮仅展示权限边界，不保存真实用户账号或身份信息。")
    st.info("预留：学院管理员、学科负责人、任课教师、学生四级组织关系。完整认证与教务系统对接不在本轮范围内。")


PAGE_FUNCS = {
    "calendar": page_calendar, "subjects": page_subjects, "todo": page_todo,
    "my_courses": page_my_courses, "grades": page_grades, "wrongbook": page_wrongbook,
    "analysis": page_analysis, "teacher_tasks": page_teacher_tasks, "publish": page_publish,
    "import": page_import, "grade_entry": page_grade_entry,
    "school_overview": page_school_overview, "class_manage": page_class_manage, "years": page_years,
    "dispatch": page_dispatch, "dispatch_status": page_dispatch_status, "users": page_users,
    "notifications": page_notifications, "notify_settings": page_notify_settings,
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
