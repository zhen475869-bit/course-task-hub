"""一键复现：数据解析→模拟生成→个人分析→多专业增强验证→边界回归。

运行：python src/run_all.py
"""

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

STEPS = [
    "parse_official.py",
    "parse_course_catalog.py",
    "personal_demo.py",
    "generate_mock.py",
    "merge_tasks.py",
    "personal_view.py",
    "analyze.py",
    "major_samples.py",
    "validation_suite.py",
    "figures.py",
    "verify.py",
]


def main():
    for step in STEPS:
        print(f"\n{'=' * 60}\n>>> {step}\n{'=' * 60}")
        result = subprocess.run([sys.executable, str(HERE / step)], cwd=HERE.parent)
        if result.returncode != 0:
            print(f"[run_all] 失败于 {step}，退出码 {result.returncode}")
            sys.exit(result.returncode)
    print("\n[run_all] 全部步骤完成。")


if __name__ == "__main__":
    main()
