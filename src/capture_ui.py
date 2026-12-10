"""使用本机 Chromium 调试协议截取 ROUND6 五个真实运行页面。"""
from __future__ import annotations

import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
from urllib.request import urlopen

from websockets.sync.client import connect

from config import FIGURES

APP_URL = "http://127.0.0.1:8765"
DEBUG_PORT = 9223


def find_browser() -> Path:
    command = shutil.which("chrome") or shutil.which("msedge")
    candidates = [Path(command)] if command else []
    for variable, tail in (
        ("PROGRAMFILES", ("Google", "Chrome", "Application", "chrome.exe")),
        ("PROGRAMFILES(X86)", ("Microsoft", "Edge", "Application", "msedge.exe")),
        ("LOCALAPPDATA", ("Google", "Chrome", "Application", "chrome.exe")),
    ):
        base = os.environ.get(variable)
        if base:
            candidates.append(Path(base).joinpath(*tail))
    for candidate in candidates:
        if candidate.exists():
            return candidate
    raise FileNotFoundError("未找到 Chrome 或 Edge，无法自动截图")


class Cdp:
    def __init__(self, websocket_url: str):
        self.socket = connect(websocket_url, legacy=True)
        self.message_id = 0

    def call(self, method: str, params: dict | None = None) -> dict:
        self.message_id += 1
        request_id = self.message_id
        self.socket.send(json.dumps({"id": request_id, "method": method, "params": params or {}}))
        while True:
            message = json.loads(self.socket.recv())
            if message.get("id") == request_id:
                if "error" in message:
                    raise RuntimeError(f"CDP {method} 失败：{message['error']}")
                return message.get("result", {})

    def evaluate(self, expression: str):
        result = self.call("Runtime.evaluate", {"expression": expression, "returnByValue": True})
        return result.get("result", {}).get("value")

    def click_text(self, text: str) -> None:
        encoded = json.dumps(text, ensure_ascii=False)
        point = self.evaluate(
            "(() => { const text = " + encoded + "; "
            "const el = [...document.querySelectorAll('button,[role=tab],label')].find(x => x.innerText.includes(text)); "
            "if (!el) return null; const r = el.getBoundingClientRect(); return {x:r.left+r.width/2,y:r.top+r.height/2}; })()"
        )
        if not point:
            raise RuntimeError(f"页面中未找到按钮：{text}")
        self.call("Input.dispatchMouseEvent", {"type": "mousePressed", "x": point["x"], "y": point["y"], "button": "left", "clickCount": 1})
        self.call("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": point["x"], "y": point["y"], "button": "left", "clickCount": 1})

    def wait_text(self, text: str, timeout: float = 20) -> None:
        end = time.time() + timeout
        while time.time() < end:
            if text in str(self.evaluate("document.body.innerText")):
                time.sleep(1.2)
                return
            time.sleep(0.4)
        raise TimeoutError(f"等待页面文字超时：{text}")

    def screenshot(self, filename: str) -> None:
        result = self.call("Page.captureScreenshot", {"format": "png", "captureBeyondViewport": False})
        (FIGURES / filename).write_bytes(base64.b64decode(result["data"]))

    def close(self) -> None:
        self.socket.close()


def debug_target() -> dict:
    end = time.time() + 20
    while time.time() < end:
        try:
            targets = json.load(urlopen(f"http://127.0.0.1:{DEBUG_PORT}/json", timeout=1))
            pages = [target for target in targets if target.get("type") == "page"]
            if pages:
                return pages[0]
        except OSError:
            pass
        time.sleep(0.4)
    raise TimeoutError("浏览器调试端口未就绪")


def main() -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    browser = find_browser()
    with tempfile.TemporaryDirectory(prefix="round6_capture_") as profile:
        process = subprocess.Popen(
            [
                str(browser), "--headless=new", f"--remote-debugging-port={DEBUG_PORT}",
                f"--user-data-dir={profile}", "--window-size=1440,1080", "--force-device-scale-factor=1",
                "--hide-scrollbars", APP_URL,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        client = None
        try:
            target = debug_target()
            client = Cdp(target["webSocketDebuggerUrl"])
            client.call("Page.enable")
            client.call("Runtime.enable")
            client.wait_text("课程任务协同中心")
            client.screenshot("ui_login.png")

            client.click_text("进入学生端")
            client.wait_text("学生工作台")
            client.screenshot("ui_student_home.png")
            client.click_text("我的课程（示范）")
            client.wait_text("总学分")
            client.screenshot("ui_student_mycourses.png")

            client.click_text("切换角色")
            client.wait_text("进入教师端")
            client.click_text("进入教师端")
            client.wait_text("教师工作台")
            client.screenshot("ui_teacher_home.png")

            client.click_text("切换角色")
            client.wait_text("进入管理员端")
            client.click_text("进入管理员端")
            client.wait_text("管理员工作台")
            client.screenshot("ui_admin_home.png")
        finally:
            if client is not None:
                client.close()
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
    print("[capture_ui] 五张界面截图已写入 outputs/figures")


if __name__ == "__main__":
    main()
