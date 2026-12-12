"""班级课程注册、任务匹配与学生班级视图。"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd

from config import ALL_TASKS_CSV, DATA_PROCESSED, ROOT
from personal_demo import COURSES_OUTPUT, TASKS_OUTPUT
from personal_view import PERSONAL_CSV

DEFAULT_CLASS_NAME = "信息工程学院·大数据管理与应用与金融工程双学位实验班"
REGISTRY_PATH = DATA_PROCESSED / "class_registry.json"
COURSE_COLUMNS = ["course_name", "college", "course_code", "credit"]


def _read_csv(path: Path) -> pd.DataFrame:
    try:
        return pd.read_csv(path) if path.exists() else pd.DataFrame()
    except (
        OSError,
        pd.errors.EmptyDataError,
        pd.errors.ParserError,
        UnicodeDecodeError,
    ):
        return pd.DataFrame()


def _default_registry_paths() -> dict[str, str]:
    return {
        DEFAULT_CLASS_NAME: str(COURSES_OUTPUT.relative_to(ROOT)).replace("\\", "/")
    }


def _load_registry_paths() -> dict[str, str]:
    paths = _default_registry_paths()
    if not REGISTRY_PATH.exists():
        return paths
    try:
        saved = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return paths
    if isinstance(saved, dict):
        for class_name, relative_path in saved.items():
            if (
                isinstance(class_name, str)
                and class_name.strip()
                and isinstance(relative_path, str)
            ):
                paths[class_name.strip()] = relative_path
    return paths


def _resolve_registry_path(relative_path: str) -> Path | None:
    candidate = (ROOT / relative_path).resolve()
    try:
        candidate.relative_to(ROOT.resolve())
    except ValueError:
        return None
    return candidate


def load_class_registry() -> dict[str, pd.DataFrame]:
    """返回班级名到课程清单的映射；损坏或空文件返回空表。"""
    registry: dict[str, pd.DataFrame] = {}
    for class_name, relative_path in _load_registry_paths().items():
        path = _resolve_registry_path(relative_path)
        frame = _read_csv(path) if path is not None else pd.DataFrame()
        for column in COURSE_COLUMNS:
            if column not in frame.columns:
                frame[column] = pd.Series(
                    dtype="float64" if column == "credit" else "object"
                )
        registry[class_name] = frame[COURSE_COLUMNS].copy()
    return registry


def my_class_courses(class_name: str) -> pd.DataFrame:
    """返回指定班级的标准课程清单。"""
    frame = load_class_registry().get(class_name)
    if frame is None:
        return pd.DataFrame(columns=COURSE_COLUMNS)
    return frame.copy()


def match_class_tasks(all_tasks: pd.DataFrame, class_name: str) -> pd.DataFrame:
    """按课程代码优先、名称回退规则筛出本班任务。"""
    if all_tasks.empty:
        return all_tasks.copy()
    courses = my_class_courses(class_name)
    if courses.empty or not {"course_code", "course_name"}.issubset(all_tasks.columns):
        return all_tasks.iloc[0:0].copy()

    codes = set(courses["course_code"].fillna("").astype(str).str.strip()) - {""}
    names = set(courses["course_name"].fillna("").astype(str).str.strip()) - {""}
    task_codes = all_tasks["course_code"].fillna("").astype(str).str.strip()
    task_names = all_tasks["course_name"].fillna("").astype(str).str.strip()
    matched = task_codes.isin(codes) | (task_codes.eq("") & task_names.isin(names))
    result = all_tasks.copy()
    # 两类体育课分别选课，仅此联合通知适用两者。
    eligible = names & {"体育专项（1）", "公共体育（1）"}
    if eligible and {"title", "source"} <= set(all_tasks):
        joint = (all_tasks.title == "体育必修课线上理论考试") & (
            all_tasks.source == "阳光体育小程序"
        )
        result.loc[joint, "course_name"] = sorted(eligible)[0]
        matched |= joint
    return result.loc[matched].reset_index(drop=True)


def class_match_stats(all_tasks: pd.DataFrame, class_name: str) -> dict:
    """返回课程和任务匹配统计，并透明列出没有公开任务的课程。"""
    courses = my_class_courses(class_name)
    matched = match_class_tasks(all_tasks, class_name)
    hit_names: set[str] = set()
    if not matched.empty:
        course_by_code = {
            str(row["course_code"]).strip(): str(row["course_name"]).strip()
            for _, row in courses.iterrows()
            if pd.notna(row["course_code"]) and str(row["course_code"]).strip()
        }
        hit_codes = set(matched["course_code"].fillna("").astype(str).str.strip()) - {
            ""
        }
        hit_names.update(
            course_by_code[code] for code in hit_codes if code in course_by_code
        )
        hit_names.update(
            matched.loc[
                matched["course_code"].fillna("").astype(str).str.strip().eq(""),
                "course_name",
            ]
            .dropna()
            .astype(str)
            .str.strip()
        )
    course_names = courses["course_name"].dropna().astype(str).str.strip().tolist()
    return {
        "class_name": class_name,
        "total_courses": len(courses),
        "matched_courses": len(set(course_names) & hit_names),
        "matched_tasks": len(matched),
        "unmatched_courses": [name for name in course_names if name not in hit_names],
    }


def _deduplicate_tasks(tasks: pd.DataFrame) -> pd.DataFrame:
    if tasks.empty:
        return tasks.copy()
    result = tasks.copy()
    if "task_id" in result.columns:
        task_ids = result["task_id"].fillna("").astype(str).str.strip()
        keep = task_ids.eq("") | ~task_ids.duplicated()
        result = result.loc[keep].copy()
    if {"course_name", "title"}.issubset(result.columns):
        keys = (
            result["course_name"].fillna("").astype(str).str.strip()
            + "\x1f"
            + result["title"].fillna("").astype(str).str.strip()
        )
        result = result.loc[~keys.duplicated()].copy()
    return result.reset_index(drop=True)


def class_tasks_view(class_name: str, include_demo=True) -> pd.DataFrame:
    """合并全校匹配任务和个人示范任务，并按两级业务键去重。"""
    matched = match_class_tasks(_read_csv(ALL_TASKS_CSV), class_name)
    if class_name != DEFAULT_CLASS_NAME or not include_demo:
        return _deduplicate_tasks(matched)
    personal = _read_csv(TASKS_OUTPUT)
    if personal.empty:
        personal = _read_csv(PERSONAL_CSV)
    if matched.empty and personal.empty:
        return pd.DataFrame()
    return _deduplicate_tasks(
        pd.concat([matched, personal], ignore_index=True, sort=False)
    )


def register_class(class_name: str, courses: pd.DataFrame) -> Path:
    """校验并持久化一个班级课程表，注册表只保存工程内相对路径。"""
    name = class_name.strip()
    if not name:
        raise ValueError("班级名不能为空")
    missing = sorted(set(COURSE_COLUMNS) - set(courses.columns))
    if missing:
        raise ValueError(f"缺少字段：{', '.join(missing)}")
    if name in (DEFAULT_CLASS_NAME, "暂未分班"):
        raise ValueError("请使用独立班级名，保留默认演示班级。")
    clean = courses[COURSE_COLUMNS].copy()
    clean["credit"] = pd.to_numeric(clean["credit"], errors="coerce")
    if (
        clean.isna().any().any()
        or (clean["credit"] < 0).any()
        or clean["course_code"].duplicated().any()
    ):
        raise ValueError("请检查课程代码是否唯一、学分是否有效及是否有空值。")
    if clean.empty:
        raise ValueError("课程清单不能为空")
    digest = hashlib.sha256(name.encode("utf-8")).hexdigest()[:12]
    target = DATA_PROCESSED / f"class_{digest}.csv"
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    clean.to_csv(target, index=False, encoding="utf-8-sig")
    paths = _load_registry_paths()
    paths[name] = str(target.relative_to(ROOT)).replace("\\", "/")
    REGISTRY_PATH.write_text(
        json.dumps(paths, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return target
