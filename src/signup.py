"""学生任务报名确认的本地持久化逻辑。"""
from __future__ import annotations

from datetime import datetime
import json

from config import DATA_PROCESSED


SIGNUPS_PATH = DATA_PROCESSED / "signups.json"


def _session_state():
    try:
        import streamlit as st
        if not st.runtime.exists():
            return None
        return st.session_state
    except (ImportError, RuntimeError):
        return None


def load_signups() -> list:
    if not SIGNUPS_PATH.exists():
        return []
    try:
        value = json.loads(SIGNUPS_PATH.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return []
    return value if isinstance(value, list) else []


def save_signups(items) -> None:
    values = list(items)
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    SIGNUPS_PATH.write_text(json.dumps(values, ensure_ascii=False, indent=2), encoding="utf-8")
    state = _session_state()
    if state is not None:
        state["signups"] = values


def _items() -> list:
    state = _session_state()
    if state is not None and "signups" in state:
        return list(state["signups"])
    return load_signups()


def toggle_signup(task_id, task_title, course, student_name, student_id) -> dict:
    """对同一学生与任务切换已确认/已取消状态并返回最新记录。"""
    items = _items()
    task_key, student_key = str(task_id), str(student_id)
    record = next(
        (item for item in items if str(item.get("task_id")) == task_key and str(item.get("student_id")) == student_key),
        None,
    )
    status = "已取消" if record and record.get("status") == "已确认" else "已确认"
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    if record is None:
        record = {
            "task_id": task_key, "task_title": str(task_title), "course": str(course),
            "student_name": str(student_name), "student_id": student_key,
        }
        items.append(record)
    record.update({"task_title": str(task_title), "course": str(course), "status": status, "time": now})
    save_signups(items)
    return record.copy()


def signups_for_course(course) -> list:
    return [item for item in _items() if item.get("course") == course and item.get("status") == "已确认"]


def all_signups() -> list:
    return list(_items())
