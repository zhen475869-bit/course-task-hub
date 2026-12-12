"""站内通知与可选 SMTP 邮件推送。"""

from __future__ import annotations

from email.message import EmailMessage
import json
import smtplib
import ssl

from config import DATA_PROCESSED


SMTP_CONFIG_PATH = DATA_PROCESSED / "smtp_config.json"


def load_smtp_config() -> dict | None:
    if not SMTP_CONFIG_PATH.exists():
        return None
    try:
        cfg = json.loads(SMTP_CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    required = {
        "smtp_server",
        "smtp_port",
        "username",
        "password",
        "use_tls",
        "from_addr",
    }
    if (
        not isinstance(cfg, dict)
        or not required.issubset(cfg)
        or not cfg["smtp_server"]
    ):
        return None
    try:
        if not 1 <= int(cfg["smtp_port"]) <= 65535:
            return None
    except (ValueError, TypeError):
        return None
    return cfg


def save_smtp_config(cfg: dict) -> None:
    DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    SMTP_CONFIG_PATH.write_text(
        json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def send_email(to, subject, body) -> tuple[bool, str]:
    """使用本地 SMTP 配置真实发送邮件，任何失败都如实返回。"""
    cfg = load_smtp_config()
    if cfg is None:
        return False, "未配置SMTP，邮件未发送"
    if not str(to).strip():
        return False, "未配置接收邮箱，邮件未发送"
    if any(c in str(v) for v in [to, subject, cfg["from_addr"]] for c in ("\r", "\n")):
        return False, "地址或标题格式有误，邮件未发送"
    if not cfg["use_tls"]:
        return False, "请开启 TLS 加密后再发送"
    try:
        message = EmailMessage()
        message["From"] = cfg["from_addr"]
        message["To"] = str(to).strip()
        message["Subject"] = str(subject)
        message.set_content(str(body))
        with smtplib.SMTP(
            cfg["smtp_server"], int(cfg["smtp_port"]), timeout=15
        ) as client:
            if bool(cfg.get("use_tls", True)):
                client.starttls(context=ssl.create_default_context())
            if cfg.get("username"):
                client.login(cfg["username"], cfg.get("password", ""))
            client.send_message(message)
    except Exception as exc:  # SMTP/网络异常类型由服务端决定，统一转成真实错误信息
        return False, str(exc)
    return True, "邮件已由SMTP服务器接受"


def send_test_email(to) -> tuple[bool, str]:
    return send_email(
        to, "课程任务协同中心：SMTP 测试", "这是一封真实的 SMTP 配置测试邮件。"
    )
