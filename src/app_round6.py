"""三角色课程任务平台界面。"""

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
import hub_store as hub
import insights
import calendar_export
import os
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from html import escape
import workload
import wrongbook
from class_view import DEFAULT_CLASS_NAME, load_class_registry
from config import (
    ALL_TASKS_CSV,
    DATA_PROCESSED,
    REAL_EXAMS_CSV,
    ROOT,
    TYPE_WEIGHT,
    WRONG_QUESTIONS_CSV,
)
from exporter import build_excel_download
from personal_demo import TASKS_OUTPUT
from personal_view import PERSONAL_CSV
from parse_course_catalog import OUTPUT_CSV

DEFAULT_YEAR = "2026-2027 学年第一学期"
state = st.session_state


def local_now():
    try:
        tz = getattr(st.context, "timezone", None)
        if tz:
            return datetime.now(ZoneInfo(tz)).replace(tzinfo=None)
    except (ValueError, ZoneInfoNotFoundError):
        pass
    return datetime.now()


def clock():
    return state["clock"]


def demo():
    return state.account["id"] == DEMO_ACCOUNTS[0]["id"]


@st.fragment(run_every=15)
def monitor(snapshot, minute):
    if snapshot != hub.DB.stat().st_mtime_ns or (
        not state.replay and local_now().replace(second=0, microsecond=0) != minute
    ):
        st.rerun()


DISPLAY_COLUMNS = {
    "class_name": "班级",
    "version": "版本",
    "changed": "变更时间",
    "origin": "来源方式",
    "question_id": "题号",
    "severity": "严重程度",
    "basis": "数据性质",
    "task_id": "任务编号",
    "course_name": "课程",
    "college": "开课单位",
    "course_code": "课程代码",
    "task_type": "任务类型",
    "title": "标题",
    "source": "来源",
    "start_time": "开始时间",
    "end_time": "结束时间",
    "deadline": "截止时间",
    "entry_url": "入口",
    "weight": "权重",
    "status": "状态",
    "notes": "备注",
    "knowledge_point": "知识点",
    "cause": "错因",
    "cause_explain": "归因说明",
    "recommended_practice": "推荐练习",
    "type": "冲突类型",
    "task_a": "任务甲",
    "task_b": "任务乙",
    "time_a": "时间甲",
    "time_b": "时间乙",
    "detail": "说明",
    "count": "数量",
    "id": "编号",
    "course": "课程",
    "subject": "学科",
    "description": "说明",
    "teacher": "教师",
    "level": "优先级",
    "urgency": "紧急度",
    "special_tip": "特别提示",
    "type_weight": "类型权重",
}
ROLE_META = {
    "student": {"name": "学生端", "icon": "🎓", "color": "#087E8B", "soft": "#E8F5F5"},
    "teacher": {
        "name": "教师端",
        "icon": "🧑‍🏫",
        "color": "#357A4C",
        "soft": "#EDF7EF",
    },
    "admin": {"name": "管理员端", "icon": "🧭", "color": "#6253A3", "soft": "#F0EEFA"},
}
NAV = {
    "student": {
        "首页": "home",
        "任务日历": "calendar",
        "班级任务筛选": "subjects",
        "今日待办": "todo",
        "我的课程": "my_courses",
        "成绩与复查": "grades",
        "错题本": "wrongbook",
        "分析": "analysis",
        "通知中心": "notifications",
    },
    "teacher": {
        "首页": "home",
        "我的课程任务": "teacher_tasks",
        "发布任务": "publish",
        "批量导入": "import",
        "成绩录入": "grade_entry",
        "通知中心": "notifications",
    },
    "admin": {
        "首页": "home",
        "全校任务总览": "school_overview",
        "班级管理": "class_manage",
        "年份配置": "years",
        "任务分派": "dispatch",
        "分派状态总览": "dispatch_status",
        "用户管理": "users",
        "通知中心": "notifications",
        "通知设置": "notify_settings",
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
    "课程任务示范": ("课程示范样例", "", False),
}
# 演示账号：姓名 + 学号/工号即可登录，密码可留空（学校场景）
DEMO_ACCOUNTS = [
    {
        "name": "演示学生",
        "id": "S2026001",
        "role": "student",
        "password": "",
        "class_name": DEFAULT_CLASS_NAME,
    },
    {"name": "何老师", "id": "T2026001", "role": "teacher", "password": ""},
    {"name": "系统管理员", "id": "A2026001", "role": "admin", "password": ""},
]
ROLE_NAME_TO_KEY = {meta["name"]: key for key, meta in ROLE_META.items()}


def apply_theme(role: str | None = None) -> None:
    meta = ROLE_META.get(role, {"color": "#26547C", "soft": "#EEF4F8"})
    st.html(
        f"""
        <style>
        [data-testid="stAppDeployButton"] {{display:none;}}
        [data-testid="stFileUploaderDropzoneInstructions"] span {{font-size:0;}}
        [data-testid="stFileUploaderDropzoneInstructions"] span::after {{content:"拖放文件到这里";font-size:14px;}}
        [data-testid="stFileUploaderDropzone"] button {{font-size:0;}}
        [data-testid="stFileUploaderDropzone"] button::after {{content:"选取文件";font-size:14px;}}
        :root {{--brand:{meta["color"]};--brand-soft:{meta["soft"]};}}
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
    return frame.rename(
        columns={name: DISPLAY_COLUMNS.get(name, name) for name in frame.columns}
    )


def init_state() -> None:
    st.session_state.setdefault("logged_in", False)
    st.session_state.setdefault("account", None)
    st.session_state.setdefault("registered_accounts", [])
    st.session_state.setdefault("role", None)
    st.session_state.setdefault("page", "home")
    st.session_state.setdefault("year", DEFAULT_YEAR)
    st.session_state.setdefault(
        "year_configs",
        [
            {"label": DEFAULT_YEAR, "data_ref": OUTPUT_CSV.name, "configured": True},
            {"label": "2026-2027 学年第二学期", "data_ref": "", "configured": False},
            {"label": "2025-2026 学年第一学期", "data_ref": "", "configured": False},
        ],
    )
    hub.initialize(DEFAULT_CLASS_NAME)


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
    return "暂未分班"


def current_teacher_name() -> str:
    account = st.session_state.get("account") or {}
    return str(account.get("name", "")).strip()


def provenance(row):
    """按真实来源及数据库标识区分演示时间，不凭平台名称推断真伪。"""
    if row.get("source") == "本科生院":
        return "考表拟安排"
    if (
        row.get("source") == "阳光体育小程序"
        and row.get("title") == "体育必修课线上理论考试"
    ):
        return "体育部通知"
    if str(row.get("task_id", "")).startswith(("T", "F")):
        return "教师发布"
    return "模拟样例"


def add_deadline_notifications(tasks):
    if state.replay:
        return
    for row in tasks.itertuples():
        if provenance(row._asdict()) == "模拟样例":
            continue
        deadline = pd.to_datetime(row.deadline, errors="coerce")
        if clock() <= deadline <= clock() + pd.Timedelta(hours=24):
            hub.remind(
                state.account,
                row.task_id,
                row.title,
                deadline.strftime("%Y-%m-%d %H:%M"),
            )


def task_identity(row, index) -> str:
    raw_id = str(row.get("task_id", "") or "").strip()
    if raw_id:
        return raw_id
    raw = "|".join(
        str(row.get(field, "")) for field in ("course_name", "title", "deadline")
    )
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
        f'<div class="hero"><div class="eyebrow">{escape(kicker)}</div><h1>{escape(title)}</h1><p>{escape(description)}</p></div>',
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
    if source == "本科生院":
        st.caption("拟安排 · 请按教学班复核具体考试时间")
    if source == "阳光体育小程序" and row["title"] == "体育必修课线上理论考试":
        st.caption(
            "12月13日起，开放时刻看小程序。在线考试 → 我的考试。三次机会取最高分，占课程总评的10%。"
        )
        st.warning(reminder.grade(pd.DataFrame([row]), clock()).iloc[0].special_tip)
        st.link_button(
            "查看体育部通知", "https://tyb.zuel.edu.cn/2026/1207/c1890a449633/pagem.htm"
        )
    if source == "教师录入" and pd.notna(row.get("notes")):
        st.text(str(row["notes"]))
    if provenance(row) == "模拟样例":
        st.caption("模拟样例 · 时间为演示值，请以原平台为准。")
    name, url, clickable = PLATFORM_ENTRY.get(source, ("其他来源", "", False))
    if source == "本科生院" and str(row.get("entry_url", "")).startswith(
        "https://jwc.zuel.edu.cn/"
    ):
        url = str(row["entry_url"])
    if clickable and url:
        task_id = str(row.get("task_id", getattr(row, "name", "")) or "")
        st.link_button(
            f"前往 {name} →",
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
            deadline_text = (
                deadline.strftime("%Y-%m-%d %H:%M") if pd.notna(deadline) else "待通知"
            )
            st.caption(
                f"课程：{row.get('course_name', '未注明')}　·　"
                f"类型：{row.get('task_type', '未注明')}　·　"
                f"{'开考' if row.get('source') == '本科生院' else '截止'}：{deadline_text}　·　来源：{row.get('source', '未注明')}"
            )
            render_task_entry(row)


def login_page() -> None:
    apply_theme()

    hero(
        "COURSE TASK HUB",
        "课程任务协同中心",
        "中南财经政法大学 · 课程设计演示系统（非官方）。请使用下方演示身份，勿输入真实密码或成绩。",
    )
    _, center, _ = st.columns([1, 1.5, 1])
    with center:
        login_tab, register_tab = st.tabs(["登录", "注册"])
        with login_tab:
            with st.form("login_form"):
                name = st.text_input("姓名", placeholder="请输入姓名")
                sid = st.text_input("学号 / 工号", placeholder="请输入学号或工号")
                role_label = st.selectbox("身份", ["学生端", "教师端", "管理员端"])
                password = st.text_input(
                    "密码（可选）", type="password", placeholder="学校场景可留空"
                )
                submitted = st.form_submit_button(
                    "登录", type="primary", width="stretch"
                )
            if submitted:
                if not name.strip() or not sid.strip():
                    st.error("姓名和学号不能为空。")
                else:
                    account = find_account(
                        name.strip(),
                        sid.strip(),
                        ROLE_NAME_TO_KEY[role_label],
                        password,
                    )
                    if account:
                        do_login(account)
                    else:
                        st.error(
                            "姓名、学号或身份不匹配，请先注册，或使用下方演示账号。"
                        )
            st.caption("没有账号？切到「注册」；想快速体验，用下面的演示账号一键登录。")
            for account in DEMO_ACCOUNTS:
                meta = ROLE_META[account["role"]]
                if st.button(
                    f"演示登录 · {meta['name']}（{account['name']}）",
                    key=f"demo_{account['id']}",
                    width="stretch",
                ):
                    do_login(account)
        with register_tab:
            with st.form("register_form"):
                rname = st.text_input("姓名", key="reg_name", placeholder="请输入姓名")
                rid = st.text_input(
                    "学号 / 工号", key="reg_id", placeholder="请输入学号或工号"
                )
                rrole_label = st.selectbox(
                    "身份", ["学生端", "教师端", "管理员端"], key="reg_role"
                )
                class_options = list(load_class_registry()) + ["暂未分班"]
                rclass_name = st.selectbox(
                    "班级",
                    class_options,
                    key="reg_class",
                    disabled=rrole_label != "学生端",
                    help="学生任务按班级课程隔离；教师和管理员无需选择班级。",
                )
                rpassword = st.text_input(
                    "密码（可选，留空即可）", type="password", key="reg_pwd"
                )
                reg_submitted = st.form_submit_button(
                    "注册", type="primary", width="stretch"
                )
            if reg_submitted:
                if not rname.strip() or not rid.strip():
                    st.error("姓名和学号不能为空。")
                else:
                    role_key = ROLE_NAME_TO_KEY[rrole_label]
                    exists = any(
                        a["id"] == rid.strip()
                        for a in DEMO_ACCOUNTS + st.session_state["registered_accounts"]
                    )
                    if exists or (
                        role_key == "teacher"
                        and any(
                            a["name"] == rname.strip() and a["role"] == "teacher"
                            for a in DEMO_ACCOUNTS + state.registered_accounts
                        )
                    ):
                        st.warning("该学号已注册，请直接登录。")
                    else:
                        account = {
                            "name": rname.strip(),
                            "id": rid.strip(),
                            "role": role_key,
                            "password": rpassword,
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
        st.sidebar.success(
            f"欢迎，{account.get('name', '')}（{account.get('id', '')}）"
        )
    st.sidebar.toggle(
        "实验复现时间",
        key="replay",
        help="固定为 2026 年 12 月 10 日 09:00，暂停自动截止提醒。",
    )
    state.clock = datetime(2026, 12, 10, 9) if state.replay else local_now()
    st.sidebar.caption(
        f"{'实验时间' if state.replay else '电脑时间'} · {clock():%Y-%m-%d %H:%M}"
    )
    st.sidebar.button("刷新任务与通知", width="stretch")
    unread = (
        sum(not r["read"] for r in hub.inbox(account))
        if state.year == DEFAULT_YEAR
        else 0
    )
    st.sidebar.button(
        f"🔔 通知中心 ({unread})",
        key="sidebar_notifications",
        width="stretch",
        on_click=set_page,
        args=("notifications",),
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
    choice = st.sidebar.radio(
        "功能导航", labels_nav, index=labels_nav.index(current_label), key="nav_radio"
    )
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
    config = next(
        item for item in st.session_state["year_configs"] if item["label"] == label
    )
    if not config["configured"]:
        st.info("这个学期尚未绑定课程清单。管理员完成配置后，角色视图会自动启用。")
        return False
    return True


def student_tasks():
    group = current_class_name()
    tasks = class_view.class_tasks_view(group, include_demo=demo())
    rows = []
    for t in state.records:
        if t["status"] == "已发布" and t["class_name"] == group:
            rows.append(
                dict(
                    task_id=t["id"],
                    course_name=t["course"],
                    course_code="",
                    college="",
                    task_type=t["task_type"],
                    title=t["title"],
                    source="教师录入",
                    start_time="",
                    end_time="",
                    deadline=t["deadline"],
                    entry_url="",
                    weight=TYPE_WEIGHT.get(t["task_type"], 1) / 10,
                    status="已发布",
                    notes=t["description"],
                )
            )
    if rows:
        tasks = pd.concat([tasks, pd.DataFrame(rows)], ignore_index=True)
    if not tasks.empty:
        tasks.loc[
            pd.to_datetime(tasks.deadline, errors="coerce") < clock(), "status"
        ] = "已截止"
    return tasks


def personal_tasks():
    return read_csv(TASKS_OUTPUT) if demo() else student_tasks()


def student_home() -> None:
    class_name = current_class_name()
    hero(
        "学生工作台",
        f"你好，欢迎查看 {st.session_state['year']}",
        "按班级汇总考表、模拟任务与教师发布记录，正式安排请以原平台为准。",
    )
    if not year_ready():
        return
    all_tasks = read_csv(ALL_TASKS_CSV)
    stats = class_view.class_match_stats(all_tasks, class_name)
    tasks = student_tasks()
    add_deadline_notifications(tasks)
    st.markdown(f"### 我的班级任务 · {class_name}")
    a, b, c, d = st.columns(4)
    a.metric("班级课程", f"{stats['total_courses']} 门")
    b.metric("命中课程", f"{stats['matched_courses']} / {stats['total_courses']} 门")
    c.metric("匹配基准任务", f"{stats['matched_tasks']} 条")
    d.metric(
        "班级视图任务",
        f"{len(tasks)} 条",
        help="基准与示范任务合并后，加上教师已发布的记录。",
    )
    if stats["unmatched_courses"]:
        st.info(
            "以下课程未匹配基准数据，以任课教师通知为准："
            + "、".join(stats["unmatched_courses"])
        )
    if tasks.empty:
        st.info("当前班级暂无可显示任务。")
    else:
        upcoming = tasks.assign(
            _deadline=pd.to_datetime(tasks["deadline"], errors="coerce")
        )
        upcoming = (
            upcoming[upcoming["_deadline"] >= clock()]
            .sort_values("_deadline")
            .drop(columns="_deadline")
        )
        st.markdown("### 近期班级任务")
        render_task_cards(upcoming, limit=7) if not upcoming.empty else st.info(
            "当前没有即将截止的班级任务。"
        )

    if demo():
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
    module_grid(
        [
            ("🗓️", "任务日历", "按日期查看本班考试、作业和练习。", "calendar"),
            ("📚", "班级任务筛选", "按课程、来源、紧急度与日期筛选。", "subjects"),
            ("✅", "今日待办", "按紧急程度安排处理顺序。", "todo"),
            ("📚", "我的课程", "查看班级课程与学分。", "my_courses"),
            ("🔔", "通知中心", "查看截止提醒和改期记录。", "notifications"),
            ("🧾", "成绩与复查", "汇总成绩状态与复查入口。", "grades"),
            ("🧠", "错题本", "归类错因并关联练习建议。", "wrongbook"),
            ("📈", "分析", "查看个人冲突和负荷预警。", "analysis"),
        ]
    )


def personal_overview() -> None:
    courses = class_view.my_class_courses(current_class_name())
    tasks = personal_tasks()
    if courses.empty or tasks.empty:
        st.warning("个人示范数据尚未生成，请运行 python src/personal_demo.py。")
        return
    st.markdown("### 我的课程")
    st.caption(current_class_name())
    a, b, c = st.columns(3)
    a.metric("课程", f"{len(courses)} 门")
    b.metric("总学分", f"{courses['credit'].sum():g}")
    c.metric("开课单位", f"{courses['college'].nunique()} 个")
    grouped = (
        courses.groupby("college")["course_name"]
        .apply(lambda values: " · ".join(values))
        .reset_index()
    )
    grouped.columns = ["开课单位", "课程"]
    st.dataframe(grouped, hide_index=True, width="stretch")
    st.markdown("### 今日待办与个人预警")
    graded = reminder.run(tasks, now=clock())
    upcoming = (
        graded[pd.to_datetime(graded["deadline"]) >= clock()]
        .sort_values("deadline")
        .head(5)
    )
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
            st.metric(
                "示范任务峰值" if demo() else "班级任务峰值",
                f"{load['peak']['load']:.2f}",
                help=f"personal_tasks_demo.csv（36 条）结果；阈值 {load['threshold']}。冻结分析 personal_tasks.csv（20 条）的峰值为 1.2。",
            )
        except (TypeError, ValueError) as exc:
            st.warning(f"个人任务暂时无法计算：{exc}")
    st.button("查看分析详情", type="primary", on_click=set_page, args=("analysis",))


def page_calendar() -> None:
    hero(
        "学生端 · 任务日历",
        "按日期查看任务",
        "选择一天，集中查看对应考试、作业、练习与视频任务。",
    )
    tasks = student_tasks()
    if tasks.empty:
        st.info("当前没有可显示的任务。")
        return
    work = tasks.copy()
    work["deadline"] = pd.to_datetime(work["deadline"], errors="coerce")
    work = work.dropna(subset=["deadline"])
    default = clock().date()
    selected = st.date_input("选择日期", value=default)
    day = work[work["deadline"].dt.date == selected]
    st.metric("当日任务", len(day))
    if day.empty:
        st.info("所选日期暂无任务。")
    else:
        render_task_cards(day)


def page_subjects() -> None:
    hero(
        "学生端 · 班级任务筛选",
        "多维筛选本班任务",
        "按课程、类型、来源、紧急程度和截止日期集中筛选，并导出当前结果。",
    )
    tasks = student_tasks()
    if tasks.empty:
        st.info("当前没有可显示的任务。")
        return
    valid = tasks.copy()
    valid["deadline"] = pd.to_datetime(valid["deadline"], errors="coerce")
    valid = valid.dropna(subset=["deadline"])
    if valid.empty:
        st.info("当前任务缺少可用的截止日期，暂时无法筛选。")
        return
    graded = reminder.run(valid, now=clock())
    standard_types = {"考试", "作业", "练习", "视频", "测试"}
    graded["_type_group"] = graded["task_type"].where(
        graded["task_type"].isin(standard_types), "自定义"
    )
    graded["_source_group"] = graded["source"].replace({"慕课系统": "慕课"})
    graded["basis"] = graded.apply(provenance, axis=1)
    left, middle, right = st.columns(3)
    courses = left.multiselect(
        "课程",
        sorted(graded["course_name"].dropna().unique()),
        placeholder="全部课程",
        key="class_filter_courses",
    )
    task_types = middle.multiselect(
        "任务类型",
        ["考试", "作业", "练习", "视频", "测试", "自定义"],
        placeholder="所有类型",
        key="class_filter_types",
    )
    sources = right.multiselect(
        "来源",
        sorted(graded["_source_group"].dropna().unique()),
        placeholder="全部来源",
        key="class_filter_sources",
    )
    low, high = graded["deadline"].min().date(), graded["deadline"].max().date()
    urgency_col, date_col = st.columns([1, 2])
    levels = urgency_col.multiselect(
        "紧急程度",
        ["高", "中", "低"],
        placeholder="全部紧急程度",
        key="class_filter_levels",
    )
    date_range = date_col.date_input(
        "截止日期区间",
        value=(low, high),
        min_value=low,
        max_value=high,
        key=f"class_filter_dates_{low}_{high}",
    )
    hide_mock = st.checkbox(
        "排除模拟样例",
        key="hide_mock",
        help="只显示考表拟安排、体育部通知与本系统发布的班级任务。",
    )
    view = graded[graded.basis != "模拟样例"] if hide_mock else graded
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
    front = ["title", "course_name", "deadline", "basis", "source", "status", "level"]
    view = view.copy()
    for i, value in view.loc[view.basis == "体育部通知", "start_time"].items():
        view.at[i, "start_time"] = str(value)[:10] + "（具体时刻待确认）"
    view = view[front + [col for col in view if col not in front]]
    st.caption(
        f"共 {len(view)} 条。拟安排考表的截止时间代表开考时间。参与确认仅表示知悉，并非校方报名或交卷。"
    )
    if view.empty:
        st.info("没有匹配的班级任务，请放宽筛选条件。")
    else:
        data, filename, mime = build_excel_download(
            view, "我的班级任务_筛选结果.xlsx", DISPLAY_COLUMNS
        )
        st.download_button(
            "导出当前筛选结果", data=data, file_name=filename, mime=mime, type="primary"
        )
        st.dataframe(display_frame(view), hide_index=True, width="stretch")
        future = view.loc[view.deadline >= clock()]
        if not future.empty:
            st.download_button(
                "导出未截止任务到日历",
                calendar_export.render(future),
                file_name="课程提醒.ics",
                mime="text/calendar",
            )
            st.caption(
                "日历为一次性快照，包含已标识的模拟任务。改期后请重新导入，提醒由日历应用决定。"
            )
        st.markdown("### 任务参与确认")
        st.caption(
            "只有本系统教师发布的任务会进入该教师的确认名单。其他条目仅作个人记录。"
        )
        account = st.session_state.get("account") or {}
        confirmed = {(r["task"], r["sid"]) for r in hub.registrations()}

        for index, row in view.iterrows():
            task_id = task_identity(row, index)
            is_confirmed = (task_id, str(account.get("id", ""))) in confirmed
            with st.container(border=True):
                st.markdown(f"**{row.get('title', '未命名任务')}**")
                st.caption(
                    f"课程：{row.get('course_name', '未注明')}　·　{'✅ 已确认参与' if is_confirmed else '尚未确认参与'}"
                )
                if st.button(
                    "取消确认" if is_confirmed else "确认参与",
                    key=f"signup_{hashlib.sha256(task_id.encode('utf-8')).hexdigest()[:16]}",
                    disabled=not is_confirmed and row.deadline < clock(),
                    type="secondary" if is_confirmed else "primary",
                ):
                    version = next(
                        (t["version"] for t in state.records if t["id"] == task_id),
                        None,
                    )
                    act(hub.signup, account, row, not is_confirmed, clock(), version)


def page_todo() -> None:
    hero(
        "学生端 · 今日待办",
        "先处理最紧迫的任务",
        "按任务类型与剩余时间计算优先级，空状态和过期任务均单独处理。",
    )
    tasks = student_tasks()
    if not tasks.empty:
        tasks = tasks[pd.to_datetime(tasks.deadline) >= clock()]
    if tasks.empty:
        st.info("当前没有待处理任务。")
        return
    graded = reminder.run(tasks, now=clock())
    add_deadline_notifications(graded)
    for level, symbol in (("高", "🔴"), ("中", "🟠"), ("低", "🟢")):
        subset = graded[graded["level"] == level]
        with st.expander(
            f"{symbol} {level}优先级 · {len(subset)} 条", expanded=level == "高"
        ):
            if subset.empty:
                st.caption("暂无任务")
            else:
                render_task_cards(subset)


def page_my_courses() -> None:
    hero(
        "学生端 · 我的课程",
        "个人课程示范视图",
        "基于脱敏课程清单展示课程、学分、任务与个人预警。",
    )
    personal_overview()


def act(func, *args, **kwargs):
    try:
        func(*args, **kwargs)
    except (ValueError, OSError) as exc:
        st.error(str(exc))
        return
    state.flash = "操作已保存。"
    st.rerun()


def page_grades():
    teacher = state.role == "teacher"
    hero(
        "课程成绩",
        "成绩录入与答复" if teacher else "成绩与复查",
        "本地演练，仅显示教师发布且学生确认过的任务。请勿录入真实成绩。",
    )
    rows = hub.grades(state.account)
    if not rows:
        st.info(
            "暂无参与记录。教师先发布任务，学生在班级任务筛选中确认参与后即可登记。"
        )
        return
    i = st.selectbox(
        "参与记录",
        range(len(rows)),
        format_func=lambda i: rows[i]["title"] + " · " + rows[i]["sid"],
    )
    r = rows[i]
    st.write(r["status"] or "尚未登记")
    if r["score"] is not None:
        st.metric("本地演示成绩", r["score"])
    if r["reason"]:
        st.text("复查理由　" + r["reason"])
    if r["reply"]:
        st.text("教师反馈　" + r["reply"])
    if not teacher and (r["score"] is None or r["status"] == "待复查"):
        return
    with st.form(f"review_{r['task']}_{r['sid']}_{r['rev']}"):
        score = (
            st.number_input("分数", min_value=0.0, max_value=100.0, value=r["score"])
            if teacher
            else None
        )
        text = st.text_area("答复或评语" if teacher else "复查理由")
        if st.form_submit_button(
            "提交成绩与回复" if teacher else "申请复查", type="primary"
        ):
            act(hub.review, state.account, r, text, score)


def page_wrongbook() -> None:
    hero(
        "学生端 · 错题本",
        "把错误转化为练习线索",
        "根据测试样例的预设错因标签归类，并给出对应的练习建议。",
    )
    if not demo() or not WRONG_QUESTIONS_CSV.exists():
        st.info("暂无错题记录。")
        return
    result = wrongbook.run(pd.read_csv(WRONG_QUESTIONS_CSV))
    view = result["classified"]
    st.dataframe(
        display_frame(
            view[
                [
                    "question_id",
                    "knowledge_point",
                    "cause",
                    "cause_explain",
                    "recommended_practice",
                ]
            ]
        ),
        hide_index=True,
        width="stretch",
    )


def page_analysis():
    hero(
        "学生端 · 分析",
        "冲突与负荷预警",
        "演示账号可切换个人样本。其他账号按班级记录估算，需核对具体课序。",
    )
    tasks = personal_tasks()
    if demo():
        p = read_csv(PERSONAL_CSV)
        groups = insights.subsets(p)
        groups["个人示范"] = tasks
        tasks = groups[st.radio("分析样本", list(groups), horizontal=True)]
        st.caption(f"{len(tasks)} 条任务。基准含两条压力测试，不能视作本人真实冲突。")
        with st.expander("查看对照实验与全期峰值"):
            st.dataframe(insights.audit(p), hide_index=True, width="stretch")
            st.caption("去除压力测试后，再按课程、标题和截止时间去重，仅重算对照组。")
    if tasks.empty:
        st.info("暂无任务。")
        return
    try:
        conflicts = conflict.run(tasks, weighted=True)
        result = workload.run(tasks)
    except (ValueError, TypeError) as e:
        st.error(str(e))
        return
    a, b, c, d = st.columns(4)
    a.metric("冲突提示", len(conflicts))
    b.metric("七日窗口峰值", f"{result['peak']['load']:.4g}")
    c.metric("预警阈值", result["threshold"])
    d.metric("全期峰值", f"{workload.all_daily_load(tasks).load.max():.4g}")
    st.caption("七日窗口从任务最多的日期开始。严重程度仅用于排序。")
    daily = (
        result["daily"].set_index("date")[["load"]].rename(columns={"load": "每日负荷"})
    )
    daily.index = pd.to_datetime(daily.index).strftime("%m月%d日")
    st.line_chart(
        daily.assign(预警线=result["threshold"]),
        height=190,
        color=["#087E8B", "#CC6A35"],
    )
    st.dataframe(
        display_frame(
            conflicts.sort_values("severity", ascending=False)
            .astype(object)
            .fillna("")
            .astype(str)
        ),
        hide_index=True,
        width="stretch",
    )


def owned():
    return [t for t in state.records if t["teacher"] == current_teacher_name()]


def teacher_courses():
    return sorted({t["course"] for t in owned()})


def teacher_home() -> None:
    hero(
        "教师工作台",
        f"统一管理 {st.session_state['year']} 的课程任务",
        "从一个清单查看、发布和导入任务；任务形式可以自定义，不强制套用模板。",
    )
    teacher = current_teacher_name()
    assigned = sum(
        item["status"] == "已分派" and item.get("teacher") == teacher
        for item in st.session_state["dispatches"]
    )
    own_created = sum(
        item.get("teacher") == teacher for item in st.session_state["teacher_created"]
    )
    a, b, c = st.columns(3)
    a.metric("所授课程", len(teacher_courses()))
    b.metric("待确认分派", assigned)
    c.metric("自建任务", own_created)
    st.markdown("### 全部教师模块")
    module_grid(
        [
            ("📋", "我的课程任务", "统一清单查看课程任务和上级分派。", "teacher_tasks"),
            ("➕", "发布任务", "预设类型与自定义类型均可。", "publish"),
            ("⬆️", "批量导入", "上传 CSV 并校验必要字段。", "import"),
            ("🧮", "成绩录入", "登记演示成绩与答复复查。", "grade_entry"),
            ("🔔", "通知中心", "查看分派和复查通知。", "notifications"),
        ],
        columns=4,
    )
    st.markdown("### 待确认分派")
    assigned_rows = [
        item
        for item in st.session_state["dispatches"]
        if item["status"] == "已分派" and item.get("teacher") == teacher
    ]
    if not assigned_rows:
        st.success("当前没有待确认的分派。")
    else:
        st.dataframe(
            display_frame(pd.DataFrame(assigned_rows)), hide_index=True, width="stretch"
        )


def page_teacher_tasks():
    hero(
        "教师端 · 我的课程任务",
        "课程任务与参与记录",
        "任务按当前教师筛选，修改后保留每一版记录。",
    )
    rows = owned()
    if not rows:
        st.info("暂无任务。")
        return
    frame = pd.DataFrame(
        [
            {
                "任务": t["title"],
                "课程": t["course"],
                "状态": "已截止"
                if t["status"] == "已发布" and pd.Timestamp(t["deadline"]) < clock()
                else t["status"],
                "截止时间": t["deadline"],
                "版本": t["version"],
                "班级": t["class_name"],
                "来源": t["origin"],
            }
            for t in rows
        ]
    )
    st.dataframe(frame, hide_index=True, width="stretch")
    data, filename, mime = build_excel_download(frame, "教师任务.xlsx")
    st.download_button("导出本人任务", data, file_name=filename, mime=mime)
    for status in ["已分派", "已发布"]:
        pending = status == "已分派"
        options = {t["id"]: t for t in rows if t["status"] == status}
        if not options:
            continue
        key = st.selectbox(
            "选择分派任务" if pending else "选择已发布任务",
            list(options),
            format_func=lambda k, o=options: o[k]["title"] + " · " + o[k]["class_name"],
        )
        item = options[key]
        with st.form(f"edit_{key}_{item['version']}"):
            if pending:
                title = st.text_input("任务标题", item["title"])
                note = st.text_area("说明", item["description"])
            end = st.text_input(
                "截止时间" if pending else "新截止时间", item["deadline"]
            )
            if pending:
                if st.form_submit_button("确认并发布", type="primary"):
                    act(
                        hub.change,
                        item,
                        current_teacher_name(),
                        "发布",
                        title=title,
                        deadline=end,
                        description=note,
                    )
            else:
                if st.form_submit_button("保存改期", type="primary"):
                    act(hub.change, item, current_teacher_name(), "改期", deadline=end)
                if st.form_submit_button("撤销发布"):
                    act(hub.change, item, current_teacher_name(), "撤销")
    with st.expander("任务版本记录"):
        versions = [r for t in rows for r in hub.versions(t["id"])]
        st.dataframe(
            display_frame(
                pd.DataFrame(versions)[
                    ["title", "version", "deadline", "status", "changed"]
                ]
            ),
            hide_index=True,
        )
    st.subheader("参与确认名单")
    ids = {t["id"] for t in rows if t["status"] == "已发布"}
    confirmed = [
        {
            "任务": r["title"],
            "学号": r["sid"],
            "学生": r["student"],
            "确认时间": r["changed"],
        }
        for r in hub.registrations()
        if r["task"] in ids
    ]
    if confirmed:
        st.dataframe(pd.DataFrame(confirmed), hide_index=True)
    else:
        st.info("本人发布的任务暂无确认记录。")


def target():
    classes = load_class_registry()
    group = st.selectbox("目标班级", list(classes))
    return group, classes[group].course_name.dropna().unique().tolist()


def publication(admin=False):
    hero(
        "管理员端" if admin else "教师端",
        "统一分派" if admin else "发布课程任务",
        "保留原平台入口说明，按班级下发。",
    )
    group, courses = target()
    if not courses:
        st.info("请先配置课程。")
        return
    with st.form("create_task"):
        subject = st.text_input("学科", value="信息技术") if admin else "任课教师"
        course = st.selectbox("课程", courses)
        teacher = st.text_input("任课教师") if admin else current_teacher_name()
        kind = st.selectbox(
            "任务类型", ["作业", "练习", "考试", "视频", "测试", "自定义"]
        )
        custom = st.text_input("自定义类型名称")
        title = st.text_input("任务标题")
        end = st.text_input("截止时间", placeholder="2027-01-04 16:30")
        note = st.text_area("任务说明")
        if st.form_submit_button("创建并分派" if admin else "发布任务", type="primary"):
            act(
                hub.create,
                [
                    dict(
                        class_name=group,
                        subject=subject,
                        teacher=teacher,
                        course=course,
                        title=title,
                        deadline=end,
                        description=note,
                        task_type=custom if kind == "自定义" else kind,
                        origin="统一分派" if admin else "教师创建",
                        status="已分派" if admin else "已发布",
                    )
                ],
            )


def page_publish():
    publication()


def page_grade_entry():
    page_grades()


TASK_FIELDS = {
    "课程": "course",
    "任务类型": "task_type",
    "任务标题": "title",
    "截止时间": "deadline",
    "任务说明": "description",
}


def read_task_file(file, courses):
    """统一中英文表头，保留原文件行号，校验通过后才显示发布按钮。"""
    df = pd.read_csv(file, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    df.columns = [TASK_FIELDS.get(c.strip(), c.strip()) for c in df.columns]
    required = ["course", "task_type", "title", "deadline"]
    if df.columns.duplicated().any() or df.empty or not set(required) <= set(df):
        raise ValueError("缺少任务、必填列或中英文表头重复，请按模板填写。")
    for key in required:
        df[key] = df[key].str.strip()
    bad = df[required].eq("").any(axis=1) | ~df.course.isin(courses)
    if bad.any():
        rows = "、".join(str(i + 2) for i in df.index[bad][:10])
        raise ValueError(f"请核对第 {rows} 行的必填内容及所选班级的课程名称。")
    return df[[key for key in TASK_FIELDS.values() if key in df]].copy()


def page_import():
    hero(
        "教师端",
        "批量导入",
        "课程、任务类型、任务标题、截止时间为必填项，任务说明可留空。整批校验，任一错误均不写入。",
    )
    group, courses = target()
    st.download_button(
        "下载空白模板",
        (",".join(TASK_FIELDS) + "\r\n").encode("utf-8-sig"),
        file_name="课程任务导入模板.csv",
        mime="text/csv",
    )
    st.caption(
        "请保存为 UTF-8 编码的 CSV。截止时间示例为 2027-01-04 16:30。原英文表头仍可使用。"
    )
    with st.expander("核对本班课程名"):
        st.write("、".join(courses))
    file = st.file_uploader("任务文件", type=["csv"])
    if file is None:
        return
    try:
        df = read_task_file(file, courses)
    except (UnicodeError, pd.errors.EmptyDataError, pd.errors.ParserError):
        st.error("文件为空或格式错误，请按模板另存为 UTF-8 编码的 CSV。")
        return
    except ValueError as exc:
        st.error(str(exc))
        return
    st.caption(f"共 {len(df)} 条，预览前 20 条。确认后将向所选班级发布全部任务。")
    st.dataframe(
        df.head(20).rename(columns={v: k for k, v in TASK_FIELDS.items()}),
        hide_index=True,
    )
    if st.button("确认导入"):
        act(
            hub.create,
            [
                dict(
                    class_name=group,
                    teacher=current_teacher_name(),
                    course=r["course"],
                    title=r["title"],
                    deadline=r["deadline"],
                    task_type=r["task_type"],
                    description=r.get("description", ""),
                    origin="教师创建",
                    status="已发布",
                )
                for r in df.to_dict("records")
            ],
        )


def page_notifications():
    hero(
        "站内消息", "通知中心", "改期或撤销后，旧任务通知自动失效。已读状态按账号保存。"
    )
    messages = hub.inbox(state.account)
    if not notify.load_smtp_config():
        st.info("邮件未配置，仅站内通知。")
    if st.button("全部标为已读", disabled=not any(not r["read"] for r in messages)):
        act(hub.mark, state.account, messages)
    if not messages:
        st.info("暂无消息。")
    for r in messages:
        with st.container(border=True):
            st.markdown(("已读　" if r["read"] else "未读　") + r["title"])
            st.text(r["body"])
            st.caption(r["created"] + " · " + (r["email"] or "站内消息"))


def page_notify_settings() -> None:
    hero(
        "管理员端 · 通知设置",
        "SMTP 邮件推送",
        "SMTP 配置仅保存到本地 JSON，不上传、不进入 Git；云端无配置时自动保持仅站内通知。",
    )
    current = notify.load_smtp_config() or {}
    if current:
        st.success("SMTP 已配置（授权码不回显）。")
    else:
        st.warning("SMTP 未配置，当前所有角色仅使用站内通知。")
    if os.getenv("HUB_LOCAL_SMTP") != "1":
        st.caption("演示模式下关闭邮件配置和测试发送。")
        return
    with st.form("smtp_settings"):
        server = st.text_input("SMTP 服务器", value=str(current.get("smtp_server", "")))
        port = st.number_input(
            "SMTP 端口",
            min_value=1,
            max_value=65535,
            value=int(current.get("smtp_port", 587)),
        )
        username = st.text_input("账号", value=str(current.get("username", "")))
        password = st.text_input(
            "授权码", type="password", help="留空表示沿用已保存授权码。"
        )
        use_tls = st.checkbox("使用 TLS", value=bool(current.get("use_tls", True)))
        from_addr = st.text_input("发件人", value=str(current.get("from_addr", "")))
        student_email = st.text_input(
            "学生通知接收邮箱（演示）", value=str(current.get("student_email", ""))
        )
        teacher_email = st.text_input(
            "教师通知接收邮箱（演示）", value=str(current.get("teacher_email", ""))
        )
        saved = st.form_submit_button("保存配置", type="primary")
    if saved:
        if not server.strip() or not from_addr.strip():
            st.error("SMTP 服务器和发件人不能为空。")
        elif not password and not current.get("password"):
            st.error("首次配置必须填写授权码。")
        else:
            cfg = {
                "smtp_server": server.strip(),
                "smtp_port": int(port),
                "username": username.strip(),
                "password": password or current.get("password", ""),
                "use_tls": use_tls,
                "from_addr": from_addr.strip(),
                "student_email": student_email.strip(),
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
    hero(
        "管理员工作台",
        "配置年份，推动多层级任务流",
        "学科负责人统一分派，教师确认或编辑后发布，学生仅看到已发布任务。",
    )
    dispatches = st.session_state["dispatches"]
    a, b, c = st.columns(3)
    a.metric("学年学期入口", len(st.session_state["year_configs"]))
    b.metric("累计分派", len(dispatches))
    c.metric("已发布", sum(item["status"] == "已发布" for item in dispatches))
    st.markdown("### 全部管理员模块")
    module_grid(
        [
            ("🏫", "全校任务总览", "查看全校任务指标并导出报表。", "school_overview"),
            ("🏷️", "班级管理", "维护班级与真实选课清单。", "class_manage"),
            ("🗂️", "年份配置", "新增或编辑学年学期及课程文件。", "years"),
            ("📨", "任务分派", "按学科、课程和教师统一下发。", "dispatch"),
            ("🔎", "分派状态总览", "追踪已分派、已发布与已截止。", "dispatch_status"),
            ("👥", "用户管理", "核对当前会话的身份与班级。", "users"),
            ("🔔", "通知中心", "核对任务变更与站内提醒。", "notifications"),
            ("⚙️", "通知设置", "查看邮件可用状态。", "notify_settings"),
        ]
    )
    st.markdown("### 流程状态")
    status_counts = (
        pd.Series([item["status"] for item in dispatches])
        .value_counts()
        .rename_axis("状态")
        .reset_index(name="数量")
    )
    st.dataframe(status_counts, hide_index=True, width="stretch")


def page_school_overview() -> None:
    hero(
        "管理员端 · 全校任务总览",
        "全校任务与官方考表口径",
        "全校数据仅对管理员开放，按开考时段汇总场次，不跨学生计算冲突。",
    )
    tasks = read_csv(ALL_TASKS_CSV)
    exams = read_csv(REAL_EXAMS_CSV)
    actual_units = exams["college"].nunique() if "college" in exams else 0
    actual_courses = exams["course_code"].nunique() if "course_code" in exams else 0
    deadlines = pd.to_datetime(
        tasks.get("deadline", pd.Series(dtype="object")), errors="coerce"
    )
    soon = int(
        ((deadlines >= clock()) & (deadlines <= clock() + pd.Timedelta(days=7))).sum()
    )
    today = (
        int((deadlines.dt.date == clock().date()).sum()) if not deadlines.empty else 0
    )
    a, b, c = st.columns(3)
    a.metric(
        "统一任务",
        f"{len(tasks):,} 条",
        help=f"冻结口径为 1,167 条；当前文件读取 {len(tasks):,} 条。",
    )
    b.metric(
        "官方考表开课单位",
        f"{actual_units} 个",
        help=f"冻结口径为 17 个；当前按开课单位去重得到 {actual_units} 个。",
    )
    c.metric(
        "官方课程",
        f"{actual_courses} 门",
        help=f"冻结口径按课程代码去重；当前计算得到 {actual_courses} 门。",
    )
    d, e, f = st.columns(3)
    d.metric(
        "任务类型", f"{tasks['task_type'].nunique() if 'task_type' in tasks else 0} 类"
    )
    e.metric("临近截止（7 天内）", f"{soon} 条")
    f.metric("今日到期", f"{today} 条")

    if not exams.empty:
        slots = (
            exams.groupby(["exam_date", "start_time"], as_index=False)
            .size()
            .rename(
                columns={
                    "exam_date": "考试日期",
                    "start_time": "开考时间",
                    "size": "场次",
                }
            )
            .sort_values("场次", ascending=False)
        )
        top = slots.iloc[0]
        st.subheader("开考时段分布")
        st.caption(
            f"拟安排共 {len(exams)} 场。{top.iloc[0]} {top.iloc[1]} 同时开考 {top.iloc[2]} 场。"
        )
        freq = exams.groupby("exam_date").size().rename("场次")
        freq.index = pd.to_datetime(freq.index)
        st.bar_chart(
            freq.reindex(
                pd.date_range(freq.index.min(), freq.index.max()), fill_value=0
            ).rename(index=lambda day: day.strftime("%m月%d日")),
            color="#6253A3",
            height=200,
        )
        data, name, mime = build_excel_download(
            {"全校任务": tasks, "开考时段": slots}, "任务与时段.xlsx", DISPLAY_COLUMNS
        )
        st.download_button("导出全校任务 Excel", data, file_name=name, mime=mime)

    upcoming = tasks.assign(_deadline=deadlines)
    upcoming = (
        upcoming[upcoming["_deadline"] >= clock()]
        .sort_values("_deadline")
        .drop(columns="_deadline")
    )
    st.markdown("### 近期全校任务")
    if upcoming.empty:
        st.info("当前没有即将截止的全校任务。")
    else:
        render_task_cards(upcoming, limit=7)


def page_class_manage() -> None:
    hero(
        "管理员端 · 班级管理",
        "维护班级与课程注册表",
        "默认班级使用真实选课清单；新增班级会保存独立 CSV，不修改原始示范课程文件。",
    )
    registry = load_class_registry()
    st.markdown("### 已注册班级")
    if not registry:
        st.info("当前没有班级记录。")
    for class_name, courses in registry.items():
        with st.expander(
            f"{class_name} · {len(courses)} 门课程",
            expanded=class_name == DEFAULT_CLASS_NAME,
        ):
            st.dataframe(display_frame(courses), hide_index=True, width="stretch")

    st.markdown("### 新增或更新班级")
    with st.form("class_upload_form"):
        class_name = st.text_input(
            "班级名", placeholder="例如：信息工程学院·2026级数据科学实验班"
        )
        upload = st.file_uploader(
            "上传选课 CSV",
            type=["csv"],
            help="必要字段：course_name、college、course_code、credit",
        )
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
    st.success(
        f"班级已保存，共 {len(courses)} 门课程；文件：{target.relative_to(ROOT).as_posix()}"
    )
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
    hero(
        "管理员端 · 年份配置",
        "维护学年学期入口",
        "可上传 CSV/XLSX 课程清单，或填写工程内相对路径；未配置年份会对其他角色显示空状态。",
    )
    configs = st.session_state["year_configs"]
    st.dataframe(
        pd.DataFrame(configs).rename(
            columns={
                "label": "学年学期",
                "data_ref": "课程文件",
                "configured": "已配置",
            }
        ),
        hide_index=True,
        width="stretch",
    )
    add_tab, edit_tab = st.tabs(["新增学期", "编辑配置"])
    with add_tab:
        with st.form("add_year", clear_on_submit=True):
            school_year = st.text_input("学年", placeholder="2027-2028")
            term = st.selectbox("学期", ["第一学期", "第二学期"])
            data_ref = st.text_input(
                "工程内相对路径（可留空）", placeholder="data/raw/course_catalog.xlsx"
            )
            upload = st.file_uploader(
                "或上传课程清单", type=["csv", "xlsx"], key="year_upload"
            )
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
                        filename = (
                            re.sub(r"[^0-9A-Za-z_-]", "_", school_year)
                            + f"_{term}{suffix}"
                        )
                        target = DATA_PROCESSED / filename
                        target.write_bytes(upload.getvalue())
                        reference = str(target.relative_to(ROOT)).replace("\\", "/")
                    configs.append(
                        {
                            "label": label,
                            "data_ref": reference,
                            "configured": bool(reference),
                        }
                    )
                    st.success("学期入口已添加。")
                    st.rerun()
    with edit_tab:
        selected = st.selectbox("选择学期", [item["label"] for item in configs])
        item = next(item for item in configs if item["label"] == selected)
        new_reference = st.text_input(
            "课程文件相对路径", value=item["data_ref"], key="edit_ref"
        )
        if st.button("保存配置"):
            checked = safe_data_reference(new_reference)
            if checked is None:
                st.error("只能填写工程目录内的相对路径。")
            else:
                item.update({"data_ref": checked, "configured": bool(checked)})
                st.success("配置已更新。")
                st.rerun()


def page_dispatch():
    publication(True)


def page_dispatch_status() -> None:
    hero(
        "管理员端 · 分派状态总览",
        "跟踪任务流转",
        "教师确认发布后可改期或撤销，超过截止时间展示为已截止。",
    )
    rows = []
    for item in st.session_state["dispatches"]:
        row = item.copy()
        if row["status"] == "已发布":
            try:
                if pd.Timestamp(row["deadline"]) < pd.Timestamp(clock()):
                    row["status"] = "已截止"
            except (TypeError, ValueError):
                pass
        rows.append(row)
    if not rows:
        st.info("暂无分派任务。")
        return
    frame = pd.DataFrame(rows)
    st.dataframe(
        frame.rename(
            columns={
                "id": "编号",
                "course": "课程",
                "subject": "学科",
                "task_type": "类型",
                "title": "任务",
                "deadline": "截止时间",
                "description": "说明",
                "teacher": "任课教师",
                "status": "状态",
            }
        ),
        hide_index=True,
        width="stretch",
    )
    st.markdown("**流转规则：** 已分派 → 教师确认/编辑 → 已发布 → 到期后已截止")


def page_users():
    hero(
        "用户管理",
        "演示身份与班级",
        "注册仅保留在本次浏览器会话。原型没有接入学校认证，勿使用真实个人信息。",
    )
    st.dataframe(
        pd.DataFrame(
            [
                {
                    "账号": r["id"],
                    "显示名": r["name"],
                    "身份": ROLE_META[r["role"]]["name"],
                    "班级": r.get("class_name", "—"),
                }
                for r in DEMO_ACCOUNTS + state.registered_accounts
            ]
        ),
        hide_index=True,
    )


PAGE_FUNCS = {
    "calendar": page_calendar,
    "subjects": page_subjects,
    "todo": page_todo,
    "my_courses": page_my_courses,
    "grades": page_grades,
    "wrongbook": page_wrongbook,
    "analysis": page_analysis,
    "teacher_tasks": page_teacher_tasks,
    "publish": page_publish,
    "import": page_import,
    "grade_entry": page_grade_entry,
    "school_overview": page_school_overview,
    "class_manage": page_class_manage,
    "years": page_years,
    "dispatch": page_dispatch,
    "dispatch_status": page_dispatch_status,
    "users": page_users,
    "notifications": page_notifications,
    "notify_settings": page_notify_settings,
}


def main() -> None:
    st.set_page_config(
        page_title="课程任务协同中心",
        page_icon=":material/school:",
        layout="wide",
        initial_sidebar_state="expanded",
    )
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
    if state.year != DEFAULT_YEAR and page not in {"years", "notify_settings", "users"}:
        st.info("当前学期尚无可用任务。")
        return
    state.records = hub.records()
    state.dispatches = [t for t in state.records if t["origin"] == "统一分派"]
    state.teacher_created = [t for t in state.records if t["origin"] == "教师创建"]
    if page in {
        "home",
        "subjects",
        "todo",
        "notifications",
        "dispatch_status",
        "school_overview",
    }:
        monitor(hub.DB.stat().st_mtime_ns, clock().replace(second=0, microsecond=0))
    if "flash" in state:
        st.success(state.pop("flash"))
    if page == "home":
        {"student": student_home, "teacher": teacher_home, "admin": admin_home}[role]()
    else:
        back_col, crumb_col = st.columns([1, 5])
        with back_col:
            st.button("← 返回首页", key="back_home", on_click=set_page, args=("home",))
        with crumb_col:
            label = next(
                (name for name, value in NAV[role].items() if value == page), ""
            )
            st.caption(f"当前位置：首页 / {label}")
        PAGE_FUNCS[page]()


if __name__ == "__main__":
    main()
