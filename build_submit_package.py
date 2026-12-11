# -*- coding: utf-8 -*-
"""
一键构建课程作业提交文件夹（幂等，可反复运行）。

用途：把工程里「老师要求提交的五件套」单独复制到课程作业专用目录。
每次工程有更新（Codex 改完、补了录屏/截图、报告重导），重跑一次本脚本即可同步刷新，
交付文件夹保持最新，不必手工搬文件。

用法：
    python build_submit_package.py

安全边界：
    - 只创建/原位覆盖「大数据Python期末作业」下的固定子目录，绝不触碰桌面顶层或考试平台。
    - 本轮遵守零删除边界；目标已存在时只覆盖白名单同名文件，并拒绝任何非白名单残留。
    - 本脚本自身、复评/交接/日志/监控等过程文件一律不进交付包。
"""
from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PKG_NAME = "学号待替换_姓名待替换_课程任务统一管理平台"
DELIVERY_PARENT = Path.home() / "Desktop" / "大二期末" / "大数据Python期末作业"
PKG_DIR = DELIVERY_PARENT / PKG_NAME

# 老师要求的最终命名为「学号_姓名_项目简称.zip」。本轮用户明确只生成文件夹，
# 所以保留待替换文件夹名；学号姓名由用户提交前替换，如老师届时明文要求压缩，
# 由用户本人另行完成，本脚本不会自动生成压缩文件。

# 交付白名单：老师第四部分要求的五件套 + 支撑目录
# demo_2min.mp4 / ai_log_shots 为「本人补交件」，存在即自动纳入，不存在则跳过并提示
INCLUDE_FILES = [
    "report.md", "report.docx", "report.pdf", "README.md", "ai_log.md",
    "requirements.txt", "DEPLOY.md", "push_to_github.ps1", ".gitignore",
    "demo_2min.mp4",
]
INCLUDE_DIRS = ["src", "data", "outputs", "ai_log_shots"]

# 过程/工具/自查文件，永不进包（顶层文件本就不在白名单内，这里再兜一层）
EXCLUDE_NAMES = {
    "HANDOFF_TO_CODEX.md", "CODEX_REVIEW.md", "CODEX_LAST_MESSAGE.md",
    "codex_run.log", "watch_codex.py", "提交自查清单.md",
    "build_submit_package.py", "_proc_cleanup.txt", "verify.log", "runall.log",
    # 二轮复评过程文件（2026-12-09）：同属过程证据，不进交付包
    "HANDOFF_ROUND2.md", "CODEX_ROUND2_REVIEW.md", "CODEX_ROUND2_LAST.md",
    "codex_round2.log", "_freeze_baseline.json",
    # 三轮证据对齐与实况面板过程文件（不进交付包）
    "HANDOFF_ROUND3.md", "CODEX_ROUND3_REPORT.md", "CODEX_ROUND3_LAST.md",
    "codex_round3.log", "codex_live.py", "codex_plan.json", "codex_progress.json",
    # 四轮双评闭环过程文件（不进交付包）
    "HANDOFF_ROUND4.md", "CODEX_ROUND4_REVIEW.md", "CODEX_ROUND4_REPORT.md",
    "CODEX_ROUND4_LAST.md", "codex_round4.log",
}
EXCLUDE_DIRS = {"__pycache__", ".git", "venv", ".venv", ".idea", ".vscode", "_freeze"}
EXCLUDE_SUFFIX = {".pyc", ".pyo", ".log"}


def _validate_target() -> None:
    """严格锁定交付子目录；任何路径偏移都直接退出。"""
    if PKG_DIR.name != PKG_NAME:
        raise RuntimeError("拒绝构建：目标目录名不符")
    if PKG_DIR.parent.resolve() != DELIVERY_PARENT.resolve():
        raise RuntimeError("拒绝构建：目标父目录不符")
    if DELIVERY_PARENT.name != "大数据Python期末作业" or DELIVERY_PARENT.parent.name != "大二期末":
        raise RuntimeError("拒绝构建：课程作业路径层级不符")


def copy_selected() -> tuple[int, list[str]]:
    _validate_target()
    PKG_DIR.mkdir(parents=True, exist_ok=True)
    copied: list[str] = []

    for name in INCLUDE_FILES:
        src = ROOT / name
        if src.is_file():
            shutil.copy2(src, PKG_DIR / name)
            copied.append(name)

    for d in INCLUDE_DIRS:
        base = ROOT / d
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(ROOT)
            if any(part in EXCLUDE_DIRS for part in rel.parts):
                continue
            if p.name in EXCLUDE_NAMES or p.suffix in EXCLUDE_SUFFIX:
                continue
            dst = PKG_DIR / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dst)
            copied.append(rel.as_posix())

    copied_set = set(copied)
    existing_set = {p.relative_to(PKG_DIR).as_posix() for p in PKG_DIR.rglob("*") if p.is_file()}
    stale = sorted(existing_set - copied_set)
    if stale:
        raise RuntimeError("目标含非白名单残留；零删除边界下拒绝继续：" + "、".join(stale))
    return len(copied), copied


def main():
    print(f"[build] 工程目录 : {ROOT}")
    print(f"[build] 交付目录 : {PKG_DIR}")
    n, files = copy_selected()

    print(f"\n=== 交付包内容（{n} 个文件）===")
    for f in sorted(files):
        print("   ", f)

    print("\n=== 五件套在位检查 ===")
    for f in ["report.md", "report.pdf", "README.md", "ai_log.md", "requirements.txt"]:
        print(f"    [有] {f}" if (PKG_DIR / f).exists() else f"    [缺] {f}  <<<")
    for f, label in [("demo_2min.mp4", "本人录屏"), ("ai_log_shots", "16 轮真实截图")]:
        ok = (PKG_DIR / f).exists()
        print(f"    [{'有' if ok else '待补'}] {f}  ({label})")

    print("\n=== 卫生检查 ===")
    all_names = {p.name for p in PKG_DIR.rglob("*")}
    leaks = all_names & EXCLUDE_NAMES
    caches = [str(p.relative_to(PKG_DIR)) for p in PKG_DIR.rglob("__pycache__")]
    print("    过程文件泄漏:", leaks or "无")
    print("    缓存目录泄漏:", caches or "无")
    print(f"\n[build] 完成 -> {PKG_DIR}")


if __name__ == "__main__":
    main()
