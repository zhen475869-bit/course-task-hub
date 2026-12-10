"""统一任务数据模型：所有来源的任务都标准化为同一套字段。

字段说明：
- task_id       唯一编号
- course_code   课程编号（官方数据带来）
- course_name   课程名称
- college       开课单位（第一层学科分类，取自官方字段，避免主观归类）
- task_type     任务类型：考试/作业/练习/视频（第二层分类）
- title         任务标题
- source        来源平台：本科生院/学习通/PTA/知到/阳光体育/教师录入/程序生成
- start_time    开始时间（可空，作业类只有截止时间）
- deadline      截止时间
- entry_url     入口链接或路径
- weight        成绩权重（0-1，用于负荷与提醒）
- status        状态：待办/进行中/已完成
- notes         备注（如体育考试维护时段避让）
"""
from dataclasses import dataclass, asdict, field
from datetime import datetime
from typing import Optional
import pandas as pd

ALLOWED_TYPES = ("考试", "作业", "练习", "视频")


@dataclass
class Task:
    task_id: str
    course_name: str
    college: str
    task_type: str
    title: str
    source: str
    deadline: datetime
    start_time: Optional[datetime] = None
    course_code: str = ""
    entry_url: str = ""
    weight: float = 0.0
    status: str = "待办"
    notes: str = ""

    def __post_init__(self):
        if self.task_type not in ALLOWED_TYPES:
            raise ValueError(f"未知任务类型: {self.task_type}，应为 {ALLOWED_TYPES}")
        if isinstance(self.deadline, str):
            self.deadline = datetime.fromisoformat(self.deadline)
        if isinstance(self.start_time, str) and self.start_time:
            self.start_time = datetime.fromisoformat(self.start_time)

    def to_dict(self) -> dict:
        d = asdict(self)
        for k in ("start_time", "deadline"):
            if isinstance(d[k], datetime):
                d[k] = d[k].strftime("%Y-%m-%d %H:%M")
        return d

    @staticmethod
    def frame(tasks: list["Task"]) -> pd.DataFrame:
        df = pd.DataFrame([t.to_dict() for t in tasks])
        if not df.empty:
            df["deadline"] = pd.to_datetime(df["deadline"])
            df["start_time"] = pd.to_datetime(df["start_time"])
        return df

    @staticmethod
    def from_frame(df: pd.DataFrame) -> list["Task"]:
        tasks = []
        for _, row in df.iterrows():
            st = row.get("start_time")
            tasks.append(Task(
                task_id=str(row["task_id"]),
                course_name=str(row["course_name"]),
                college=str(row["college"]),
                task_type=str(row["task_type"]),
                title=str(row["title"]),
                source=str(row["source"]),
                deadline=row["deadline"].to_pydatetime(),
                start_time=st.to_pydatetime() if pd.notna(st) else None,
                course_code=str(row.get("course_code", "")),
                entry_url=str(row.get("entry_url", "")),
                weight=float(row.get("weight", 0.0)),
                status=str(row.get("status", "待办")),
                notes=str(row.get("notes", "")),
            ))
        return tasks
