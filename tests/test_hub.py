"""每项测试使用独立临时数据库。自动操作不计为真人试用。"""

import sys, tempfile, unittest, os, json, hashlib
from pathlib import Path
from datetime import datetime
from unittest.mock import patch
from io import BytesIO
import pandas as pd
from streamlit.testing.v1 import AppTest
from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import config, hub_store as hub, notify, insights, class_view as cv, conflict, workload, reminder
from app_round6 import NAV, ROLE_META
from exporter import tasks_to_excel_bytes


class TestHub(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(patch.object(hub, "DB", Path(tmp.name) / "test.sqlite3"))
        self.enterContext(
            patch.object(notify, "SMTP_CONFIG_PATH", Path(tmp.name) / "missing.json")
        )
        self.enterContext(patch.dict(os.environ, WRONGBOOK_LLM="0"))
        hub.initialize(cv.DEFAULT_CLASS_NAME)

    def login(self, role):
        app = AppTest.from_file(
            str(config.ROOT / "src/app.py"), default_timeout=30
        ).run()
        self.assertFalse(app.exception)
        next(
            b
            for b in app.button
            if b.label.startswith("演示登录 · " + ROLE_META[role]["name"])
        ).click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state.role, role)
        return app

    def page(self, app, name):
        app.sidebar.radio[0].set_value(name).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state.page, NAV[app.session_state.role][name])

    def field(self, fields, label):
        return next(f for f in fields if f.label == label)

    def click(self, app, label):
        self.field(app.button, label).click().run()
        self.assertFalse(app.exception)
        self.assertFalse(app.error)

    def test_pages(self):
        self.assertEqual(sum(map(len, NAV.values())), 24)
        for role, menu in NAV.items():
            app = self.login(role)
            for name in menu:
                with self.subTest(role=role, page=name):
                    self.page(app, name)

    def test_frozen(self):
        read = lambda k: pd.read_csv(config.DATA_PROCESSED / (k + ".csv"))
        r, p = read("real_exams"), read("personal_tasks")
        self.assertEqual(
            (
                len(r),
                r.college.nunique(),
                r.course_code.nunique(),
                len(read("all_tasks")),
                len(p),
                len(read("personal_tasks_demo")),
            ),
            (930, 17, 211, 1167, 20, 36),
        )
        base = conflict.run(p)
        extended = conflict.run(p, True)
        self.assertEqual(set(extended) - set(base), {"severity"})
        pd.testing.assert_frame_equal(base, extended[base.columns])
        self.assertEqual(
            (len(base), workload.peak_day(p)["load"], config.LOAD_THRESHOLD),
            (7, 1.2, 0.5),
        )
        self.assertEqual(
            json.loads(
                (config.OUTPUTS / "validation_results.json").read_text(encoding="utf8")
            )["boundary_summary"]["failed"],
            0,
        )

    def test_contrast(self):
        p = pd.read_csv(config.DATA_PROCESSED / "personal_tasks.csv")
        a = insights.audit(p)
        self.assertEqual(a["冲突提示"].tolist(), [7, 1, 1])
        self.assertEqual(a["任务数"].tolist(), [20, 18, 15])
        self.assertEqual(a["全期峰值"].tolist(), [1.2, 0.6, 0.6])

    def test_pe(self):
        self.assertTrue(cv.class_tasks_view("暂未分班").empty)
        tasks = cv.class_tasks_view(cv.DEFAULT_CLASS_NAME)
        pe = tasks[tasks.source == "阳光体育小程序"]
        self.assertEqual(len(pe), 1)
        self.assertEqual(pe.iloc[0].course_name, "体育专项（1）")
        self.assertEqual(str(pe.iloc[0].start_time)[:10], "2026-12-13")
        self.assertIn(
            "21:20", reminder.grade(pe, datetime(2026, 12, 19, 20)).iloc[0].special_tip
        )

    def test_clock(self):
        app = self.login("student")
        app.toggle(key="replay").set_value(True).run()
        self.assertEqual(app.session_state.clock, datetime(2026, 12, 10, 9))
        app.sidebar.selectbox[0].select("2026-2027 学年第二学期").run()
        self.assertFalse(app.metric)
        self.assertFalse(app.exception)

    def participate(self, app, title):
        self.page(app, "班级任务筛选")
        self.assertIn(title, app.dataframe[0].value["标题"].values)
        uid = next(t["id"] for t in hub.records() if t["title"] == title)
        app.button(
            key="signup_" + hashlib.sha256(uid.encode()).hexdigest()[:16]
        ).click().run()
        self.assertEqual(len(hub.registrations()), 1)

    def test_flow(self):
        a, t, s = [self.login(role) for role in ["admin", "teacher", "student"]]
        self.page(a, "任务分派")
        self.field(a.selectbox, "课程").select("算法分析与设计")
        self.field(a.text_input, "任课教师").set_value("何老师")
        self.field(a.text_input, "任务标题").set_value("跨会话回归")
        self.field(a.text_input, "截止时间").set_value("2099-01-03 17:00")
        self.click(a, "创建并分派")
        self.page(s, "班级任务筛选")
        self.assertNotIn("跨会话回归", s.dataframe[0].value["标题"].values)
        self.page(t, "我的课程任务")
        self.field(t.selectbox, "选择分派任务").select(hub.records()[-1]["id"]).run()
        self.click(t, "确认并发布")
        self.participate(s, "跨会话回归")
        t.run()
        self.assertTrue(
            any(
                "学号" in f.value and "跨会话回归" in f.value["任务"].values
                for f in t.dataframe
            )
        )
        self.field(t.text_input, "新截止时间").set_value("2099-01-05 15:00")
        self.click(t, "保存改期")
        s.run()
        df = s.dataframe[0].value
        self.assertEqual(
            str(df.loc[df["标题"] == "跨会话回归", "截止时间"].iloc[0])[:16],
            "2099-01-05 15:00",
        )
        self.click(t, "撤销发布")
        s.run()
        self.assertNotIn("跨会话回归", s.dataframe[0].value["标题"].values)
        self.assertFalse(hub.registrations())
        self.page(s, "通知中心")
        self.assertTrue(any("撤销" in m.value for m in s.markdown))
        self.assertFalse(any("已发送" in e.value for e in s.caption))

    def test_review(self):
        t, s = self.login("teacher"), self.login("student")
        self.page(t, "发布任务")
        self.field(t.text_input, "任务标题").set_value("复查流程测试")
        self.field(t.text_input, "截止时间").set_value("2099-01-05 10:00")
        self.click(t, "发布任务")
        self.participate(s, "复查流程测试")
        self.page(t, "成绩录入")
        self.field(t.number_input, "分数").set_value(75.0)
        self.click(t, "提交成绩与回复")
        self.page(s, "成绩与复查")
        self.field(s.text_area, "复查理由").set_value("模拟复查")
        self.click(s, "申请复查")
        t.run()
        self.field(t.text_area, "答复或评语").set_value("测试答复")
        self.click(t, "提交成绩与回复")
        s.run()
        self.assertTrue(any("测试答复" in v.value for v in s.text))

    def test_rollback(self):
        from app_round6 import read_task_file

        def parse(text):
            return read_task_file(BytesIO(text.encode("utf-8-sig")), ["数据结构"])

        row = "\n数据结构,作业,复习,2027-01-04 16:30"
        cn = "课程,任务类型,任务标题,截止时间"
        en = "course,task_type,title,deadline"
        pd.testing.assert_frame_equal(parse(cn + row), parse(en + row))
        for bad in [
            cn,
            cn + row.replace("复习", " "),
            cn + row.replace("数据结构", "未知课程"),
            cn + ",course" + row + ",数据结构",
        ]:
            with self.assertRaises(ValueError):
                parse(bad)
        item = hub.records()[0]
        t = {k: v for k, v in item.items() if k not in ("id", "version")}
        t["title"] = "模拟"
        for bad in [dict(t, deadline="2027-02-30 12:00"), dict(t, title="  "), t]:
            with self.assertRaises(ValueError):
                hub.create([t, bad])
            self.assertEqual(len(hub.records()), 1)
        with self.assertRaises(ValueError):
            hub.change(item, "其他教师", "发布")
        hub.change(item, item["teacher"], "发布")
        with self.assertRaises(ValueError):
            hub.change(item, item["teacher"], "发布")
        self.assertEqual(len(hub.versions(item["id"])), 2)
        a = dict(role="student", id="A", class_name=cv.DEFAULT_CLASS_NAME)
        self.assertFalse(hub.inbox(dict(a, class_name="暂未分班")))
        hub.mark(a, hub.inbox(a))
        self.assertFalse(hub.inbox(dict(a, id="B"))[0]["read"])

    def test_export(self):
        wb = load_workbook(
            BytesIO(tasks_to_excel_bytes(pd.DataFrame({"任务": ["=1+1"]})))
        )
        self.assertEqual(wb.active["A2"].data_type, "s")

    def test_calendar(self):
        import calendar_export

        frame = cv.class_tasks_view(cv.DEFAULT_CLASS_NAME)
        pe = frame[frame.source == "阳光体育小程序"]
        raw = calendar_export.render(pe)
        self.assertTrue(all(len(line) <= 75 for line in raw.split(b"\r\n")))
        text = raw.decode().replace("\r\n ", "")
        self.assertIn("DTSTART:20261219T155900Z", text)
        self.assertIn("TRIGGER:-PT3H", text)
        self.assertIn("21:20", text)

    def test_data_quality(self):
        import verify

        verify.verify()
        real = pd.read_csv(config.REAL_EXAMS_CSV)
        self.assertEqual(real.iloc[0].teacher, "王永强")
        self.assertEqual(real.groupby(["exam_date", "start_time"]).size().max(), 141)
        self.assertEqual(real.groupby("exam_date").size().max(), 206)
        self.assertEqual(len(cv.class_tasks_view(cv.DEFAULT_CLASS_NAME)), 48)

    def test_notices(self):
        a = {
            "id": "demo",
            "name": "student",
            "role": "student",
            "class_name": cv.DEFAULT_CLASS_NAME,
        }
        for _ in range(2):
            hub.remind(a, "fake-unit-test", "提醒测试", "2026-12-19 23:59")
        self.assertEqual(len(hub.inbox(a)), 1)
        self.assertFalse(notify.send_email("", "主题", "正文")[0])
        p = pd.read_csv(config.DATA_PROCESSED / "personal_tasks.csv")
        self.assertIn(
            "可能无法",
            reminder.grade(p.iloc[:1], datetime(2026, 12, 19, 21, 21))
            .iloc[0]
            .special_tip,
        )
        self.assertTrue(reminder.grade(p.iloc[:0]).empty)

    def test_source_filter(self):
        app = self.login("student")
        self.page(app, "班级任务筛选")
        fmt = app.multiselect(key="class_filter_sources")
        self.assertIn("课程任务示范", fmt.options)
        fmt.select("课程任务示范").run()
        self.assertEqual(len(app.dataframe[0].value), 14)
        fmt = app.multiselect(key="class_filter_sources")
        fmt.unselect("课程任务示范").run()
        app.checkbox(key="hide_mock").set_value(True).run()
        frame = app.dataframe[0].value
        self.assertEqual(
            frame["数据性质"].value_counts().to_dict(),
            {"考表拟安排": 6, "体育部通知": 1},
        )
