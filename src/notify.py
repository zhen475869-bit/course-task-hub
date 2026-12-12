"""站内通知与可选 SMTP 邮件推送。"""
from __future__ import annotations

from email.message import EmailMessage
import json
import smtplib

from config import DATA_PROCESSED


NOTIFICATION_TYPES = {
    "任务发布": "🔔", "临近截止": "⏰", "冲突预警": "⚠️", "分派待确认": "📨",
}
NOTIFICATIONS_PATH = DATA_PROCESSED / "notifications.json"
SMTP_CONFIG_PATH = DATA_PROCESSED / "smtp_config.json"


def load_smtp_config() -> dict | None:
    if not SMTP_CONFIG_PATH.exists():
        return None
    try:
        cfg = json.loads(SMTP_CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    required = {"smtp_server", "smtp_port", "username", "password", "use_tls", "from_addr"}
    return cfg if isinstance(cfg, dict) and required.issubset(cfg) and cfg.get("smtp_server") else None


def save_smtp_config(cfg: dict) -> None:
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    SMTP_CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def send_email(to, subject, body) -> tuple[bool, str]:
    """使用本地 SMTP 配置真实发送邮件，任何失败都如实返回。"""
    cfg = load_smtp_config()
    if cfg is None:
        return False, "未配置SMTP，邮件未发送"
    if not str(to).strip():
        return False, "未配置接收邮箱，邮件未发送"
    message = EmailMessage()
    message["From"] = cfg["from_addr"]
    message["To"] = str(to).strip()
    message["Subject"] = str(subject)
    message.set_content(str(body))
    try:
        with smtplib.SMTP(cfg["smtp_server"], int(cfg["smtp_port"]), timeout=15) as client:
            if bool(cfg.get("use_tls", True)):
                client.starttls()
            if cfg.get("username"):
                client.login(cfg["username"], cfg.get("password", ""))
            client.send_message(message)
    except Exception as exc:  # SMTP/网络异常类型由服务端决定，统一转成真实错误信息
        return False, str(exc)
    return True, "邮件已由SMTP服务器接受"


def send_test_email(to) -> tuple[bool, str]:
    return send_email(to, "课程任务协同中心：SMTP 测试", "这是一封真实的 SMTP 配置测试邮件。")
