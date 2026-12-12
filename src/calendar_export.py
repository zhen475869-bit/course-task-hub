"""按中国标准时间生成 RFC 5545 文件。日历是导出时的快照。"""

from datetime import datetime, timezone, timedelta
import hashlib
import pandas as pd


def _text(value):
    return (
        str(value)
        .replace("\\", "\\\\")
        .replace("\r", "")
        .replace("\n", "\\n")
        .replace(";", "\\;")
        .replace(",", "\\,")
    )


def _fold(line):
    """UTF-8 每行至多 75 字节，不截断汉字。"""
    segment = ""
    for ch in line:
        if len((segment + ch).encode()) > 75:
            yield segment
            segment = " "
        segment += ch
    yield segment


def render(frame):
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//CourseHub//Task Calendar//ZH",
        "CALSCALE:GREGORIAN",
    ]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for row in frame.itertuples():
        local = pd.Timestamp(row.deadline)
        if pd.isna(local):
            continue
        start = local.tz_localize("Asia/Shanghai").tz_convert("UTC")
        end = pd.to_datetime(getattr(row, "end_time", None), errors="coerce")
        official = row.source == "本科生院"
        pe = row.source == "阳光体育小程序" and row.title == "体育必修课线上理论考试"
        if official and pd.notna(end) and end > local:
            finish = end.tz_localize("Asia/Shanghai").tz_convert("UTC")
        else:
            finish = start + timedelta(minutes=1)
        tag = (
            "拟安排"
            if official
            else "体育通知"
            if pe
            else "教师发布"
            if str(row.task_id).startswith(("F", "T"))
            else "模拟"
        )
        title = f"【{tag}】{row.course_name} · {row.title}"
        note = f"来源 {row.source}，请回原平台复核。"
        if pe:
            note += "22:00 至次日 07:00 维护，建议早于 21:20 开始。"
        uid = hashlib.sha256(str(row.task_id).encode()).hexdigest()[:24]
        lines += [
            "BEGIN:VEVENT",
            "UID:" + uid + "@course-hub.local",
            "DTSTAMP:" + stamp,
            f"DTSTART:{start:%Y%m%dT%H%M%SZ}",
            f"DTEND:{finish:%Y%m%dT%H%M%SZ}",
            "SUMMARY:" + _text(title),
            "DESCRIPTION:" + _text(note),
        ]
        for lead in ["-P1D", "-PT3H"] if pe else ["-P1D", "-PT1H"]:
            lines += [
                "BEGIN:VALARM",
                "TRIGGER:" + lead,
                "ACTION:DISPLAY",
                "DESCRIPTION:" + _text(title),
                "END:VALARM",
            ]
        lines += ["END:VEVENT"]
    lines += ["END:VCALENDAR"]
    return (
        "\r\n".join(part for line in lines for part in _fold(line)) + "\r\n"
    ).encode()
