"""SQLite 协同层。每次变更和通知在一次事务内写入，原始样本保持只读。"""

from contextlib import contextmanager
from datetime import datetime
from uuid import uuid4
import json
import sqlite3
from config import DATA_PROCESSED
import notify

DB = DATA_PROCESSED / "course_hub.sqlite3"
TERM = "2026-2027 学年第一学期"


@contextmanager
def connect(write=False):
    db = sqlite3.connect(DB, timeout=8)
    db.row_factory = sqlite3.Row
    try:
        with db:
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db
    except sqlite3.IntegrityError:
        raise ValueError("存在重复记录，本次操作已整体回滚。") from None
    finally:
        db.close()


def stamp():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def initialize(group):
    DB.parent.mkdir(exist_ok=True, parents=True)
    with connect(True) as db:
        if db.execute("PRAGMA user_version").fetchone()[0]:
            return
        for ddl in [
            "CREATE TABLE tasks(id TEXT PRIMARY KEY,signature TEXT UNIQUE,body TEXT)",
            "CREATE TABLE history(id TEXT,version INTEGER,changed TEXT,body TEXT,PRIMARY KEY(id,version))",
            "CREATE TABLE notices(key TEXT PRIMARY KEY,task TEXT,role TEXT,target TEXT,grp TEXT,title TEXT,body TEXT,created TEXT,active INTEGER DEFAULT 1,email TEXT)",
            "CREATE TABLE seen(key TEXT,viewer TEXT,PRIMARY KEY(key,viewer))",
            "CREATE TABLE signups(task TEXT,sid TEXT,student TEXT,course TEXT,title TEXT,status TEXT,changed TEXT,PRIMARY KEY(task,sid))",
            "CREATE TABLE reviews(task TEXT,sid TEXT,score REAL,reason TEXT,reply TEXT,status TEXT,rev INTEGER,PRIMARY KEY(task,sid))",
        ]:
            db.execute(ddl)
        save(
            db,
            dict(
                id="F001",
                class_name=group,
                course="算法分析与设计",
                teacher="何老师",
                task_type="练习",
                title="算法综合训练",
                deadline="2026-12-28 23:59",
                description="演示分派，教师可编辑后发布。",
                origin="统一分派",
                status="已分派",
            ),
        )
        db.execute("PRAGMA user_version=1")


def records():
    with connect() as db:
        return [
            json.loads(r[0])
            for r in db.execute("SELECT body FROM tasks ORDER BY rowid")
        ]


def versions(task):
    with connect() as db:
        return [
            dict(json.loads(r["body"]), changed=r["changed"])
            for r in db.execute(
                "SELECT * FROM history WHERE id=? ORDER BY version DESC", (task,)
            )
        ]


def notice(db, key, task, role, target, group, title, text):
    cur = db.execute(
        "INSERT OR IGNORE INTO notices(key,task,role,target,grp,title,body,created) VALUES(?,?,?,?,?,?,?,?)",
        (key, task, role, target, group, title, text, stamp()),
    )
    return key if cur.rowcount else None


def deliver(key):
    if not key:
        return
    with connect(True) as db:
        row = db.execute(
            "SELECT * FROM notices WHERE key=? AND active=1 AND email IS NULL", (key,)
        ).fetchone()
        if not row:
            return
        db.execute("UPDATE notices SET email='投递结果待核实' WHERE key=?", (key,))
    cfg = notify.load_smtp_config()
    status = "邮件未配置，仅站内通知"
    if cfg:
        _, status = notify.send_email(
            cfg.get(row["role"] + "_email", ""), row["title"], row["body"]
        )
    with connect(True) as db:
        db.execute("UPDATE notices SET email=? WHERE key=?", (status, key))


def inbox(a):
    role = a["role"]
    target = a["name"] if role == "teacher" else a["id"]
    with connect() as db:
        return [
            dict(r)
            for r in db.execute(
                """SELECT n.*,s.viewer IS NOT NULL AS read FROM notices n
        LEFT JOIN seen s ON n.key=s.key AND s.viewer=? WHERE active=1 AND
        (?='admin' OR (role=? AND (target='' OR target=?) AND (?!='student' OR grp=?))) ORDER BY n.rowid DESC""",
                (role + a["id"], role, role, target, role, a.get("class_name", "")),
            )
        ]


def mark(a, items):
    with connect(True) as db:
        db.executemany(
            "INSERT OR IGNORE INTO seen VALUES(?,?)",
            [(i["key"], a["role"] + a["id"]) for i in items],
        )


def save(db, t, old=None):
    t = dict(t, version=1 if not old else old["version"] + 1)
    t.setdefault("id", "T" + uuid4().hex)
    for k in ("course", "teacher", "title", "class_name", "task_type"):
        t[k] = str(t[k] or "").strip()
        if not t[k]:
            raise ValueError("课程、教师、标题、目标班级及任务类型不能为空。")
    try:
        t["deadline"] = datetime.strptime(
            str(t["deadline"]).strip(), "%Y-%m-%d %H:%M"
        ).strftime("%Y-%m-%d %H:%M")
    except ValueError:
        raise ValueError("请填写有效的年月日和时分，例如 2027-01-04 16:30。") from None
    uid = t["id"]
    if old and old["status"] == t["status"] and old["deadline"] == t["deadline"]:
        raise ValueError("截止时间未改变。")
    signature = (
        json.dumps(
            [
                t[k]
                for k in (
                    "course",
                    "class_name",
                    "teacher",
                    "title",
                    "task_type",
                    "deadline",
                )
            ]
        )
        if t["status"] != "已撤销"
        else None
    )
    data = json.dumps(t, ensure_ascii=False)
    db.execute(
        "INSERT INTO tasks VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET body=excluded.body,signature=excluded.signature",
        (uid, signature, data),
    )
    db.execute(
        "INSERT INTO history VALUES(?,?,?,?)", (uid, t["version"], stamp(), data)
    )
    db.execute(
        "UPDATE notices SET active=0 WHERE task=? AND key NOT LIKE 'review:%'", (uid,)
    )
    pending = t["status"] == "已分派"
    tag = t["status"]
    msg = f"{t['course']} · 截止 {t['deadline']}"
    if tag == "已撤销":
        db.execute(
            "UPDATE signups SET status='已取消',changed=? WHERE task=?", (stamp(), uid)
        )
        db.execute("UPDATE notices SET active=0 WHERE task=?", (uid,))
        msg = "任务已撤销，原参与记录同步取消。"
    elif old and old["status"] == "已发布":
        tag = "任务改期"
        msg += f"（原为 {old['deadline']}）"
    return notice(
        db,
        f"task:{uid}:{t['version']}",
        uid,
        "teacher" if pending else "student",
        t["teacher"] if pending else "",
        t["class_name"],
        f"{tag} · {t['title']}",
        msg,
    )


def create(rows):
    with connect(True) as db:
        keys = [save(db, r) for r in rows]
    for k in keys:
        deliver(k)


def current(db, uid):
    row = db.execute("SELECT body FROM tasks WHERE id=?", (uid,)).fetchone()
    return json.loads(row[0]) if row else None


def change(item, teacher, action, **edits):
    with connect(True) as db:
        row = current(db, item["id"])
        if not row or row["teacher"] != teacher or row["version"] != item["version"]:
            raise ValueError("任务已更新或不属于本教师，请刷新。")
        if (row["status"], action) not in {
            ("已分派", "发布"),
            ("已发布", "改期"),
            ("已发布", "撤销"),
        }:
            raise ValueError("该状态不能执行此操作。")
        t = dict(row, status="已撤销" if action == "撤销" else "已发布")
        t.update(
            {
                k: v
                for k, v in edits.items()
                if k in ("title", "description", "deadline")
            }
        )
        key = save(db, t, row)
    deliver(key)


def remind(a, uid, title, deadline):
    key = f"due:{a['id']}:{uid}:{deadline}"
    with connect(True) as db:
        row = current(db, uid)
        if row and (row["status"] != "已发布" or row["deadline"] != deadline):
            return
        new = notice(
            db,
            key,
            uid,
            "student",
            a["id"],
            a["class_name"],
            "临近截止 · " + title,
            deadline,
        )
    deliver(new)


def registrations():
    with connect() as db:
        return [
            dict(r) for r in db.execute("SELECT * FROM signups WHERE status='已确认'")
        ]


def signup(a, row, yes, now, version=None):
    uid = row["task_id"]
    with connect(True) as db:
        t = current(db, uid)
        if t and (
            t["status"] != "已发布"
            or t["class_name"] != a["class_name"]
            or version != t["version"]
        ):
            raise ValueError("任务已更新，请刷新。")
        if yes and str(row["deadline"])[:16] < now.strftime("%Y-%m-%d %H:%M"):
            raise ValueError("任务已截止。")
        db.execute(
            """INSERT INTO signups VALUES(?,?,?,?,?,?,?) ON CONFLICT(task,sid)
        DO UPDATE SET status=excluded.status,changed=excluded.changed""",
            (
                uid,
                a["id"],
                a["name"],
                row["course_name"],
                row["title"],
                "已确认" if yes else "已取消",
                stamp(),
            ),
        )


def grades(a):
    with connect() as db:
        rows = db.execute("""SELECT s.task,s.sid,s.title,s.course,r.score,r.reason,r.reply,r.status,COALESCE(r.rev,0) rev,t.body
        FROM signups s JOIN tasks t ON s.task=t.id LEFT JOIN reviews r ON s.sid=r.sid AND s.task=r.task
        WHERE s.status='已确认' OR r.score IS NOT NULL""")
        result = []
        for row in rows:
            t = json.loads(row["body"])
            if t["status"] == "已发布" and (
                (a["role"] == "teacher" and a["name"] == t["teacher"])
                or (
                    a["role"] == "student"
                    and a["id"] == row["sid"]
                    and a["class_name"] == t["class_name"]
                )
            ):
                result.append(dict(row))
        return result


def review(a, item, text, score=None):
    with connect(True) as db:
        row = next(
            (
                r
                for r in grades(a)
                if (r["task"], r["sid"], r["rev"])
                == (item["task"], item["sid"], item["rev"])
            ),
            None,
        )
        if row is None:
            raise ValueError("记录已更新，请刷新。")
        t = json.loads(row["body"])
        text = text.strip()
        teacher = a["role"] == "teacher"
        if teacher:
            if score is None or not 0 <= score <= 100:
                raise ValueError("请填写 0 至 100 分之间的测试成绩。")
            pending = row["status"] == "待复查"
            if pending and not text:
                raise ValueError("请填写复查答复。")
            status, reason, reply = (
                ("已答复" if pending else "已登记"),
                row["reason"] if pending else "",
                text,
            )
        else:
            if not text or row["score"] is None or row["status"] == "待复查":
                raise ValueError("需有已登记的成绩、复查理由，且无未结申请。")
            score, status, reason, reply = row["score"], "待复查", text, ""
        uid, sid, n = row["task"], row["sid"], row["rev"] + 1
        db.execute(
            "INSERT OR REPLACE INTO reviews VALUES(?,?,?,?,?,?,?)",
            (uid, sid, score, reason, reply, status, n),
        )
        notice(
            db,
            f"review:{uid}:{sid}:{n}",
            uid,
            "student" if teacher else "teacher",
            sid if teacher else t["teacher"],
            t["class_name"],
            row["title"] + " · " + status,
            "请到成绩页面核对本地演示记录。",
        )
