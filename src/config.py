"""全局配置：路径、常量、权重。所有路径相对工程根目录，严禁绝对路径。"""
from pathlib import Path

# 工程根目录：本文件位于 src/ 下，上一级即根目录
ROOT = Path(__file__).resolve().parent.parent

DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
OUTPUTS = ROOT / "outputs"
FIGURES = OUTPUTS / "figures"

OFFICIAL_PDF = DATA_RAW / "2026-2027学年第一学期本科期末考试时间拟安排表.pdf"
REAL_EXAMS_CSV = DATA_PROCESSED / "real_exams.csv"
MOCK_TASKS_CSV = DATA_PROCESSED / "mock_tasks.csv"
ALL_TASKS_CSV = DATA_PROCESSED / "all_tasks.csv"
WRONG_QUESTIONS_CSV = DATA_PROCESSED / "wrong_questions.csv"
ANALYSIS_JSON = OUTPUTS / "analysis_results.json"

# 任务类型权重：用于负荷建模与提醒分级
TYPE_WEIGHT = {
    "考试": 3.0,
    "作业": 2.0,
    "练习": 1.0,
    "视频": 0.5,
}

# 提醒分级阈值（紧急度 = 权重 × 时间紧迫度系数）
URGENCY_HIGH = 4.0    # 红
URGENCY_MEDIUM = 2.0  # 黄
# 低于 2.0 为绿

# 冲突检测参数
MIN_GAP_HOURS = 4.0        # 两场任务最小合理间隔
SAME_DAY_EXAM_LIMIT = 2    # 同一天考试上限（超过即预警）

# 负荷预警参数（针对个人任务视图，约 20 条任务）
LOAD_WINDOW_DAYS = 7       # 负荷统计窗口
LOAD_THRESHOLD = 0.5       # 单日负荷红线（个人单日权重和超过 0.5 即预警）
SENSITIVITY_THRESHOLDS = (0.3, 0.5, 0.8, 1.0, 1.2)  # 含峰值边界档，规则为严格大于

# 体育理论考试特殊规则：系统维护时段，答题易丢数据
SPORTS_MAINTENANCE_WINDOW = (22, 7)  # 22:00 - 次日 07:00

# 官方 PDF 列头关键词
PDF_HEADER_KEY = "开课单位"

# 中文字体候选（用于 matplotlib）
CN_FONTS = [
    "Microsoft YaHei", "SimHei", "SimSun", "Microsoft JhengHei",
    "Noto Sans CJK SC", "Source Han Sans SC", "WenQuanYi Micro Hei",
]
